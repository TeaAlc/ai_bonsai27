#include "mtmd.h"

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dlfcn.h>

extern "C" mtmd_context * mtmd_init_from_file(
        const char *path, const llama_model *model, mtmd_context_params parameters) {
    const auto initialize = reinterpret_cast<decltype(&mtmd_init_from_file)>(
        dlsym(RTLD_NEXT, "mtmd_init_from_file"));
    const char *requested = std::getenv("BONSAI_E19_VISION_THREADS");
    if (initialize == nullptr || requested == nullptr ||
            (std::strcmp(requested, "16") != 0 && std::strcmp(requested, "24") != 0) ||
            parameters.use_gpu || parameters.n_threads != 24) {
        std::fputs("E19: unexpected encoder configuration or missing libmtmd export\n", stderr);
        std::abort();
    }

    parameters.n_threads = std::strcmp(requested, "16") == 0 ? 16 : 24;
    std::fprintf(stderr, "E19: CPU encoder threads inherited=24 actual=%d\n", parameters.n_threads);
    return initialize(path, model, parameters);
}
