// Independent teacher-trace endpoint capture only; no steering or weight changes.
// Link against the exact pinned Bonsai runtime. This is not upstream ASC.
#include "arg.h"
#include "common.h"
#include "ggml-backend.h"
#include "gguf.h"
#include "llama.h"
#include "json.hpp"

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
        std::ifstream inputs(params.cvector_positive_file);
        if (!inputs) throw std::runtime_error("Missing geometry inputs");
        std::vector<std::string> prefixes;
        std::string line;
        while (std::getline(inputs, line)) {
            auto row = nlohmann::ordered_json::parse(line);
            if (!row.is_string()) throw std::runtime_error("Expected JSON string prefix");
            prefixes.push_back(row.get<std::string>());
        }
        if (prefixes.size() != 144) throw std::runtime_error("Expected 24*3*2 frozen endpoints");
        llama_backend_init();
        auto initialized = common_init_from_params(params);
        auto * model = initialized->model();
        auto * ctx = initialized->context();
        if (!model || !ctx || llama_model_n_layer(model) <= layer)
            throw std::runtime_error("Model/context/layer unavailable");
        const size_t dimensions = llama_model_n_embd(model);
        auto endpoint = [&](const std::string & text) {
            // Prefixes are exact retained chat-template outputs, including special tokens.
            auto tokens = common_tokenize(ctx, text, false, true);
            if (tokens.empty() || tokens.size() > 512)
                throw std::runtime_error("Input exceeds complete-microbatch contract");
            state.tokens = tokens.size();
            state.calls = 0; state.invalid = false; state.last.clear();
            llama_memory_clear(llama_get_memory(ctx), true);
            if (llama_decode(ctx, llama_batch_get_one(tokens.data(), tokens.size())) ||
                state.invalid || state.calls != 1 || state.last.size() != dimensions)
                throw std::runtime_error("Missing/invalid/duplicate endpoint activation");
            for (float value : state.last)
                if (!std::isfinite(value)) throw std::runtime_error("Nonfinite activation");
            return std::make_pair(tokens.size(), state.last);
        };
        const auto reference = endpoint(prefixes.front());
        std::ofstream output(params.out_file);
        if (!output) throw std::runtime_error("Cannot create activation output");
        size_t total_prefill_tokens = 0;
        for (size_t i=0; i<prefixes.size(); ++i) {
            auto result=endpoint(prefixes[i]);
            total_prefill_tokens += result.first;
            nlohmann::ordered_json row;
            row["row"]=i; row["prefix_tokens"]=result.first; row["state"]=result.second;
            output << row.dump() << "\n";
            std::fprintf(stderr, "captured_endpoint=%zu tokens=%zu layer=%d\n", i, result.first, layer);
        }
        output.close();
        if (!output) throw std::runtime_error("Activation output write failed");
        const auto repeated=endpoint(prefixes.front());
        double numerator=0, denominator=0;
        for (size_t i=0; i<dimensions; ++i) {
            const double delta=double(reference.second[i])-repeated.second[i];
            numerator+=delta*delta;
            denominator+=double(reference.second[i])*reference.second[i];
        }
        const double relative=std::sqrt(numerator/std::max(denominator,1e-30));
        if (!std::isfinite(relative) || relative>1e-4)
            throw std::runtime_error("Recurrent reset reproducibility gate failed");
        nlohmann::ordered_json summary;
        summary["endpoints"]=prefixes.size(); summary["layer_zero_based"]=layer;
        summary["dimensions"]=dimensions; summary["repeated_relative_error"]=relative;
        summary["capture_prefill_tokens_including_reset_probes"]=total_prefill_tokens+reference.first+repeated.first;
        summary["completion_tokens"]=0; summary["active_projection"]=false;
        std::printf("%s\n",summary.dump().c_str());
        return 0;
    } catch (const std::exception & error) {
        std::fprintf(stderr, "Geometry capture failed: %s\n", error.what());
        return 1;
    }
}
