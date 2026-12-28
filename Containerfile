# NInfer-all ships Linux binaries for Debian 13. Keep its userspace private
# so the Bonsai and image Python runtimes retain their Ubuntu dependencies.
FROM docker.io/library/debian:13-slim@sha256:110eb7328fd5fe79e6ffe98b9049db1d444f645f6978f5b3575aefdf998d4dea AS neutrino-runtime
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl libstdc++6 zlib1g zstd && rm -rf /var/lib/apt/lists/*
COPY data/neutrino/runtime-archive.sh /tmp/runtime-archive.sh
RUN bash /tmp/runtime-archive.sh
COPY data/neutrino/install-runtime.sh /tmp/install-runtime.sh
RUN bash /tmp/install-runtime.sh

# Compile the standalone driver probe separately from the runtime.
FROM docker.io/library/ubuntu:24.04@sha256:008173c23f95b170204355c12626cb5a965d779a7e1283b09e9cffbb1bf33ca3 AS gpu-probe-build
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev && rm -rf /var/lib/apt/lists/*
COPY data/gpu/compute-capability.c /src/compute-capability.c
RUN gcc -O2 -Wall -Wextra -Werror /src/compute-capability.c -ldl -o /cuda-compute-capability

FROM docker.io/library/ubuntu:24.04@sha256:008173c23f95b170204355c12626cb5a965d779a7e1283b09e9cffbb1bf33ca3 AS image-runtime-base
# HTTPS downloads are needed only when a mounted model file is missing.
RUN apt-get update && apt-get install -y --no-install-recommends \
    bash coreutils curl ca-certificates util-linux libc-bin libstdc++6 libgcc-s1 python3 python3-venv gcc python3-dev \
    && rm -rf /var/lib/apt/lists/*
# Keep the large Python/CUDA dependency layer independent of changing server
# sources. GCC is required by Triton's runtime JIT, not for building llama.cpp.
COPY data/image/requirements.txt /opt/bonsai/image/requirements.txt
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/opt/bonsai/image/upstream:/opt/bonsai/image
RUN python3 -m venv /opt/bonsai/image-env && /opt/bonsai/image-env/bin/pip install --no-compile --no-cache-dir -r /opt/bonsai/image/requirements.txt
# Pack backends in a separate stage: deleting duplicates in a later runtime
# layer would leave their original bytes in the distributed image.
FROM image-runtime-base AS backend-pack
COPY tools/deduplicate-runtime.py /tmp/deduplicate-runtime.py
COPY data/backends/blackwell/runtime/ /packed/opt/bonsai/blackwell/
COPY data/backends/ampere-ada/runtime/ /packed/opt/bonsai/ampere-ada/
COPY data/backends/ada-source/runtime/ /packed/opt/bonsai/ada-source/
COPY data/backends/blackwell-source/runtime/ /packed/opt/bonsai/blackwell-source/
COPY data/backends/bonsai-inference-source/runtime/ /packed/opt/bonsai/experimental/sm120/
RUN python3 -B /tmp/deduplicate-runtime.py /packed/opt/bonsai

FROM image-runtime-base
COPY --from=backend-pack /packed/opt/bonsai/ /opt/bonsai/
COPY --from=neutrino-runtime /runtime/ /opt/bonsai/neutrino-runtime/
COPY data/neutrino/model.sh /opt/bonsai/neutrino-model.sh
COPY data/config.sh /opt/bonsai/config.sh
COPY data/logging.sh /opt/bonsai/logging.sh
COPY entrypoint.sh /usr/local/bin/bonsai-server
COPY data/models/download.sh /opt/bonsai/download-models.sh
COPY data/gpu/settings.sh /opt/bonsai/settings.sh
COPY data/gpu/detect.sh /opt/bonsai/detect-gpu.sh
COPY data/gpu/check-runtime.sh /opt/bonsai/check-runtime.sh
COPY data/image/ /opt/bonsai/image/
ENV BONSAI_IMAGE_ENABLED=1 BONSAI_IMAGE_LLM_ENABLED=1 BONSAI_IMAGE_PROFILE=staged BONSAI_IMAGE_ENCODER=native
COPY --from=gpu-probe-build /cuda-compute-capability /opt/bonsai/cuda-compute-capability
ARG BONSAI_MODEL_VARIANT=ptq1_0
ARG BONSAI_MODEL_FILE=Ternary-Bonsai-2.5-27B-PTQ1_0-mtp.gguf
ARG BONSAI_BLACKWELL_PROFILE=blackwell
ENV BONSAI_BLACKWELL_PROFILE=${BONSAI_BLACKWELL_PROFILE}
ENV BONSAI_LLM_MODEL=bonsai2-27b BONSAI_CTX_SIZE=32000 BONSAI_REASONING_EFFORT=medium BONSAI_MODEL_VARIANT=${BONSAI_MODEL_VARIANT} BONSAI_MODEL=/models/${BONSAI_MODEL_FILE} GGML_CUDA_BATCH_INVARIANT=1
# Docker's NVIDIA runtime must inject CUDA compute libraries, not just NVML tools.
ENV NVIDIA_DRIVER_CAPABILITIES=compute,utility
# Copies through Windows filesystems can lose executable permission bits.
# Restore installation modes in the image without changing verified file bytes.
RUN find /opt/bonsai -type f -path "*/bin/*" -exec chmod 0755 {} +
# Builds have no GPU driver mount. Every other runtime dependency must resolve.
RUN bash /opt/bonsai/check-runtime.sh --allow-missing-driver
COPY LICENSE /opt/bonsai/LICENSE
LABEL org.opencontainers.image.licenses="LicenseRef-MITNC-1.0"
EXPOSE 8080 8081
ENTRYPOINT ["/usr/local/bin/bonsai-server"]
