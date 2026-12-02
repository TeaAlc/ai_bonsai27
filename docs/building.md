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

The build entry point is now `image_build.sh` (formerly `build.sh`). Local
repository copies under `other_repo/` are excluded from Git and build snapshots.
Preparation, build, release, tag, and push share a checkout lock. Temporary build
files use `/tmp/bonsai27/`, or the standard `TMPDIR` override.
Podman may spool complete multi-stage image layers there. On hosts with a small
RAM-backed `/tmp`, select a disk-backed directory, for example
`mkdir -p results/build-tmp && TMPDIR="$PWD/results/build-tmp" ./image_build.sh`.

A separate packing stage replaces SHA256-identical backend libraries with
relative links to a shared copy before copying runtimes into the final image.
All selected backends, distinct library versions, licenses and original checksum
manifests remain available. Verified host bundles are never rewritten. The
packing tool identity is included in the build receipt.

### Optional PQ2_0 MTP image

The default is Bonsai 2.5 PTQ1_0 with MTP. The optional image uses the
official `Ternary-Bonsai-2.5-27B-PQ2_0-mtp.gguf` with its integrated draft head
and the same BF16 CPU vision projector. Both formats are pinned at revision
`28a7093cc25bc151cc2b284c5570f12ce343fdcf`. The 7,492,338,944-byte PQ2_0 file
has SHA256 `ededc9fc0a8a6a8dd30914d107b2d2ce7674d789f1d05a1a481f240609aa6c23`.
[Pinned upstream artifacts](https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF/tree/28a7093cc25bc151cc2b284c5570f12ce343fdcf)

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

See [recorded PQ2 measurements](history/llm-measurements-20261003.md#pq2-image-validation)
for the local comparison supporting the default.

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

For native reasoning-control research, a separate opt-in SM89 profile uses the
newer pinned Prism source and the mandatory reasoning-controls patch:

```bash
BONSAI_BUILD_JOBS=2 ./tools/build-ada-reasoning-backend.sh
./image_build.sh --ada-reasoning-source
```

It is prepared under `data/backends/ada-reasoning-source/runtime` and must be
selected explicitly for image construction. An ordinary build keeps the normal
Ada selection. The image label `io.bonsai.backend.ada-profile` and build receipt
identify the chosen profile; the packaged runtime still occupies the SM89 Ada
runtime path. Existing source revisions, bundles and the SM120 profile are
preserved. This experimental profile passed identified text, vision and coding
API checks on the RTX4070 Ti Super VM; see the separate
[synthetic results](research/synthetic-reasoning-60.md) for its measured quality
and token costs. Native controls do not by themselves establish a speedup.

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

## Runtime architecture and validation

See [container architecture](architecture.md) for startup, services, ports,
GPU ownership and persistent data. Acceptance checks and dated results are
documented in [validation](validation.md).
