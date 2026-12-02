#include "fattn-vec.cuh"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <vector>

namespace {

constexpr int width = 256;
constexpr int queries = 3;
constexpr int heads = 24;
constexpr int kv_heads = 4;
constexpr int kv_head_stride = (width / QK8_0) * sizeof(block_q8_0);
constexpr int kv_row_stride = kv_heads * kv_head_stride;
constexpr int batch = 16;
constexpr int guard = 32;

void check(cudaError_t result) {
    if (result != cudaSuccess) {
        std::fprintf(stderr, "%s\n", cudaGetErrorString(result));
        std::exit(1);
    }
}

template<typename T>
class Buffer {
public:
    explicit Buffer(size_t count) : count(count) {
        check(cudaMalloc(&data, count * sizeof(T)));
    }
    ~Buffer() { check(cudaFree(data)); }
    Buffer(const Buffer &) = delete;
    Buffer & operator=(const Buffer &) = delete;

    void upload(const std::vector<T> & values) {
        check(cudaMemcpy(data, values.data(), count * sizeof(T), cudaMemcpyHostToDevice));
    }
    std::vector<T> download() const {
        std::vector<T> values(count);
        check(cudaMemcpy(values.data(), data, count * sizeof(T), cudaMemcpyDeviceToHost));
        return values;
    }
    void poison(cudaStream_t stream) { check(cudaMemsetAsync(data, 0xff, count * sizeof(T), stream)); }

    T * data = nullptr;
    const size_t count;
};

struct Shape {
    int live_tokens;
    int padded_tokens;
    int splits;
};

int p01_split_count(int padded_tokens) {
    int sms, resident_blocks;
    check(cudaDeviceGetAttribute(&sms, cudaDevAttrMultiProcessorCount, 0));
    const auto kernel = flash_attn_ext_vec<width, 2, GGML_TYPE_Q8_0, GGML_TYPE_Q8_0, false>;
    check(cudaOccupancyMaxActiveBlocksPerMultiprocessor(&resident_blocks, kernel, 128, 0));

    // Match launch_fattn's batch-invariant branch for one sequence, with
    // ntiles_dst_eff equal to the Q head count and nbatch_fa equal to width.
    const int kv_tiles = (padded_tokens + width - 1) / width;
    const int blocks_per_wave = sms * resident_blocks;
    int splits = std::min(resident_blocks, kv_tiles);
    int best_waves = 0;
    int best_efficiency = 0;
    for (int candidate = splits; candidate <= kv_tiles; ++candidate) {
        const int blocks = heads * candidate;
        const int waves = (blocks + blocks_per_wave - 1) / blocks_per_wave;
        const int efficiency = 100 * blocks / (waves * blocks_per_wave);
        if (best_efficiency >= 95 && waves > best_waves) {
            break;
        }
        if (efficiency > best_efficiency) {
            best_waves = waves;
            best_efficiency = efficiency;
            splits = candidate;
        }
    }
    std::fprintf(stderr, "P01 batch-invariant split: SMs=%d resident_blocks=%d KV_tiles=%d splits=%d\n",
                 sms, resident_blocks, kv_tiles, splits);
    return splits;
}

struct Output {
    explicit Output(int splits)
        : parts(queries * heads * width * splits + 2 * guard),
          meta(queries * heads * splits + 2 * guard),
          final(queries * heads * width + 2 * guard) {}

    void poison(cudaStream_t stream) {
        parts.poison(stream);
        meta.poison(stream);
        final.poison(stream);
    }

