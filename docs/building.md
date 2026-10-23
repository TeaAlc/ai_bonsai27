# Building the container

[Back to README](../README.md). Run commands from the repository root.

## Local builds

```bash
BONSAI_MODEL_DIR="$PWD/models" ./prepare.sh
./image_build.sh
BONSAI_MODEL_DIR="$PWD/models" ./run.sh
```

Use the same `BONSAI_MODEL_DIR` for `prepare.sh` if downloading models there.
Preparation downloads and verifies model pins and both published backend
bundles; image creation belongs to `image_build.sh`. Models remain outside the image.
The build verifies immutable source/backend snapshots, records dependency
inventories in `results/last-build.json`, and tags the result with its calculated
SemVer and `localhost/bonsai2-27b:latest`. Development builds retain a dirty label.

The pinned semrel tool lives under `tools/`; version calculation uses complete
local Git history and reachable stable tags. Builds never tag Git or publish
implicitly. See [release and publication procedures](releases.md),
[data layout](../data/README.md), and [dependency pins](../RECHERCHE.md).
The imported changes passed fresh GPU/API QA on this WSL2 notebook: 18/18
checks, vision, coding, and 16k/8k context verification. See the
[dated integration validation](validation.md#local-integration-verification--2026-10-02).

The build entry point is now `image_build.sh` (formerly `build.sh`). Local
repository copies under `other_repo/` are excluded from Git and build snapshots.
Preparation, build, release, tag, and push share a checkout lock. Temporary build
files use `/tmp/bonsai27/`, or the standard `TMPDIR` override.

### Optional PQ2_0 MTP image

The default remains PTQ1_0 MTP Lean. The optional PQ2_0 model is
[decent-jawfish/Bonsai-2-27B-PQ2_0-MTP.gguf](https://huggingface.co/decent-jawfish/bonsai-2-27b-mtp),
revision `5edf5f552d45e40b81f0255a8bb443af35850722`, SHA256
`78df4279d40ebebdccfd2dae0e9d4847afee52e94f48f3542ae9437220dbd847`.
Its 7,557,178,656-byte file preserves the official PQ2_0 body and adds a Qwen3.8
MTP head. The pinned native backend supports its required Hadamard correction.
It uses the same pinned BF16 vision projector on CPU.

```bash
# Check actual CUDA access before downloading; then reuse the persistent cache.
BONSAI_MODEL_VARIANT=pq2_0 ./download_models.sh
./image_build.sh --pq2
BONSAI_IMAGE=localhost/bonsai2-27b-pq2-0:latest ./run.sh
```

The build creates SemVer and `latest` tags under `localhost/bonsai2-27b-pq2-0`,
preserving the regular PTQ1_0 image tags. `results/last-build.json` identifies
the most recent build, including its model variant, file, revision and SHA256;
after a PQ2 build it identifies the PQ2 image. Both variants retain backend
batch/microbatch defaults, 32,000 context, MTP depth 2, CUDA0-only language
weights and caches, q8_0 KV, Flash Attention and medium reasoning. Model weights
remain in the host cache rather than image layers. No image is published by building.

The local `1.5.1` PQ2 test image passed fresh API/vision/coding QA (18 audit
checks). Three uncached 30,000-token runs averaged 57.499 s prefill, compared
with the earlier PTQ baseline of 55.209 s; PQ2 took 4.15% longer here. Global
VRAM peaks were 11,398 versus 10,715 MiB; they include other host GPU use.
The baseline was not interleaved. PTQ1_0 therefore remains the default.
A full codec audit confirms equal main weight codes/scales and equal remaining
tensor spans for these exact PTQ/PQ pins. The pinned backend already contains
the newer PTQ prefill optimizations; older throughput tables are not a universal
packing ranking.
See [packing research and measured limits](../RECHERCHE.md) and
[identified results](../data/research/pq2-0-mtp-20261003/measurements.json).

## Optional Ada source backend

Prepared source backends are included automatically by `image_build.sh`; this
preserves the specialized Ada runtime during subsequent builds. Without a
prepared source runtime, the corresponding published bundle remains available.
An Ada source build of
PrismML's fork at `88c4bc60b9c9578f134385be9535e853f2db9b9f` includes the merged
Ada PTQ1, MTP, and native quantized Flash Attention changes researched on
2026-10-01. Prepare it separately, then create the image through the usual build
workflow (run `./prepare.sh` first if the published bundles are missing):

```bash
./tools/build-ada-backend.sh
./image_build.sh --ada-source
./run.sh
```

The compiler image and source archive are pinned by digest/SHA256. Compilation
runs inside Podman and requires working CUDA injection for linking, Internet
access for compiler packages, approximately 8 GB of temporary build space, and
several minutes. `BONSAI_BUILD_JOBS` accepts 1–64 and defaults to 8; reduce it on
hosts with little RAM. The prepared runtime, licenses, complete file inventory,
and build provenance stay under `data/backends/ada-source/runtime/` and are
excluded from Git. The build receipt includes the optional runtime identity and
compiler inventory. An ordinary `./image_build.sh` rebuild retains all prepared
source runtimes. Use `--published-only` explicitly to build the two original
bundles without either specialized runtime.

The optional image selects this backend only on compute capability 8.9. The
original Ampere 8.6 and Blackwell 12.0 bundles remain available. Runtime testing
of this optional build was performed only on an RTX 4070 Ti SUPER in a native
Linux KVM guest with NVIDIA CDI. GPU-only language-model placement, CPU BF16
vision, 32,000-token default context, MTP=2, q8_0 caches, and batch invariance
remain unchanged.
## Specialized Blackwell source backend

Build the native SM120 Prism runtime alongside the existing Ada runtime:

```bash
./prepare.sh
./tools/build-ada-backend.sh       # skip if its verified runtime is already prepared
./tools/build-blackwell-backend.sh
./image_build.sh --ada-source --blackwell-source
./run.sh
```

The explicit image flags require both source runtimes to be present. Subsequent
ordinary builds automatically retain prepared runtimes. The image also keeps
both published bundles for Ampere support and compatibility builds. GPU detection
selects `/opt/bonsai/ada-source` on 8.9 and `/opt/bonsai/blackwell-source` on 12.0;
`BONSAI_GPU_BACKEND` continues to accept only `ampere-ada` or `blackwell`.

Blackwell source revision, archive SHA256, CUDA compiler image digest, native
architecture, complete runtime inventory, licenses, and actual CMake settings
are verified and recorded. Files remain under
`data/backends/blackwell-source/runtime/`, excluded from Git. The build requires
Internet access, working GPU injection, temporary disk space, and several
minutes; `BONSAI_BUILD_JOBS` accepts 1–64 (default 8). The host needs no CUDA SDK
or sudo. Default inference retains MTP=2, main/draft q8_0, Flash Attention,
32,000-token context, GPU-only LLM placement, and BF16 vision on CPU.

A failed native Blackwell compilation retains its temporary directory and logs
its path. Resume that exact pinned build with
`./tools/build-blackwell-backend.sh --resume /tmp/bonsai27/blackwell-source.XXXXXX`.
Successful preparation removes its temporary sources and objects. Both native
builders snapshot their compiler scripts before a long build. Image creation
checks `TMPDIR` space before copying runtime snapshots; a small `/tmp` RAM
filesystem may require freeing temporary files or selecting a larger `TMPDIR`.
The standard default remains `/tmp/bonsai27/`.

## Service architecture

The image bundles llama-server, the image REST gateway and the MCP service.
With image generation enabled, the public gateway serves port 8080 and forwards
LLM requests to llama-server on loopback port 8082. MCP uses REST and never
loads a second CUDA image runtime. The REST process serializes image requests.
Image-only mode omits LLM loading and downloads. Model artifacts remain outside
the image in /models; saved outputs belong in /outputs. See
[image integration](image-generation.md) for service modes, inputs and outputs,
[reference conditioning](image-references.md) for the production reference path,
and [validation](validation.md) for acceptance evidence.
