// Verify the Bonsai recurrent-state concat against an integer CPU oracle.
// Build against the pinned Prism headers and link with libggml-base and libggml-cuda.
#include "ggml.h"
#include "ggml-alloc.h"
#include "ggml-backend.h"
#include "ggml-cuda.h"

#include <cstdint>
#include <cstdio>
#include <memory>
#include <stdexcept>
#include <vector>

struct ConcatCase {
    int64_t prefix;
    int64_t width;
    int64_t rows;
    int64_t sequences;
};

static void check_case(ggml_backend_t backend, const ConcatCase & shape) {
    constexpr size_t graph_nodes = 16;
    constexpr int64_t offset = 5;
    const int64_t pitch = shape.rows + 19;
    const size_t physical_plane = pitch * shape.width;
    const size_t src0_plane = shape.prefix * shape.rows;
    const size_t dst_pitch = shape.prefix + shape.width;
    const size_t dst_plane = dst_pitch * shape.rows;
    const size_t word = sizeof(uint32_t);
    const auto ctx = std::unique_ptr<ggml_context, decltype(&ggml_free)>(
        ggml_init({8 * ggml_tensor_overhead() + ggml_graph_overhead_custom(graph_nodes, false),
                   nullptr, true}), ggml_free);
    if (!ctx) {
        throw std::runtime_error("Cannot allocate the graph context");
    }
    auto * state = ggml_new_tensor_3d(ctx.get(), GGML_TYPE_F32, shape.prefix, shape.rows, shape.sequences);
    auto * storage = ggml_new_tensor_3d(ctx.get(), GGML_TYPE_F32, pitch, shape.width, shape.sequences);
    auto * input = ggml_view_3d(ctx.get(), storage, shape.rows, shape.width, shape.sequences,
                               pitch * word, physical_plane * word, offset * word);
    auto * output = ggml_concat(ctx.get(), state, ggml_transpose(ctx.get(), input), 0);
    auto * graph = ggml_new_graph_custom(ctx.get(), graph_nodes, false);
    ggml_build_forward_expand(graph, output);
    const auto buffer = std::unique_ptr<ggml_backend_buffer, decltype(&ggml_backend_buffer_free)>(
        ggml_backend_alloc_ctx_tensors(ctx.get(), backend), ggml_backend_buffer_free);
    if (!buffer) {
        throw std::runtime_error("Cannot allocate CUDA tensors");
    }

    std::vector<uint32_t> prefix(src0_plane * shape.sequences);
    std::vector<uint32_t> physical(physical_plane * shape.sequences, 0x7FC00001u);
    std::vector<uint32_t> actual(dst_plane * shape.sequences, 0x7FC00002u);
    for (size_t i = 0; i < prefix.size(); ++i) {
        prefix[i] = 0x80000000u + i;
    }
    for (int64_t seq = 0; seq < shape.sequences; ++seq) {
        for (int64_t col = 0; col < shape.width; ++col) {
            for (int64_t row = 0; row < shape.rows; ++row) {
                physical[seq * physical_plane + col * pitch + offset + row] =
                    0x3F000000u ^ ((seq * shape.width + col) * shape.rows + row);
            }
        }
    }
    ggml_backend_tensor_set(state, prefix.data(), 0, prefix.size() * word);
    ggml_backend_tensor_set(storage, physical.data(), 0, physical.size() * word);
    ggml_backend_tensor_set(output, actual.data(), 0, actual.size() * word);
    if (ggml_backend_graph_compute(backend, graph) != GGML_STATUS_SUCCESS) {
        throw std::runtime_error("CUDA concat failed");
    }
    ggml_backend_tensor_get(output, actual.data(), 0, actual.size() * word);

    for (int64_t seq = 0; seq < shape.sequences; ++seq) {
        for (int64_t row = 0; row < shape.rows; ++row) {
            for (size_t col = 0; col < dst_pitch; ++col) {
                const uint32_t expected = col < static_cast<size_t>(shape.prefix)
                    ? prefix[seq * src0_plane + row * shape.prefix + col]
                    : physical[seq * physical_plane + (col - shape.prefix) * pitch + offset + row];
                if (actual[seq * dst_plane + row * dst_pitch + col] != expected) {
                    std::fprintf(stderr, "Mismatch at sequence %lld, row %lld, column %zu\n",
                                 static_cast<long long>(seq), static_cast<long long>(row), col);
                    throw std::runtime_error("CUDA concat differs from the CPU oracle");
                }
            }
        }
    }
}

int main() {
    const auto backend = std::unique_ptr<ggml_backend, decltype(&ggml_backend_free)>(
        ggml_backend_cuda_init(0), ggml_backend_free);
    if (!backend) {
        std::fputs("CUDA0 is unavailable\n", stderr);
        return 2;
    }
    try {
        for (const int64_t width : {1, 2, 3, 31, 32, 33, 511, 512, 513}) {
            check_case(backend.get(), {3, width, 10240, 1});
        }
        for (const ConcatCase & shape : {ConcatCase{3, 33, 10241, 1}, {3, 3, 31, 1},
                                         {1, 32, 10240, 1}, {8, 32, 10240, 1},
                                         {9, 32, 10240, 1}, {3, 3, 10240, 2}}) {
            check_case(backend.get(), shape);
        }
    } catch (const std::exception & error) {
        std::fprintf(stderr, "%s\n", error.what());
        return 1;
    }
    std::puts("15 bit-exact padded-view CUDA concat cases passed");
}
