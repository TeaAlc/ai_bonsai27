![Unicorns grazing in a sunny fairyland meadow with a rainbow and castle](assets/fairyland-unicorns-1080p.png)

# Bonsai 2 27B with Vision in Podman

Run Bonsai 2, based on Qwen3.8-27B, through a Bonsai-compatible `llama-server`
and its OpenAI-compatible API. The language model, embeddings, MTP head, KV
caches, and recurrent state stay on CUDA0. The separate BF16 vision encoder
and projector run on CPU and system RAM.

Defaults: **32,000-token context, MTP=2, Flash Attention, q8_0 main/draft KV
caches**, and API model ID **`bonsai2-27b`**. MTP=2 is the standard on
**Ampere, Ada, and Blackwell**, including both published and native backends.
Performance benchmarks always enable thinking with **`medium`** reasoning.
The host API binds to all IPv4 interfaces (`0.0.0.0`) by default.
Set `BONSAI_BIND_ADDRESS=127.0.0.1` for local-only access.

- [Documentation website and model-built game demo](#documentation-website)
- [Quick start](#quick-start)
- [GPU requirements and host setup](#gpu-requirements-and-host-setup)
- [Configuration](#configuration)
- [Model cache](#model-cache)
- [Local builds](#local-builds)
- [API examples](#api-examples)
- [Ternary image generation through REST and MCP](#ternary-image-generation-through-rest-and-mcp)
- [Text benchmark](#text-conversation-benchmark)
- [Performance and validation](#performance-and-validation)
- [Desktop setup](docs/desktop.md), [releases and publication](docs/releases.md), [validation details](docs/validation.md)

## Documentation website

Open the [documentation website](https://teaalc.github.io/ai_bonsai27/) for the
browser game and the documentation index.
**[DWARF BUSTER](https://teaalc.github.io/ai_bonsai27/game/) is a playable demo built by the
model running in the container.** It is a self-contained HTML5 Canvas survival
game with procedural graphics and synthesized sound.
Documents are rendered as HTML, with links to their Markdown sources.
The site works without external services or JavaScript dependencies; the
reader uses a small local script to select the requested document.

To serve the complete site locally from the repository root:

```bash
python3 -B -m http.server 8888 --bind 127.0.0.1
```

Visit `http://127.0.0.1:8888/docs/`. You can also open `docs/index.html` directly.
When hosting, serve the repository root so the root README, research overview,
and referenced assets remain available. The game requires a desktop keyboard
and mouse. After editing Markdown documents, regenerate the bundled reader:

```bash
node tools/build-docs.mjs
```

The generator uses the included MIT-licensed marked 18.0.11 renderer; no package
installation is needed. Add new document links to `docs/index.html` as needed.

## Quick start

Run from the project directory inside Linux or WSL2, with working GPU access:

```bash
podman pull ghcr.io/teaalc/ai_bonsai27:latest
BONSAI_IMAGE=ghcr.io/teaalc/ai_bonsai27:latest \
BONSAI_MODEL_DIR="$HOME/bonsai-models" ./run.sh
podman logs -f bonsai2-27b
```

Press Ctrl+C to stop following logs; the container keeps running. Once loading
finishes, check readiness and send the included vision example:

```bash
curl --fail http://localhost:8080/health
./simple_request.sh
```

Missing models are downloaded from pinned revisions and SHA256-verified on first
start. The image does not contain the model files. Later starts reuse the
persistent cache. Internet access is needed for uncached images and models.

`run.sh` configures GPU access and mounts automatically. Its default image is
`localhost/bonsai2-27b:latest`, the last successful local build. If the selected
image is absent, it prompts for a remote reference; Enter accepts
`ghcr.io/teaalc/ai_bonsai27:latest`. A failed pull or closed stdin stops startup.
For unattended use, pre-pull the selected image as shown above.

The default container name must be unused, and port 8080 must be available.
To change creation settings, recreate the container while retaining its cache:

```bash
podman stop bonsai2-27b
podman rm bonsai2-27b
BONSAI_IMAGE=ghcr.io/teaalc/ai_bonsai27:latest \
BONSAI_MODEL_DIR="$HOME/bonsai-models" \
BONSAI_CTX_SIZE=16384 BONSAI_PORT=8081 ./run.sh
BONSAI_BIND_ADDRESS=127.0.0.1 ./run.sh  # Explicit local-only access
```

## GPU requirements and host setup

Use x86-64 Linux or WSL2, Bash, rootless Podman, Git, `curl`, `tar`, and
`sha256sum`. Python 3.11 or newer is needed for build and evidence tooling, request scripts,
and tests. Local build tooling uses `flock`; model-cache locks do not.

| GPU family | Compute capability | Image backend |
| --- | --- | --- |
| Ampere, e.g. RTX 30 series | 8.6 | Pinned Ampere/Ada bundle |
| Ada, e.g. RTX 40 series | 8.9 | Pinned Ampere/Ada bundle; optional optimized Ada build |
| Blackwell, e.g. RTX 50 series | 12.0 | Native SM120 Prism build when included; pinned Blackwell bundle otherwise |

Other compute capabilities are rejected before model downloads. These support
limits do not include every GPU marketed under those architecture names.
All three supported capabilities remain available in an image containing both
specialized backends: Ada source is selected only on 8.9, Blackwell source
only on 12.0, and Ampere 8.6 keeps its published bundle.

Enough VRAM is required for the entire LLM and context state: memory pressure
fails startup rather than automatically offloading to CPU. A 32,000-token allocation and medium-reasoning benchmark passed on a 12 GB
RTX 5070 Ti Laptop GPU, with 9,516 MiB peak total GPU memory. Earlier 16k
setups were tested on that GPU and a 16 GB RTX 4070 Ti SUPER.
Larger context windows need additional memory; support limits do not guarantee
that a requested window fits your GPU.

- **Native Linux:** working NVIDIA host drivers and NVIDIA Container Toolkit/CDI.
  Podman uses `--device nvidia.com/gpu=all`.
- **WSL2:** working NVIDIA Windows drivers, `/dev/dxg`, and `/usr/lib/wsl`.
  `run.sh` mounts the driver directory read-only. Do not install a separate
  Linux NVIDIA driver for this WSL2 route.
- **Desktop engines:** GPU access must exist in the selected engine/VM.
  Stock Podman Desktop Hyper-V does not provide the documented NVIDIA GPU
  route. An independently GPU-provisioned Linux guest is conditional and
  untested. See [Desktop and direct-engine setup](docs/desktop.md).

### Native Linux setup and diagnostics

Use one installer for NVIDIA drivers, Podman, and Toolkit/CDI on Linux Mint,
Ubuntu, or Debian. Run it as your normal user; package/configuration changes
prompt through `sudo`, and APT retains its confirmation prompts:

```bash
./install_nvidia.sh
./install_nvidia.sh --check --verify-container
./run.sh
```

The default mode keeps a working NVIDIA driver and existing Podman. If the
host driver is missing or broken, Mint/Ubuntu use the distribution-recommended
package; Debian uses `nvidia-driver` and requires administrator-enabled
contrib/non-free/non-free-firmware sources. A driver install exits with status
3: reboot, complete Secure Boot/MOK enrollment if requested, and rerun. The
script never reboots automatically. WSL and other distributions are rejected.

For rootless Podman, the installer uses NVIDIA's signed production APT
repository and `nvidia-container-toolkit-base` (CDI CLI/hooks). No host CUDA
SDK/development toolkit is needed: the image provides CUDA runtime libraries,
while the host supplies the driver. See [NVIDIA's toolkit requirements](https://github.com/NVIDIA/nvidia-container-toolkit)
and [CDI support](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/cdi-support.html).
Docker daemon configuration is outside this Podman installer.

```bash
./install_nvidia.sh --check                  # diagnostics; no host changes
./install_nvidia.sh --repair-cdi             # refresh CDI, no package downloads
./install_nvidia.sh --check --image localhost/bonsai2-27b:latest
./install_nvidia.sh --check --log /tmp/nvidia-diagnostics.log
```

Logs are private files under `results/nvidia-setup/`, or the selected new
`--log` path. They capture OS/kernel, NVIDIA PCI devices, Secure Boot/module
status, GPU/driver/VRAM/capability, installed packages, actual Podman/rootless
runtime, Toolkit version, CDI paths/permissions/checksums, refresh-service
status/recent journal, image identity, and CUDA verification errors. Commands
and credentials are not dumped. `--check` writes its log and may run temporary
probe containers, but does not modify host packages or configuration.

With a cached project image, checks run its actual CUDA probe and dependency
validator through CDI, without networking, model mounts, or inference. No image
is pulled implicitly. Without that image, ordinary checks explicitly report
container CUDA as unverified; `--verify-container` requires verification and
fails if the image is missing. Root execution tests root's Podman store rather
than the normal user's rootless setup, so prefer running as your normal user.

CDI regeneration backs up an existing spec and avoids conflicting copies in
`/etc/cdi` and `/var/run/cdi`. For Podman 4, the supported
`no-additional-gids-for-device-nodes` compatibility flag is persisted for the
CDI refresh service. It omits supplementary device groups: if your host relies
on those permissions, upgrade Podman. Existing conflicting refresh flags or
duplicate CDI specs stop setup for manual review. All setup logic lives in
`install_nvidia.sh`; the previous installer scripts have been removed.

## Configuration

### Host startup variables

These are all environment variables read by `run.sh`:

| Variable | Default | Purpose |
| --- | --- | --- |
| `BONSAI_MODEL_DIR` | Caller’s current directory | Host directory mounted read/write at `/models`; created if missing |
| `BONSAI_CTX_SIZE` | `32000` | Context window in tokens; integer 512–262144 (VRAM permitting) |
| `BONSAI_REASONING_EFFORT` | `medium` | Reasoning effort: `low`, `medium`, or `xhigh` |
| `BONSAI_PORT` | `8080` | Available host TCP port, 1–65535 |
| `BONSAI_BIND_ADDRESS` | `0.0.0.0` | Host IPv4 bind address: all interfaces by default; `127.0.0.1` for local-only access, or a specific host IPv4 address |
| `BONSAI_IMAGE` | `localhost/bonsai2-27b:latest` | Preferred local image; if missing, prompts for a remote reference (default `ghcr.io/teaalc/ai_bonsai27:latest`) |
| `BONSAI_GPU_BACKEND` | Automatic | Empty, `blackwell` (12.0), or `ampere-ada` (8.6/8.9); override must match CUDA device 0 |
| `BONSAI_CONTAINER_NAME` | `bonsai2-27b` | Container name; select a unique name for independent instances |
| `BONSAI_DOWNLOAD_WAIT_SECONDS` | `600` | Shared-cache lock wait, integer 1–86400 seconds |
| `BONSAI_DOWNLOAD_TIMEOUT` | `3600` | Per-attempt HTTP limit, integer 1–86400 seconds |

`BONSAI_CTX_SIZE` must be a decimal integer from 512 to 262144. Leading zeros are normalized; oversized integers are rejected before arithmetic. The upper bound follows the model's supported context and does not guarantee available VRAM. `BONSAI_REASONING_EFFORT` accepts `low`, `medium`, or `xhigh` (default: `medium`). The official model default is `xhigh`; `medium` gives shorter reasoning. The model accepts `low` but it may behave much like `xhigh`; `high` is invalid and can cause an HTTP 500. Larger contexts need more VRAM. A 128k allocation/startup check passed on the Ada host, but filled-window performance and recall have not been validated. See the [official model card](https://huggingface.co/prism-ml/Ternary-Bonsai-2-27B-gguf) and [known issues](https://huggingface.co/prism-ml/Ternary-Bonsai-2-27B-gguf/blob/main/KNOWN_ISSUES.md).

Optional positional arguments passed to `run.sh` are forwarded to `llama-server`, for example `./run.sh --log-verbose`. Additional server flags can override the defaults, so preserve the GPU-only language-model and CPU vision settings. `BONSAI_BASE_URL` configures request scripts; it does not change the container binding. `BONSAI_GPU_BACKEND` is forwarded when supplied and validated against the detected device; `BONSAI_MODEL` and `BONSAI_MMPROJ` are container entrypoint settings and are not forwarded from the host environment by `run.sh`. For status and logs, use `podman ps` and `podman logs -f bonsai2-27b`.

### Container-only settings and client settings

| Variable | Default | Scope / purpose |
| --- | --- | --- |
| `BONSAI_MODEL` | `/models/Ternary-Bonsai-2-27B-PTQ1_0-mtp-lean.gguf` | Container LLM path |
| `BONSAI_MODEL_VARIANT` | `ptq1_0`; `pq2_0` in the optional PQ2 image | Pinned download profile baked into the image; also selects host `download_models.sh` / `prepare.sh` artifacts |
| `BONSAI_MMPROJ` | `/models/Ternary-Bonsai-2-27B-mmproj-BF16.gguf` | Container vision-projector path |
| `NVIDIA_DRIVER_CAPABILITIES` | `compute,utility` | NVIDIA runtime; keep CUDA compute enabled |
| `GGML_CUDA_BATCH_INVARIANT` | `1` | Container CUDA batch invariance |
| `BONSAI_BASE_URL` | `http://localhost:8080` | Request/test client endpoint; does not publish ports |
| `BONSAI_BENCHMARK_RESULT` | Unique file under `results/text-benchmark/` | Text benchmark output path |

The startup table's context, reasoning, backend, and download-limit settings are
passed into the container by `run.sh`; model directory, image, port, and container
name configure the host engine. In a Desktop dialog, mount `/models`, publish port 8080 on the desired host interface,
and enable GPU devices separately. Keep the image entrypoint. Missing files at
custom container model paths receive the same pinned artifacts, not models
selected by filename. CUDA device 0 is checked through the bundled driver probe,
with `nvidia-smi` as a fallback; an explicit backend must match the actual GPU.

## Model cache

`BONSAI_MODEL_DIR` is a writable persistent host directory, defaulting to the
caller's current directory and mounted at `/models`. Relative paths resolve
against the invoking directory. Reuse the same directory for downloads and runs:

```bash
BONSAI_MODEL_DIR="$HOME/bonsai-models" ./download_models.sh
BONSAI_MODEL_DIR="$HOME/bonsai-models" ./download_models.sh --verify
BONSAI_MODEL_DIR="$HOME/bonsai-models" ./download_models.sh --repair
```

The shared host/container downloader uses these pinned files:

- `Ternary-Bonsai-2-27B-PTQ1_0-mtp-lean.gguf`
- `Ternary-Bonsai-2-27B-mmproj-BF16.gguf`

Existing nonempty readable files are reused without automatic checksum checks.
`--verify` explicitly checks pinned cache contents; `--repair` replaces damaged
pinned files after a verified download. Custom paths are not checked against
those pins automatically.

Downloads resume `.part` files and rename them after checksum verification.
Atomic `.lock.d` directory locks support shared filesystems without `flock`.
Each attempt has a 30-second connection timeout, a stalled-transfer limit, and
the configurable HTTP timeout. Handled stop signals cancel the download worker
and release its owned lock. After a forced shutdown, remove a stale lock and
its temporary status file only after all downloads sharing the cache have
stopped. Keep `.part` files for resumption. Old `.lock` files are unused; stop
old flock-based containers before sharing their cache with this downloader.

## Local builds

```bash
./prepare.sh
./image_build.sh
BONSAI_MODEL_DIR="$HOME/bonsai-models" ./run.sh
```

Use the same `BONSAI_MODEL_DIR` for `prepare.sh` if downloading models there.
Preparation downloads and verifies model pins and both published backend
bundles; image creation belongs to `image_build.sh`. Models remain outside the image.
The build verifies immutable source/backend snapshots, records dependency
inventories in `results/last-build.json`, and tags the result with its calculated
SemVer and `localhost/bonsai2-27b:latest`. Development builds retain a dirty label.

The pinned semrel tool lives under `tools/`; version calculation uses complete
local Git history and reachable stable tags. Builds never tag Git or publish
implicitly. See [release and publication procedures](docs/releases.md),
[data layout](data/README.md), and [dependency pins](RECHERCHE.md).
The imported changes passed fresh GPU/API QA on this WSL2 notebook: 18/18
checks, vision, coding, and 16k/8k context verification. See the
[dated integration validation](docs/validation.md#local-integration-verification--2026-10-02).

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
See [packing research and measured limits](RECHERCHE.md) and
[identified results](data/research/pq2-0-mtp-20261003/measurements.json).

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

## API examples

Text chat:

```bash
curl -s http://127.0.0.1:8080/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"bonsai2-27b","messages":[{"role":"user","content":"What is 19 + 23?"}],"max_tokens":128,"chat_template_kwargs":{"enable_thinking":false}}'
```

Vision uses the same endpoint and an OpenAI-style `image_url` content block. This standard-library Python example sends a local PNG as a data URL:

```python
import base64
import json
import urllib.request
from pathlib import Path

image = base64.b64encode(Path("image.png").read_bytes()).decode("ascii")
payload = {
    "model": "bonsai2-27b",
    "messages": [{"role": "user", "content": [
        {"type": "text", "text": "Describe this image briefly."},
        {"type": "image_url", "image_url": {
            "url": "data:image/png;base64," + image
        }},
    ]}],
    "max_tokens": 256,
    "chat_template_kwargs": {"enable_thinking": False},
}
request = urllib.request.Request(
    "http://127.0.0.1:8080/v1/chat/completions",
    data=json.dumps(payload).encode(),
    headers={"Content-Type": "application/json"},
)
with urllib.request.urlopen(request, timeout=600) as response:
    result = json.load(response)
print(result["choices"][0]["message"]["content"])
```

The short examples disable thinking so their output limits leave room for an answer. For reasoning requests, omit that override and provide a larger `max_tokens` allowance within the available context; reasoning tokens count toward that limit. PNG and JPEG data URLs are supported. `--no-mmproj-offload` keeps the BF16 vision weights and encoder computation on CPU; the language model processes the resulting image tokens on CUDA. The projector file is 931,145,856 bytes, and the observed CPU compute buffer was about 248 MiB. Image size also affects runtime and memory use.

## Quick vision request

Run `./simple_request.sh` to send the included [1920×1080 fairyland image](assets/fairyland-unicorns-1080p.png) to the local API with the question “What is visible in this image?” and print the complete response as indented JSON. The image shows grazing unicorns on a green meadow, bright sunshine, green trees, a rainbow, and a distant fairy-tale castle. The full-size image was tested successfully: the model identified the unicorns, rainbow, castle, and surrounding landscape. The script needs Python 3 but no extra Python packages. An optional `hostname[:port]` argument selects the API server. The default host is `localhost` and the default port is `8080`:

```bash
./simple_request.sh                    # localhost:8080
./simple_request.sh notebook           # notebook:8080
./simple_request.sh notebook:8081      # notebook:8081
```

An explicit argument overrides `BONSAI_BASE_URL`; without an argument, the environment variable remains supported. Remote access requires the server's API to be reachable from your machine; `run.sh` publishes on all IPv4 interfaces by default; `BONSAI_BIND_ADDRESS=127.0.0.1` restricts access to the host.
## Text conversation benchmark

Both example clients connect directly, ignoring inherited HTTP(S) proxy variables. Connection errors list failures for every resolved IPv4/IPv6 address. For a remote hostname, the server must publish port 8080 on its LAN interface and the firewall must allow access. The project’s `run.sh` publishes on `0.0.0.0` by default. Use the server’s LAN hostname/address in clients, not `0.0.0.0`. A refused IPv4 connection followed by unreachable IPv6 addresses indicates server/network configuration, not an invalid hostname argument.

With a running server, run `simple_text_benchmark.sh`:

```bash
./simple_text_benchmark.sh                 # localhost:8080
./simple_text_benchmark.sh notebook        # notebook:8080
./simple_text_benchmark.sh notebook:8081   # notebook:8081
```

It simulates **20 messages: 10 user prompts and 10 assistant answers**, retaining
all previous user prompts and final answers in each request. The conversation
develops a community library plan. It uses `/v1/chat/completions` with model
`bonsai2-27b`, temperature zero, **thinking enabled**, explicit **`medium`**
reasoning, prompt caching, and up to **4,096 output tokens per answer**, including
reasoning. It verifies nonempty `reasoning_content`, a final answer, and normal
completion for every exchange. Python 3 is the only client dependency.

The target is approximately **16,000 cumulative input + output tokens**, measured
from the API's `usage` fields across the ten requests. Repeated history counts
again on every request. This is not 16k distinct conversation tokens or a test
that fills the entire context window. The script applies the server's chat
template and tokenizer to budget neutral planning notes, adjusts after each
response, and checks that the prompt plus completion allowance fits the
advertised context. Full reasoning and retained history can exceed the target;
a total outside ±5% prints a warning and sets `within_5_percent=false`. Actual
usage is preserved. Failed inference, missing reasoning, empty answers, or
truncation still fail the benchmark and preserve partial evidence.

The standard is exactly **32,000 context tokens** in the image, `run.sh`,
and backend benchmarks. Increase it only when the individual
request needs more room, and check VRAM capacity first. A cumulative total above
16k across ten requests does not itself require a 32k context.

The terminal shows every answer and each request's usage, followed by an
indented summary. `decode_tokens_per_second` uses the server's generation
timings, when available, including reasoning and final-answer tokens;
`output_tokens_per_wall_second` includes HTTP,
template/tokenizer requests, and prompt processing. Missing decode timings
produce `null`, rather than an estimated generation speed.

Thinking-token counts are reported per exchange and in the JSON summary as
`reasoning_tokens`. The script prefers the API's
`usage.completion_tokens_details.reasoning_tokens`. If absent, it uses the
server tokenizer on returned `reasoning_content` without special tokens.
This fallback is marked `reasoning_tokens_are_estimated=true` because decoded
text boundaries may differ from the original generation. Each exchange records
`reasoning_tokens_source`; missing counts remain `null`, including the aggregate
if any exchange lacks a count. Completion-token usage already includes thinking;
do not add `reasoning_tokens` to the usage total again.

Prompt-cache results are printed per exchange and in the JSON summary.
Each exchange prints one compact statistics line, highlighted in bold cyan on
terminals (unless `NO_COLOR` is set); redirected output contains no ANSI escapes.
Message labels use bold yellow for the user and bold green for the assistant;
message text retains the normal terminal color.
For example: `Tokens: 37 in | 85 out (+1483 (est.) reasoning) | Cache: 33 cached + 4 processed; hit rate 89.19% | 12.16s`.
The displayed `out` count excludes reasoning: API completion tokens minus reasoning
tokens. `(est.)` marks retokenized reasoning, so the answer-token difference is
also estimated. If reasoning is unavailable or exceeds completion usage, `out`
is `unknown`. JSON completion usage retains the original API count, including reasoning.
`cached_prompt_tokens` counts reused input tokens, `processed_prompt_tokens`
counts input tokens that required processing, and `cache_hit_rate_percent`
expresses the reused fraction. The total rate is token-weighted:
`100 × sum(cached_prompt_tokens) / sum(prompt_tokens)`, including the first
request. Output tokens are excluded; this is not the percentage of requests
with a cache hit. The server's `timings.cache_n` supplies the counter, with
`usage.prompt_tokens_details.cached_tokens` as a fallback. Each exchange records
`cache_metrics_source`. Missing or invalid counters produce `null`; an
incomplete set of counters also produces a `null` aggregate rather than a
misleading partial rate. `cache_metrics_exchanges` shows how many completed
requests provided valid counters.

`BONSAI_BASE_URL` can select the endpoint (with or without `/v1`); an explicit
hostname argument overrides it. The full transcript, per-request timing and
usage, and summary are saved to a unique JSON file under
`results/text-benchmark/`. Set `BONSAI_BENCHMARK_RESULT=/path/report.json` to
choose the output file. Full API responses, including reasoning, are saved
beside that file under `<report-name>/responses/`, with actual chat requests
under `<report-name>/requests/`. The Python implementation is in
`tests/text_benchmark.py`; the public command stays unchanged. Existing report
paths are rejected rather than overwritten. Reports include a schema version
and `completed`, `failed`, `cancelled`, or `timed-out` status. Failed inference saves the completed exchanges as a
partial report. Start the server separately and wait for `/health` to return
HTTP 200 before benchmarking.

`longcontext.msg` contains exactly 30,000 tokens according to the tested
backend's `/tokenize` endpoint (`add_special=false`, `parse_special=false`),
not 30,000 characters. It is 135,577 characters; the medium-thinking chat
template produces 30,009 API prompt tokens. Each fresh measurement container
verified both counts before inference.

On this WSL2 RTX 5070 Ti Laptop host, three fresh-container runs using image
1.5.0 processed the full prompt in 55.21 ± 0.89 seconds with backend defaults
(batch 2048, microbatch 512). Three further runs adding
`./run.sh --batch-size 4096 --ubatch-size 2048` took 58.85 ± 1.53 seconds
(sample SD): 6.60% longer mean prompt-processing time in this test.
Sampled global VRAM peaks rose from 10,715 to 11,333 MiB (+618 MiB).
All runs retained 32,000 context, MTP=2, medium thinking, a 4096-token completion
cap, CPU BF16 vision and `GGML_CUDA_BATCH_INVARIANT=1`; each had zero cached
input tokens. Only 1,991 context tokens remained for completion, but all six
answers stopped normally without truncation or context overflow.

Times are server prompt-processing timings, excluding answer generation.
See the [corrected measurement record](data/research/longcontext-30k-tokens-20261003.json).
Local raw requests, responses, tokenizer outputs, container identities,
checksums, server logs, the frozen benchmark driver, and concurrent GPU samples
are under `results/longcontext-30k-tokens-20261003T170547Z/`.
GPU sampling targeted 200 ms plus query overhead and includes other host GPU
memory; short peaks may be missed. Baseline runs preceded candidate runs,
so this is a scoped single-prompt comparison, not a general performance claim.
The [earlier 30,000-character measurement](data/research/longcontext-batch-20261003.json)
is retained as historical evidence; its prompt snapshot is in the earlier
raw-results directory, rather than the current `longcontext.msg`.

## Performance and validation

**Current policy:** MTP=2 on every supported architecture; performance
benchmarks enable thinking at `medium` with exactly 32,000 context tokens.
The reason for this choice and older Ada/Blackwell/DFlash comparisons are in
[historical performance](docs/history/performance-20261002.md).

### Fresh cleanup acceptance — October 2, 2026

Three baseline and three candidate runs alternated on the RTX 5070 Ti Laptop
GPU (12 GB, WSL2). Each used a fresh container, MTP=2, medium reasoning, q8_0
main/draft caches, Flash Attention, and CPU BF16 vision. Values after ± are
sample standard deviations across three runs, not confidence intervals.

| Metric | Baseline | Refactored candidate |
| --- | ---: | ---: |
| Decode tokens/s, mean ± SD | 61.91 ± 0.57 | **61.73 ± 0.61** |
| Conversation seconds, mean ± SD | 233.718 ± 1.807 | 234.864 ± 2.782 |
| Mean total GPU memory across runs | 9,547.61 MiB | 9,554.26 MiB |
| Highest observed GPU memory | 9,562 MiB | **9,583 MiB (9.36 GiB)** |
| Thinking tokens per conversation | 12,800 estimated | 12,800 estimated |
| Token-weighted prompt-cache hits | 80.45% | 80.45% |
| Independent quality probes | 27/27 passed | 27/27 passed |

The observed decode difference is **−0.30%**; the highest memory peak increased
by **21 MiB**, below the plan's practical review triggers. All six runs sent
identical chat payloads and produced identical visible conversations. Each
used 6,600 input + 13,752 output = 20,352 cumulative API tokens, so the approximate
16k usage target was exceeded explicitly. Thinking is included in completion
usage and was counted through the server tokenizer as an estimate.

Memory includes the desktop and other processes and is sampled once per
second. Initial GPU activity was 1–4%, with temperatures of 63–71°C; thermal
state was not strictly fixed. This conversation does not fill the 32k window.
The candidate includes initial health/props requests in its client wall interval;
the baseline starts that interval after them. Decode rates use server timings.
Fresh functional QA passed all **18 checks**, including CPU vision, a 15,009-token
prompt and **23 executed coding assertions**. Corrected parent-stop cleanup and
an additional complete conversation passed. The clean image also passed actual
default 32000/medium/MTP=2 API and unicorn-vision checks, with runtime content
matching the measured candidate.

These are three observations on one host, not a throughput guarantee or a
full-window capacity test. Cleanup acceptance uses locally built images;
registry publication and anonymous-pull validation remain separate release checks. See the
[identified cleanup measurement](data/research/repository-optimization-20261002/acceptance.json).

To reproduce independent cold-cache runs of an existing local image:

```bash
BONSAI_MODEL_DIR="$HOME/bonsai-models" \
  ./tests/benchmark-backends.sh native localhost/bonsai2-27b:latest 3
```

The helper owns its containers on localhost port 18084 (`BONSAI_PORT` overrides
it), uses a 32,000-token window and explicitly enabled medium reasoning. It saves image
identity, executable, API timing/cache counters, timestamped GPU telemetry,
`run-<n>/gpu-memory.json` with mean/peak total VRAM during the measured interval,
logs, and nine quality probes under `results/`. Unknown memory counters remain
`null`; one-second sampling can miss transient peaks.
Each repetition has a unique container and `run-<n>/` directory. Its
`benchmark-index.json` binds identity, actual argv and /props, model hashes,
requests/responses, UTC-bound telemetry, server log, and separate quality probes.
Audit a completed run with:

```bash
python3 -B tests/benchmark_evidence.py audit results/backend-benchmarks/SUITE/run-1
```

API-only runs do not prove local image identity. Failed or cancelled runs keep
partial indexes and cannot pass acceptance. Legacy GPU CSVs require an explicit
timezone when using `tests/summarize-gpu-memory.py`; unknown VRAM remains null.
`BONSAI_TEST_RUN_DIR` selects the evidence directory. Set
`BONSAI_EXPERIMENT_CODING=1` to add the restricted coding tests after each
run. Optional server arguments follow the repetition count.

For experimental DFlash, set `BONSAI_EXPERIMENT_DRAFT_MODEL` to an existing
compatible GGUF and `BONSAI_EXPERIMENT_DRAFT_N_MAX` to 1–15 (default 3).
The helper replaces MTP rather than combining strategies and pins the draft to
CUDA0; it does not download draft models or permit CPU fallback. Draft trials use
`GGML_CUDA_PDL=1`; `BONSAI_EXPERIMENT_PDL` accepts `0` (disabled) or `1`
(enabled, default) for controlled comparisons. Successful startup does not establish draft
stability or sufficient memory for every prompt. Benchmark requests have a
600-second overall deadline per conversation; failed runs preserve partial evidence.

| Platform | Runtime evidence |
| --- | --- |
| Direct Podman / WSL2 / RTX 5070 Ti Laptop, 12.0 | Identified 16k/8k API, vision, coding, GPU placement, and offline startup checks |
| Rootless Podman / Linux Mint KVM guest / NVIDIA CDI / RTX 4070 Ti SUPER, 8.9 | Actual inference, MTP/DFlash comparisons, paired quality probes, repeated text benchmarks |
| Ampere 8.6 | Backend packaged and detection/dependency checks; no actual GPU inference test here |
| Docker/Podman Desktop applications | Setup documented; application GPU route not runtime-tested here |
| Independently GPU-provisioned Hyper-V Linux guest | Conditional; untested |

A 128k startup/allocation check passed on Ada with GPU-only LLM state. It did
not fill that window or validate 128k recall, latency, or DFlash memory headroom.
The shared Windows model-filesystem scenario still needs host-specific live
validation. Historical notebook measurements and exact saved run identities
remain in [validation details](docs/validation.md).

Run a fresh identified API/vision/coding suite or offline regression fixtures:

```bash
BONSAI_MODEL_DIR="$HOME/bonsai-models" ./tests/run-qa.sh
./tests/run-regressions.sh
```

The live suite owns its 16k/8k containers and saves checksum-bound evidence under
`results/runs/<suite-id>/`. Coding runs only in restricted containers. Auditing
saved evidence with `python3 -B tests/qa.py results/runs/<suite-id>` does not prove
a fresh live test passed. See [validation details](docs/validation.md) for
individual test settings and runtime/failure-path checks.

## Troubleshooting

Watch `podman logs -f bonsai2-27b`. Timestamped startup stages are configuration,
model-cache, gpu-access, runtime-dependencies, models, and server. The API is
ready only when `/health` returns HTTP 200.

| Symptom | Check |
| --- | --- |
| `libcuda.so.1` missing or CUDA query fails | Host driver and engine GPU injection; backend overrides cannot expose a GPU. CUDA checks run before downloads |
| `unresolvable CDI devices` | Toolkit/CDI configuration in the selected engine; use the native Linux helper or [Desktop guide](docs/desktop.md) |
| Podman 4 rejects `additionalGids` | `./install_nvidia.sh --repair-cdi`; see the compatibility note above |
| Cache lock wait or interrupted download | Shared-cache users, timeout settings, and stale-lock procedure in [Model cache](#model-cache) |
| Port/name already used | Stop/remove the old container or choose another port/name; recreating is required to change settings |
| GHCR authentication fails | For a private package, `podman login ghcr.io --username YOUR_GITHUB_USERNAME` with authorized `read:packages` credentials |

Successful downloads or `nvidia-smi` alone do not prove container CUDA access.
The image includes CUDA runtime libraries; actual NVIDIA driver libraries come
from the host. Keep `NVIDIA_DRIVER_CAPABILITIES=compute,utility`, and do not add a
CUDA stub to bypass driver errors. Detailed engine diagnostics are in the
[Desktop guide](docs/desktop.md).

## Moving to another computer

Transfer the image and both GGUF files for offline startup, or pull/build and
allow pinned downloads on the target:

```bash
podman save -o bonsai2-27b.tar localhost/bonsai2-27b:latest
# On the target system:
podman load -i bonsai2-27b.tar
BONSAI_MODEL_DIR=/path/to/models ./run.sh
```

The target needs a supported GPU and working NVIDIA access. Host driver setup
is separate from the image. For direct-engine volumes and remote engines, see
[Desktop and direct-engine setup](docs/desktop.md).

## Maintenance and repository conventions

The Ubuntu base digest, model revisions, backend archives, and source/compiler
inputs are pinned. Apt package versions are recorded at build time; builds are
auditable but not promised to be bit-for-bit reproducible. Refresh pins
intentionally, retain licenses, rebuild, inspect the inventory, and rerun live
checks. Never alter verified upstream bundles to make a check pass. Driver
compatibility notes and upstream references are in [RECHERCHE.md](RECHERCHE.md).

See [AGENTS.md](AGENTS.md) for project rules and [TODO_PLAN.md](TODO_PLAN.md) for
the detailed optimization plan and acceptance checklist. The original
[September 30 audit](docs/history/repository-audit-20260930.md) is archived.
Documentation and script messages are English;
project configuration uses `BONSAI_`. Keep local test evidence in `results/`,
temporary work in `/tmp/bonsai27/`, and downloaded models/binaries out of Git.
Run Python with `python3 -B`; do not create bytecode caches. Completed changes
use English Conventional Commits ending with `(by Codex)`.

Local PTQ1 optimization experiments are archived under `experimental/`. This
ignored directory is excluded from Git and regular image builds.

## Ternary image generation through REST and MCP

The container also includes a separate CUDA runtime for **Ternary Bonsai Image
4B**, using the pinned GemLite INT2 pack, HQQ text encoder and BF16 VAE.
`llama-server` serves the language model. With image generation enabled, a
small gateway serves the common OpenAI-compatible API on port 8080 and forwards
LLM requests to a loopback-only llama-server on port 8082. The Streamable HTTP
MCP adapter offers `image_status` and `generate_image` by calling the same REST
image service; it never loads another model or CUDA context. Image weights
are downloaded only when enabled, after actual CUDA initialization, and verified
against pinned revisions and SHA256 checksums. The default remains LLM-only.

The [image generation guide](docs/image-generation.md) covers startup modes,
REST/MCP clients, output storage and both example scripts.

Current image-only REST measurements on the RTX 5070 Ti Laptop GPU, using the
selected native encoder and four steps:

| Resolution | Warm median | Warm reserved VRAM peak | Quality |
| --- | ---: | ---: | --- |
| 512 × 512 | 3.65 s | 3.01 GB | 33/40; unchanged comparison images |
| 1024 × 1024 | 8.39 s | 3.01 GB | Byte-identical timing images |

Each shape used two excluded warmups and three timed requests. Quality was
reviewed on four complex 512-square prompts. Cold preparation/warmups reached
3.43 GB reserved CUDA memory; image-process RAM was approximately 7.25 GB RSS.
CUDA allocator counters exclude some driver/context allocations; these are not
whole-device or combined LLM/image memory figures. GB means decimal GB.

The [resolution/aspect-ratio screen](RECHERCHE_IMAGE_FORMATS.md) additionally
completed 225/225 images across 22 new presets and three controls, with all
100 complex quality images inspected. Its per-shape reserved CUDA peaks stayed
within 3.035 GB on the already prepared image-only service. Useful candidates
were 384 square for small previews, 768 square for detail/time, 384×512 for
compact portraits, and 1024×512 for wide scenes. These fixed-seed checklist
results are not a general quality ranking; larger sizes did not consistently
follow prompts better. The existing service default is unchanged.

A [separate small-format follow-up](RECHERCHE_IMAGE_FORMATS.md#supplement-320x480-and-480x320)
passed 18/18 generations at 320×480 and 480×320. Both measured 3.12 s warmed,
3.007 GB reserved CUDA peak and approximately 7.307 GB process RSS; the four
complex motifs scored 33/40 and 34/40 respectively. These are useful small
previews, with no demonstrated VRAM reduction or reliable semantic superiority.

A [matched-seed follow-up](RECHERCHE_IMAGE_FORMATS.md#follow-up-seed-sensitivity-at-512x1024)
found no persistent 512×1024-specific disadvantage: five new seed sets averaged
31.8/40 there, versus 29.0 at 448×896 and 31.6 at 576×1024. The earlier 30/40
was a weaker selected set; 87/87 generations passed and the old images replayed
exactly. All new images were reviewed with resolution labels hidden. These
four-motif results do not establish universal quality or a formal outlier.

Historical warmed comparisons on the RTX 5070 Ti Laptop GPU (three timed
requests per resolution after two excluded warmups; request-time medians):

| Variant | 512 time s | 512 allocated GB | 1024 time s | 1024 allocated GB | Complex 512 quality |
| --- | ---: | ---: | ---: | ---: | --- |
| Baseline / native / all resident | 2.07 | 5.25 | 6.69 | 7.16 | 33/40; reference, count/text/pet errors |
| Staged native / full VAE | 8.26 | 3.12 | 12.94 | 3.12 | 33/40; byte-identical to reference |
| Staged native / tiled VAE | 8.17 | 3.12 | 13.31 | 3.12 | 33/40; same content, colour/contrast shift |
| Staged small CPU encoder / full VAE | 3.48 | 1.76 | 8.13 | 2.74 | 27/40; more shape/count/placement errors |

Quality uses four separate, complex 512-square prompts with ten visible
criteria each; this is prompt compliance, not an aesthetic or statistical
ranking. An unclear small-encoder lettering check counts as unconfirmed.
The native full-VAE outputs match all ten baseline timing/quality PNGs exactly.
The 3.12 GB native allocated peaks are the same at both warmed resolutions;
its warmed reserved peak is about 3.17 GB. Startup/warmup peaks are separate.
See [the full protocol, ranges and visual observations](RECHERCHE_IMAGE.md).

The selected default is now `host-cache-hidden`: native encoder, prepared
weights retained in system RAM, hidden-state-only encoding and full VAE decode.
Paired warmed medians are **3.69 s / 512 square** and **8.60 s / 1024 square**,
with 2.984 GB allocated / 3.007 GB reserved GPU peak at both resolutions.
The maximum reserved peak including cold preparation/warmups was 3.431 GB;
process RAM reached 7.25 GB, including 4.53 GB of cached weights. All ten
comparison PNGs were byte-identical to the selected reference (33/40 checks).
See [performance evidence and limitations](RECHERCHE_IMAGE_PERFORMANCE.md).
`BONSAI_IMAGE_ENGINE=reference-v1` retains the frozen staged reference.

Build through `./image_build.sh`. For isolated image generation:

```bash
BONSAI_MODEL_DIR="$PWD/models" \
BONSAI_IMAGE_ENABLED=1 BONSAI_IMAGE_LLM_ENABLED=0 \
BONSAI_IMAGE_PROFILE=staged \
BONSAI_CONTAINER_NAME=bonsai-image \
BONSAI_BIND_ADDRESS=127.0.0.1 ./run.sh
```

Staged execution is the image-service default. Keep the native encoder,
or choose the experimental smaller encoder with its trained FP32 adapter:

```bash
BONSAI_MODEL_DIR="$PWD/models" \
BONSAI_IMAGE_ENABLED=1 BONSAI_IMAGE_LLM_ENABLED=0 \
BONSAI_IMAGE_PROFILE=staged BONSAI_IMAGE_ENCODER=small-cpu \
BONSAI_CONTAINER_NAME=bonsai-image-small \
BONSAI_BIND_ADDRESS=127.0.0.1 ./run.sh
```

`small-cpu` runs Qwen3-0.6B and its 220M adapter in system RAM. The ternary
image transformer still runs on CUDA0. This encoder is experimental and can
change fine details or style. Use `native` for the original conditioning.
Staged execution moves image components off CUDA between encoding, denoising
and decode; the optimized native engine reuses their prepared CPU weights.
Full VAE decode is the default and preserves the baseline image bytes; it does
not offload or change any language-model tensors.
The default 3500 MB CUDA allocator cap leaves nominal headroom for driver/context
memory within the 4 GB target; it is not a hardware partition or proof on a
physical 4 GB GPU. The original encoder already meets the measured allocator
target, so the smaller encoder is optional.
For combined operation set `BONSAI_IMAGE_LLM_ENABLED=1`; both services then share
CUDA0 and require enough VRAM for their combined working sets.

| Variable | Default | Meaning |
| --- | --- | --- |
| `BONSAI_IMAGE_ENABLED` | `0` | Load/serve the image service when `1` |
| `BONSAI_IMAGE_LLM_ENABLED` | `1` | Run the existing LLM when `1`; `0` enables image-only development |
| `BONSAI_IMAGE_ENGINE` | `host-cache-hidden` for staged/native; otherwise `reference-v1` | Selected optimization; `host-cache` retains unused encoder logits for comparison |
| `BONSAI_IMAGE_PROFILE` | `staged` | `baseline`: all resident, full decode; `staged`: separated residency |
| `BONSAI_IMAGE_ENCODER` | `native` | Native HQQ Qwen3-4B, or `small-cpu` with Qwen3-0.6B + adapter |
| `BONSAI_IMAGE_WIDTH`, `BONSAI_IMAGE_HEIGHT` | `512` | Output dimensions, multiples of 32 in 256–2048 |
| `BONSAI_IMAGE_STEPS` | `4` | Diffusion steps, 1–8; four is the model's trained default |
| `BONSAI_IMAGE_GUIDANCE` | `1.0` | Distilled single-pass guidance; only 1.0 is supported |
| `BONSAI_IMAGE_SEED` | `42` | Reproducible seed, 0–4294967295 |
| `BONSAI_IMAGE_MAX_SEQUENCE_LENGTH` | `512` native / `256` small | Conditioning token cap; smaller encoder cannot exceed 256 |
| `BONSAI_IMAGE_VAE_TILING` | `0` | Real VAE tiling with overlapping 256-pixel tiles |
| `BONSAI_IMAGE_VAE_TILE_SIZE` | `256` | Tile edge in pixels, multiples of 32 in 128–512 |
| `BONSAI_IMAGE_CPU_THREADS` | `4` | PyTorch CPU threads, 1–128 |
| `BONSAI_IMAGE_CUDA_BUDGET_MB` | `3500` staged / `0` baseline | CUDA allocator cap in decimal MB; 0 disables the cap |
| `BONSAI_IMAGE_MCP_PORT` | `8081` | MCP host/container port; must differ from public API and internal LLM ports |
| `BONSAI_IMAGE_LLM_PORT` | `8082` | Internal loopback llama-server port when the gateway is enabled; not published |
| `BONSAI_IMAGE_REQUEST_TIMEOUT` | `600` | MCP/LLM upstream HTTP timeout in seconds, 1–86400 |
| `BONSAI_IMAGE_DOWNLOAD_WAIT_SECONDS` | `600` | Owned directory-lock wait limit, 1–86400 seconds |
| `BONSAI_IMAGE_DOWNLOAD_TIMEOUT` | `3600` | Per-artifact transfer deadline, 1–86400 seconds |
| `BONSAI_IMAGE_MODEL_DIR` | `/models` | Flat persistent cache for pinned image model artifacts |
| `BONSAI_IMAGE_OUTPUT_DIR` | `/outputs` | Container directory for explicitly saved images/metadata; must be outside the model cache |
| `BONSAI_IMAGE_HOST_OUTPUT_DIR` | `./outputs` in the caller directory | Host output directory mounted by run.sh; also used by the two example scripts |
| `BONSAI_IMAGE_SAVE_OUTPUTS` | `0` | Save generated images and metadata when 1; URL responses always save their files |

Boolean values are `0` or `1`. Disabling both services is rejected.
Model/output paths are container paths; `BONSAI_IMAGE_HOST_OUTPUT_DIR` is a host
path. `/models` contains model artifacts only; `/outputs` contains saved images
and generation metadata. Image-only mode publishes REST and MCP but does not
prepare LLM weights. By default base64 responses and MCP calls leave no output
files in the service. The example scripts explicitly save received images.
Stop the container with `podman stop bonsai-image`; the supervisor forwards stop
signals to its own processes and shuts down the sibling if either service fails.

Image weights, tokenizer files, configurations and licenses use unique
`Bonsai-Image-4B-…` filenames directly in `/models`. The downloader checks actual
CUDA access first, reuses verified files, resumes missing downloads and checks
pinned SHA256 values under owned directory locks. Existing verified nested
`/models/image/native/…` files are reused through hard links without another
weight download. A temporary symlink view supplies upstream's directory layout.
Image models are included as a runtime capability, not baked as weight blobs
into the published image. Build and publication use the regular `image_build.sh`
and `image_push.sh` workflows; a build never pushes to the registry.

### OpenAI-compatible image REST API

```bash
curl --fail http://127.0.0.1:8080/v1/images/generations \
  -H 'Content-Type: application/json' \
  -d '{"model":"bonsai-image-4b","prompt":"A red fox in a snowy forest","size":"1024x1024","n":1}'
```

The response contains `created` and `data[].b64_json` (PNG by default), plus a `bonsai`
metadata extension with actual per-image memory/timing counters. `model` aliases
such as `gpt-image-1` are accepted but always select the pinned Bonsai model.
Supported controls: `output_format` (`png`, `jpeg`, `webp`), `prompt`, `size` (`auto` or 256–2048 in multiples of 32),
`n` (1–10, generated sequentially), `response_format` (`b64_json` or `url`), and
local extensions `steps` (1–8) and `seed` (uint32). Batch seeds increment with
uint32 wraparound. Guidance 1.0 and the configured encoder are fixed;
unsupported fields such as `quality`, `style`, `background`,
`output_compression`, `moderation`, `user` and `stream` are ignored. This endpoint
returns final JSON, without image editing, partial-image streaming or a Responses
API image-generation tool. LLM Responses requests are forwarded unchanged.
No fictitious token usage is added. Errors use an OpenAI-style `error` object.
`/v1/models` lists the image model alongside the LLM when enabled.

For URL responses, retrieve `/v1/images/<id>.<output_format>` on the same public API origin.
Files remain until the user removes them; no expiration is claimed. The internal
LLM port is bound to loopback and is never published. LLM JSON, SSE, errors,
headers and compressed bytes pass through the proxy without response buffering.

```bash
./simple_image_request.sh --prompt 'A red fox in a snowy forest' --size 1024x1024
./simple_image_benchmark.sh
BONSAI_BASE_URL=http://127.0.0.1:18080/v1 ./simple_image_request.sh --n 2
```

Both scripts accept `--base-url`, `--output-dir` and `--output-format png|jpeg|webp`, save received images and raw
requests/responses under `./outputs`, and leave `/models` untouched. The benchmark
uses two excluded warmups at each shape, three measured requests per shape and
four complex 512-square quality prompts. It writes measured time ranges, medians,
VRAM/RAM counters and output hashes to `results/` (override through `--result` or
`BONSAI_IMAGE_BENCHMARK_RESULT`). Quality renders require manual inspection;
the script does not invent a quality score. `--help` lists options. These are
API-only measurements; identified container evidence uses
`tests/benchmark-image.py` and `tests/audit-image.py`.

Configure an MCP client with Streamable HTTP URL `http://127.0.0.1:8081/mcp`.
For a direct tool call:

```bash
curl --fail http://127.0.0.1:8081/mcp \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"generate_image","arguments":{"prompt":"A red fox in a snowy forest","width":512,"height":512,"seed":42}}}'
```

The response includes MCP image content in the requested format and JSON metadata with generation
time, actual CUDA allocated/reserved peak bytes, process RAM and an output checksum. Requests
serialize to avoid concurrent image workloads multiplying memory demand. Tool
parameters can override width, height, steps and seed for each request.

For a warmed series of three measured images per resolution and four complex
512-square quality cases (two excluded warmups are always run per resolution):

```bash
python3 -B tests/benchmark-image.py http://127.0.0.1:8081/mcp \
  bonsai-image outputs/image-experiment
```

The destination must be new. Reports retain raw MCP requests/responses, images,
container/image identity, runtime sources, package versions, checksums and
sampled whole-device NVIDIA telemetry. Startup and the four warmup requests
are retained separately and excluded from the measured timing/VRAM summary.
Reported request times stop before local evidence-file writes. See [image research and measurements](RECHERCHE_IMAGE.md)
for the unoptimized baseline, optimization results, quality limitations and the
strict distinction between allocated memory, reserved memory and whole-GPU use.

Run all four variants in isolated, fresh image-only containers with:

```bash
BONSAI_MODEL_DIR="$PWD/models" \
BONSAI_IMAGE_BENCHMARK_DIR="$PWD/outputs/image-profile-comparison" \
bash tests/run-image-benchmarks.sh
```

The shared quality prompts test spatial/count relations, attribute binding,
exact lettering and scoped food counts. Both real tokenizers verified their
134–151-token lengths including the chat template; none is truncated by the
small encoder. Visual reviews use forty predeclared criteria, with ambiguous
features counted as unconfirmed, and retain per-image observations.

Audit warmed evidence with
`python3 -B tests/audit-image.py --require-warm outputs/image-experiment`.
After a bound visual review, add `--require-quality` to require it as well.
This checks recorded identities and raw image responses; it does not run fresh
inference or certify semantic quality. The selected native engine passed
combined LLM/image tests at 512 LLM context tokens and batch/ubatch 64, including
a simultaneous LLM reply during 1024-square generation. Proxy QA separately
passed at 16k/8k contexts. LLM-only startup retained 32,000 tokens and medium
reasoning. Combined image generation at 32k was not validated on this host;
the normal LLM default is unchanged. See [validation details](docs/validation.md).

## Recommended output resolutions

These presets are recommended for REST (`size`) and MCP (`width`, `height`).
The same dimensions apply to PNG, JPEG and WebP. Quality still depends on the
prompt and seed; the measured comparisons remain in [the format study](RECHERCHE_IMAGE_FORMATS.md).

| Shape | Recommended sizes (width × height) |
| --- | --- |
| Square | 384 × 384, 512 × 512, 768 × 768, 1024 × 1024 |
| Small portrait / landscape | 384 × 512, 512 × 384 |
| Medium portrait / landscape | 512 × 768, 768 × 512 |
| Tall / wide | 512 × 1024, 1024 × 512 |
| Photo portrait / landscape | 640 × 960, 960 × 640 |
| 9:16 / 16:9 | 576 × 1024, 1024 × 576 |
| Large portrait / landscape | 768 × 1024, 1024 × 768 |

### Output encoding

Set `output_format` to `png` (default), `jpeg`, or `webp` in REST or MCP.
The REST service converts the model's original PNG on CPU. PNG bytes remain
unchanged. WebP is lossless and preserves existing alpha, including partial
transparency. JPEG uses quality 95 with no chroma subsampling and composites
transparent pixels over white. This does not add transparency to opaque model
outputs. `output_compression` is currently ignored; these encoding settings are fixed.

Base64 responses contain bytes in the requested format. URL responses and
explicitly saved outputs use `.png`, `.jpeg`, or `.webp` with the corresponding
MIME type. Files belong in `outputs`, never `models`. Metadata `sha256` identifies
the returned bytes; `source_png_sha256` identifies the original model PNG and
`conversion_seconds` reports CPU encoding time separately from model timing.
MCP returns the matching image MIME type and delegates all conversion to REST.

```json
{"prompt":"A red fox in a snowy forest","size":"768x1024","output_format":"webp"}
```

The field names follow the [official OpenAI image output format documentation](https://developers.openai.com/api/docs/guides/image-generation#output-format).

REST clients can discover the supported image formats, all 16 recommended sizes,
encoding settings and ignored fields under `capabilities` in
`GET /v1/images/status`. MCP `image_status` returns the same information, and
`tools/list` advertises the output format enum. See the
[REST/MCP contract and response example](docs/image-generation.md#rest-capability-discovery-and-mcp-schema).

Reference conditioning was tested separately from the text-to-image baseline: 65 successful calls, 1–4 references, three difficulty levels and three measured seeds after two warmups per configuration. One reference worked reliably in easy/medium scenes; multiple distinct objects repeatedly lost markings or merged. An experimental preprocessing mismatch was fixed and verified bit-exact against Diffusers, without resolving those quality failures. See [reference capabilities and measured results](docs/image-references.md). REST and MCP now accept up to two references through the shared REST editing endpoint; see the policy and usage below.

### Reference-image policy

The product limit is **at most two reference images**, even though the underlying
Klein architecture can condition on four. Three/four-reference research runs are
historical experiments, not supported product configurations.

**Reference-image prompts must describe the desired result in very detailed
terms to obtain a good result.** Explicitly identify image 1/image 2 and each
image's role, the objects, colors and markings to retain, their placement and
relationship, and the shared scene, camera perspective and lighting. Detailed
prompts improve the chance of a good result; they do not guarantee identity
preservation or prevent objects from blending.

REST and MCP **accept one or two reference images** with the default
`host-cache-hidden` engine (also supported by `host-cache`). The frozen
`reference-v1` engine keeps its original text-only behavior. Status reports
`capabilities.reference_images.supported`, `max_images: 2` and prompt guidance.

Use `POST /v1/images/edits` with either:

- `multipart/form-data`: upload one `image` file or repeated `image[]` files,
  plus `prompt` and optional `size`, `output_format`, `n`, `steps`, `seed` and
  `response_format` fields.
- `application/json`: provide `images: [{"image_url": "data:image/png;base64,..."}]`
  with one or two entries and the same generation controls.

PNG, JPEG and WebP inputs are accepted, up to 10 MiB per image and 30 MiB per
request. Each input must have edges >=16 and at most 16,777,216 pixels. REST
applies EXIF orientation, composites transparency on white, and resizes inputs
within 512×512 with dimensions divisible by 16. Source order defines image 1
and image 2. Decoded references stay in request memory. Multipart uploads may
use temporary parser files, cleaned up after parsing; no reference files are
retained under models or outputs. Remote URLs, File API IDs and masks are
unsupported and rejected.

MCP `generate_image(reference_images=[...])` accepts one or two base64 image
data URLs and sends them to REST `/v1/images/edits`. Omit the list or pass an
empty list for text-to-image. More than two references are rejected before
CUDA inference. Editing and text-to-image share one serialized runtime and
the same PNG/JPEG/WebP output conversion, base64/URL responses and output policy.
`/v1/images/generations` remains text-only; use `/edits` for reference inputs.

Example (OpenAI-compatible multipart shape):

```bash
curl http://localhost:8080/v1/images/edits \
  -F 'model=bonsai-image-4b' \
  -F 'image[]=@reference-1.png' \
  -F 'image[]=@reference-2.png' \
  -F 'prompt=Place the robot from image 1 on the left and the teapot from image 2 on the right, separated on one wooden table. Preserve the robot blue eyes and cyan chest star exclusively on the robot, and the gold crescent exclusively on the turquoise teapot. Use one camera perspective, one continuous lake background and consistent sunset lighting.' \
  -F 'size=512x512' -F 'output_format=png'
```

The transport follows the [OpenAI image-edit API](https://developers.openai.com/api/reference/resources/images/methods/edit),
with the documented Bonsai limits and unsupported controls above. Quality
remains limited for multiple distinct identities; detailed prompts do not
eliminate feature transfer or blending.
