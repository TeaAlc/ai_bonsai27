// Independent experimental activation capture; base model weights stay fixed.
// Link against the exact pinned Bonsai runtime. This is not upstream ASC.
#include "arg.h"
#include "common.h"
#include "ggml-backend.h"
#include "gguf.h"
#include "llama.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <stdexcept>
#include <string>
#include <vector>

struct capture_state {
    std::string name;
    size_t tokens = 0;
    std::vector<float> last;
    int calls = 0;
    bool invalid = false;
};

static bool capture_last(ggml_tensor * tensor, bool ask, void * opaque) {
    auto & state = *static_cast<capture_state *>(opaque);
    if (state.name != tensor->name) return !ask;
    if (ask) return true;
    // Require one complete microbatch: never silently substitute padding or
    // the last position of an intermediate microbatch for the real endpoint.
    if (tensor->type != GGML_TYPE_F32 || tensor->ne[1] != int64_t(state.tokens) ||
        tensor->ne[2] != 1 || tensor->ne[3] != 1 || !ggml_is_contiguous(tensor)) {
        state.invalid = true;
        return true;
    }
    state.calls++;
    state.last.resize(tensor->ne[0]);
    ggml_backend_tensor_get(tensor, state.last.data(),
        (state.tokens - 1) * tensor->nb[1], state.last.size() * sizeof(float));
    return true;
}

static std::vector<std::string> read_lines(const std::string & path) {
    std::ifstream input(path);
    if (!input) throw std::runtime_error("Cannot open paired input");
    std::vector<std::string> lines;
    std::string line;
    while (std::getline(input, line)) {
        if (line.empty()) throw std::runtime_error("Empty paired input");
        string_process_escapes(line);
        if (line.find("</think>") != std::string::npos || line.find("<think>") != std::string::npos ||
            line.find("<|") != std::string::npos)
            throw std::runtime_error("Conversation/end markers are excluded from capture inputs");
        lines.push_back(line);
    }
    return lines;
}