    Buffer<float> parts;
    Buffer<float2> meta;
    Buffer<float> final;
};

template<int columns>
void launch(const Shape & shape, cudaStream_t stream, const float * q,
            const block_q8_0 * k, const block_q8_0 * v, const half * mask, Output & output) {
    const dim3 grid((queries + columns - 1) / columns, shape.splits, heads);
    const int64_t kv_bytes = int64_t(shape.padded_tokens) * kv_row_stride;
    const int mask_row = shape.padded_tokens * sizeof(half);
    const auto kernel = flash_attn_ext_vec<width, columns, GGML_TYPE_Q8_0, GGML_TYPE_Q8_0, false>;
    const ggml_cuda_pdl_config attention({grid, dim3(32, 4), 0, stream});
    check(cudaLaunchKernelEx(&attention.cfg, kernel,
        reinterpret_cast<const char *>(q), reinterpret_cast<const char *>(k),
        reinterpret_cast<const char *>(v), reinterpret_cast<const char *>(mask),
        static_cast<const char *>(nullptr), static_cast<const int *>(nullptr),
        (shape.splits == 1 ? output.final.data : output.parts.data) + guard, output.meta.data + guard,
        1.0f / std::sqrt(float(width)), 0.0f, 1.0f, 1.0f, uint32_t(16), 0.0f,
        width, init_fastdiv_values(queries), heads, 1,
        width * heads * int(sizeof(float)), width * int(sizeof(float)), width * heads * queries * int(sizeof(float)),
        width, shape.padded_tokens, kv_heads, 1, kv_row_stride, kv_head_stride, kv_bytes,
        kv_row_stride, kv_head_stride, kv_bytes,
        queries, 1, 1, mask_row, mask_row * queries, int64_t(mask_row) * queries));

    if (shape.splits > 1) {
        const ggml_cuda_pdl_config combine({dim3(queries, heads), dim3(width),
                                           size_t(shape.splits) * sizeof(float2), stream});
        check(cudaLaunchKernelEx(&combine.cfg, flash_attn_combine_results<width>,
                                 output.parts.data + guard, output.meta.data + guard,
                                 output.final.data + guard, shape.splits));
    }
}

template<typename T>
void verify(const char * name, const Buffer<T> & control, const Buffer<T> & candidate, bool written) {
    const auto left = control.download();
    const auto right = candidate.download();
    static_assert(sizeof(T) % sizeof(float) == 0);
    for (size_t i = 0; i < left.size(); ++i) {
        const bool active = written && i >= guard && i < left.size() - guard;
        const auto * a = reinterpret_cast<const unsigned char *>(&left[i]);
        const auto * b = reinterpret_cast<const unsigned char *>(&right[i]);
        bool valid = std::memcmp(a, b, sizeof(T)) == 0;
        if (active) {
            for (size_t offset = 0; offset < sizeof(T); offset += sizeof(float)) {
                float value;
                std::memcpy(&value, a + offset, sizeof(value));
                valid = valid && std::isfinite(value);
            }
        } else {
            valid = valid && std::all_of(a, a + sizeof(T), [](unsigned char byte) { return byte == 0xff; });
        }
        if (!valid) {
            std::fprintf(stderr, "%s differs, is non-finite, or touched a guard at element %zu\n", name, i);
            std::exit(2);
        }
    }
}

void verify_output(const Shape & shape, const Output & control, const Output & candidate) {
    verify("attention partial", control.parts, candidate.parts, shape.splits > 1);
    verify("attention metadata", control.meta, candidate.meta, shape.splits > 1);
    verify("combined attention output", control.final, candidate.final, true);
}

void fill_cache(std::vector<block_q8_0> & blocks, std::mt19937 & random) {
    for (auto & block : blocks) {
        // Include positive and negative scales, signed quants, and zeros.
        block.d = __float2half(float(int(random() % 129) - 64) / 8192.0f);
        for (auto & quant : block.qs) {
            quant = int(random() % 255) - 127;
        }
    }
}

template<int columns>
cudaGraphExec_t capture(const Shape & shape, int replicas, int row_blocks, cudaStream_t stream,
                        const Buffer<float> & q, const Buffer<block_q8_0> & k,
                        const Buffer<block_q8_0> & v, const Buffer<half> & mask, Output & output) {
    check(cudaStreamBeginCapture(stream, cudaStreamCaptureModeThreadLocal));
    for (int i = 0; i < batch; ++i) {
        const size_t offset = size_t(i % replicas) * row_blocks * shape.padded_tokens;
        launch<columns>(shape, stream, q.data, k.data + offset, v.data + offset, mask.data, output);
    }
    cudaGraph_t graph;
    cudaGraphExec_t executable;
    check(cudaStreamEndCapture(stream, &graph));
    check(cudaGraphInstantiate(&executable, graph, 0));
    check(cudaGraphDestroy(graph));
    return executable;
}

void run(const Shape & shape, int replicas, bool reverse, cudaStream_t stream) {
    const int row_blocks = kv_heads * (width / QK8_0);
    const size_t layer_blocks = size_t(row_blocks) * shape.padded_tokens;

    std::mt19937 random(1389);
    Buffer<float> q(queries * heads * width);
    std::vector<float> q_values(q.count);
    for (auto & value : q_values) {
        value = float(int(random() % 2049) - 1024) / 1024.0f;
    }
    q.upload(q_values);

    Buffer<block_q8_0> k(layer_blocks * replicas);
    Buffer<block_q8_0> v(layer_blocks * replicas);
    std::vector<block_q8_0> blocks(k.count);
    fill_cache(blocks, random);
    k.upload(blocks);
    fill_cache(blocks, random);
    v.upload(blocks);
    std::vector<block_q8_0>().swap(blocks);

    Buffer<half> mask(queries * shape.padded_tokens);
    std::vector<half> mask_values(mask.count);
    for (int col = 0; col < queries; ++col) {
        for (int token = 0; token < shape.padded_tokens; ++token) {
            mask_values[col * shape.padded_tokens + token] =
                __float2half(token <= shape.live_tokens - queries + col ? 0.0f : -INFINITY);
        }
    }
    mask.upload(mask_values);

    Output control(shape.splits);
    Output candidate(shape.splits);
    check(cudaDeviceSynchronize());
    for (int replica = 0; replica < replicas; ++replica) {
        const size_t offset = replica * layer_blocks;
        control.poison(stream);
        candidate.poison(stream);
        launch<2>(shape, stream, q.data, k.data + offset, v.data + offset, mask.data, control);
        launch<3>(shape, stream, q.data, k.data + offset, v.data + offset, mask.data, candidate);
        check(cudaStreamSynchronize(stream));
        verify_output(shape, control, candidate);
    }

    const auto graph2 = capture<2>(shape, replicas, row_blocks, stream, q, k, v, mask, control);
    const auto graph3 = capture<3>(shape, replicas, row_blocks, stream, q, k, v, mask, candidate);
    // Both graphs end at the same replica as the direct checks above.
    candidate.poison(stream);
    check(cudaGraphLaunch(graph3, stream));
    check(cudaStreamSynchronize(stream));
    verify_output(shape, control, candidate);
    control.poison(stream);
    check(cudaGraphLaunch(graph2, stream));
    check(cudaStreamSynchronize(stream));
    verify_output(shape, control, candidate);
    std::fprintf(stderr, "Direct and graph parity and guards passed: live=%d padded=%d splits=%d replicas=%d\n",
                 shape.live_tokens, shape.padded_tokens, shape.splits, replicas);

    const cudaGraphExec_t graphs[] = {graph2, graph3};
    cudaEvent_t start, stop;
    check(cudaEventCreate(&start));
    check(cudaEventCreate(&stop));

    for (int round = -4; round < 12; ++round) {
        const int first = (round & 1) ^ int(reverse);
        for (int index : {first, 1 - first}) {
            check(cudaEventRecord(start, stream));
            check(cudaGraphLaunch(graphs[index], stream));
            check(cudaEventRecord(stop, stream));
            check(cudaEventSynchronize(stop));
            float milliseconds;
            check(cudaEventElapsedTime(&milliseconds, start, stop));
            std::printf("%d,%d,%d,%d,%d,%s,%d,%.5f\n", shape.live_tokens, shape.padded_tokens,
                        shape.splits, replicas, round, round < 0 ? "warmup" : "sample", index + 2,
                        milliseconds * 1000 / batch);
        }
    }
    check(cudaEventDestroy(stop));
    check(cudaEventDestroy(start));
    check(cudaGraphExecDestroy(graph3));
    check(cudaGraphExecDestroy(graph2));
}

} // namespace