int main(int argc, char ** argv) {
    try {
        // The shared parser exposes far more model mutations than this tool
        // needs. Keep its CLI contract narrow and reject placement overrides.
        for (int i = 1; i < argc; ++i) {
            std::string flag = argv[i];
            if (flag == "--help" || flag == "-h") continue;
            if (flag != "-m" && flag != "--model" && flag != "--positive-file" &&
                flag != "--negative-file" && flag != "-o" && flag != "--output")
                throw std::runtime_error("Unsupported extraction argument");
            if (++i >= argc) throw std::runtime_error("Missing argument value");
        }
        common_params params;
        common_init();
        if (!common_params_parse(argc, argv, params, LLAMA_EXAMPLE_CVECTOR_GENERATOR)) return 1;
        // Preserve the project's single-GPU model/state placement and context.
        params.n_gpu_layers = -2;
        params.n_ctx = 32000;
        params.n_batch = 512;
        params.n_ubatch = 512;
        params.warmup = false;
        params.cache_type_k = GGML_TYPE_Q8_0;
        params.cache_type_v = GGML_TYPE_Q8_0;
        params.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_ENABLED;
        params.main_gpu = 0;
        params.split_mode = LLAMA_SPLIT_MODE_NONE;
        params.fit_params = false;
        params.no_kv_offload = false;
        params.no_op_offload = false;
        for (auto & fraction : params.tensor_split) fraction = 0;
        if (!params.control_vectors.empty() || !params.lora_adapters.empty() ||
            std::any_of(params.tensor_buft_overrides.begin(), params.tensor_buft_overrides.end(),
                [](const llama_model_tensor_buft_override & item) { return item.pattern != nullptr; }))
            throw std::runtime_error("Capture must be unmodified");
        auto * cuda0 = ggml_backend_dev_by_name("CUDA0");
        if (!cuda0 || ggml_backend_dev_type(cuda0) != GGML_BACKEND_DEVICE_TYPE_GPU)
            throw std::runtime_error("Actual CUDA0 access required before model loading");
        params.devices = {cuda0};
        // n_gpu_layers alone may leave embeddings on a CPU buffer. Override
        // every model tensor explicitly, matching the runtime placement.
        params.tensor_buft_overrides.clear();
        params.tensor_buft_overrides.push_back({".*", ggml_backend_dev_buffer_type(cuda0)});
        params.tensor_buft_overrides.push_back({nullptr, nullptr});
        if (params.model.path.empty() || params.out_file.empty())
            throw std::runtime_error("Explicit local model and output paths required");
        constexpr int layer = 24; // Fixed before independent calibration.
        capture_state state;
        state.name = "l_out-" + std::to_string(layer);
        params.cb_eval = capture_last;
        params.cb_eval_user_data = &state;
        auto positive = read_lines(params.cvector_positive_file);
        auto negative = read_lines(params.cvector_negative_file);
        if (positive.size() != negative.size() || positive.empty())
            throw std::runtime_error("Nonempty equally sized paired files required");
        llama_backend_init();
        auto initialized = common_init_from_params(params);
        auto * model = initialized->model();
        auto * ctx = initialized->context();
        if (!model || !ctx || llama_model_n_layer(model) <= layer)
            throw std::runtime_error("Model/context/layer unavailable");
        std::vector<double> sum(llama_model_n_embd(model), 0.0);
        double positive_norm_sum = 0;
        auto endpoint = [&](const std::string & text) {
            auto tokens = common_tokenize(ctx, text, true, false);
            if (tokens.empty() || tokens.size() > 512)
                throw std::runtime_error("Input exceeds complete-microbatch contract");
            state.tokens = tokens.size();
            state.calls = 0;
            state.invalid = false;
            state.last.clear();
            llama_memory_clear(llama_get_memory(ctx), true);
            if (llama_decode(ctx, llama_batch_get_one(tokens.data(), tokens.size())) ||
                state.invalid || state.calls != 1 || state.last.size() != sum.size())
                throw std::runtime_error("Missing/invalid/duplicate endpoint activation");
            std::fprintf(stderr, "endpoint_tokens=%zu last_token=%d\n", tokens.size(), tokens.back());
            return state.last;
        };
        auto first_reference = endpoint(positive[0]);
        for (size_t pair = 0; pair < positive.size(); ++pair) {
            std::vector<std::vector<float>> endpoints;
            for (const auto * text : {&positive[pair], &negative[pair]}) {
                endpoints.push_back(endpoint(*text));
            }
            double norm = 0;
            for (size_t j = 0; j < sum.size(); ++j) {
                if (!std::isfinite(endpoints[0][j]) || !std::isfinite(endpoints[1][j]))
                    throw std::runtime_error("Nonfinite activation");
                sum[j] += double(endpoints[0][j]) - endpoints[1][j];
                norm += double(endpoints[0][j]) * endpoints[0][j];
            }
            positive_norm_sum += std::sqrt(norm);
            std::fprintf(stderr, "captured_pair=%zu layer=%d\n", pair + 1, layer);
        }
        auto last_reference = endpoint(positive[0]);
        double difference_squared = 0, reference_squared = 0;
        for (size_t j = 0; j < sum.size(); ++j) {
            double difference = double(first_reference[j]) - last_reference[j];
            difference_squared += difference * difference;
            reference_squared += double(first_reference[j]) * first_reference[j];
        }
        double repeat_relative_error = std::sqrt(difference_squared / std::max(reference_squared, 1e-30));
        if (!std::isfinite(repeat_relative_error) || repeat_relative_error > 1e-4)
            throw std::runtime_error("Recurrent reset reproducibility gate failed");
        ggml_init_params allocation = {ggml_tensor_overhead() + sum.size() * sizeof(float) + 4096, nullptr, false};
        auto * storage = ggml_init(allocation);
        if (!storage) throw std::runtime_error("Vector allocation failed");
        auto * direction = ggml_new_tensor_1d(storage, GGML_TYPE_F32, sum.size());
        ggml_set_name(direction, ("direction." + std::to_string(layer)).c_str());
        double norm = 0;
        for (size_t j = 0; j < sum.size(); ++j) {
            float value = sum[j] / positive.size();
            if (!std::isfinite(value)) throw std::runtime_error("Nonfinite direction");
            static_cast<float *>(direction->data)[j] = value;
            norm += double(value) * value;
        }
        if (!(norm > 0)) throw std::runtime_error("Zero direction");
        auto * output = gguf_init_empty();
        gguf_set_val_str(output, "general.architecture", "controlvector");
        gguf_set_val_str(output, "controlvector.method", "independent-last-position-paired-mean");
        gguf_set_val_i32(output, "controlvector.layer_count", 1);
        gguf_add_tensor(output, direction);
        if (!gguf_write_to_file(output, params.out_file.c_str(), false))
            throw std::runtime_error("Cannot write vector");
        gguf_free(output);
        // Verify the runtime loader places exactly this vector at the chosen
        // graph block. Its serialized indices exclude the unused block zero.
        auto loaded = common_control_vector_load({{1.0f, params.out_file}});
        if (loaded.n_embd != int(sum.size()) || loaded.data.size() != sum.size() * layer)
            throw std::runtime_error("Control-vector loader shape/placement mismatch");
        for (size_t j = 0; j < loaded.data.size(); ++j) {
            const float expected = j < sum.size() * (layer - 1) ? 0.0f :
                static_cast<float *>(direction->data)[j - sum.size() * (layer - 1)];
            if (loaded.data[j] != expected)
                throw std::runtime_error("Control-vector loader round-trip mismatch");
        }
        ggml_free(storage);
        std::printf("{\"pairs\":%zu,\"layer\":%d,\"direction_norm\":%.9g,\"mean_positive_norm\":%.9g,\"repeat_relative_error\":%.9g}\n",
            positive.size(), layer, std::sqrt(norm), positive_norm_sum / positive.size(), repeat_relative_error);
        return 0;
    } catch (const std::exception & error) {
        std::fprintf(stderr, "Activation capture failed: %s\n", error.what());
        return 1;
    }
}