int main(int argc, char ** argv) {
    const bool short_contexts = argc > 1 && std::strcmp(argv[1], "short") == 0;
    int boundary_tokens = 0;
    if (argc > 1) {
        if (std::strcmp(argv[1], "256") == 0) {
            boundary_tokens = 256;
        } else if (std::strcmp(argv[1], "512") == 0) {
            boundary_tokens = 512;
        } else if (std::strcmp(argv[1], "1024") == 0) {
            boundary_tokens = 1024;
        } else if (std::strcmp(argv[1], "8192") == 0) {
            boundary_tokens = 8192;
        }
    }
    const int order_arg = short_contexts || boundary_tokens ? 2 : 1;
    const bool reverse = argc > order_arg && std::strcmp(argv[order_arg], "reverse") == 0;
    if (argc != order_arg + int(reverse)) {
        std::fprintf(stderr, "Usage: %s [short|256|512|1024|8192] [reverse]\n", argv[0]);
        return 2;
    }
    check(cudaSetDevice(0));
    cudaStream_t stream;
    check(cudaStreamCreateWithFlags(&stream, cudaStreamNonBlocking));
    std::puts("live_tokens,padded_tokens,kv_splits,replicas,round,phase,columns,microseconds");
    std::vector<Shape> shapes;
    if (short_contexts) {
        const int splits = p01_split_count(256);
        shapes = {{125, 256, splits}, {128, 256, splits}, {256, 256, splits}};
    } else if (boundary_tokens) {
        shapes = {{boundary_tokens, boundary_tokens, p01_split_count(boundary_tokens)}};
    } else {
        shapes = {{125, 256, 1}, {4117, 4352, 11}, {30417, 30464, 11}, {30480, 30720, 11}};
    }
    for (size_t i = 0; i < shapes.size(); ++i) {
        const Shape & shape = shapes[reverse ? shapes.size() - 1 - i : i];
        if (reverse && shape.splits > 1) {
            run(shape, 8, reverse, stream);
        }
        run(shape, 1, reverse, stream);
        if (!reverse && shape.splits > 1) {
            run(shape, 8, reverse, stream);
        }
    }
    check(cudaStreamDestroy(stream));
}
