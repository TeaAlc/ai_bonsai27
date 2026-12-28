![Unicorns in a fairyland landscape](assets/fairyland-unicorns-1080p.png)

# Bonsai 2.5 27B and Neutrino-2 on Podman

The container provides local NVIDIA GPU inference with:

- **Text chat and reasoning:** Bonsai 2.5 27B or Neutrino-2 through an OpenAI-compatible API,
  including streamed responses.
- **Image understanding:** send images to the LLM through the same chat API.
- **Image generation (enabled by default):** Ternary Bonsai Image 4B through an
  OpenAI-compatible image REST API and MCP, with PNG/JPEG/WebP output and up to
  two reference images.

Bonsai 2.5 27B and the image generation service start by default. Select one
LLM per container, and enable image generation independently. [Build this
checkout](docs/building.md) or use a prebuilt image that packages its runtimes
and download pins.
If the default `/tmp/bonsai27` has too little space, `image_build.sh` uses
`results/build-tmp` in the checkout. Set `TMPDIR` to choose another location.

- [Requirements and NVIDIA setup](#requirements-and-nvidia-setup)
- [Quick start with run.sh](#quick-start-with-runsh)
- [Select Neutrino-2](#select-neutrino-2)
- [Files downloaded per model](#files-downloaded-per-model)
- [Select the services](#select-the-services)
- [Important startup variables](#important-startup-variables)
- [Test the running container](#test-the-running-container)
- [Stop, restart or change settings](#stop-restart-or-change-settings)
- [Troubleshooting](#troubleshooting)
- [Further documentation](#further-documentation)

## Requirements and NVIDIA setup

Use x86-64 Linux or WSL2, Bash and rootless Podman. Request/test scripts need
Python 3.11 or newer; also have Git, curl, tar and sha256sum available.
Supported NVIDIA compute capabilities are **8.6, 8.9 and 12.0**. Actual container
CUDA access is checked before model downloads.

If needed, clone the repository to obtain the startup, driver and test scripts:

```bash
git clone https://github.com/TeaAlc/ai_bonsai27.git
cd ai_bonsai27
```

- **Native Linux (Mint, Ubuntu or Debian):** use the included driver/setup script
  as your normal user. It diagnoses NVIDIA drivers, Podman and Toolkit/CDI:

  ```bash
  ./install_nvidia.sh --check
  ./install_nvidia.sh
  ```

  Setup keeps working drivers and Podman; required host changes prompt through
  sudo/APT. If driver installation requests a reboot (exit status 3), reboot,
  complete Secure Boot/MOK enrollment if requested, then rerun. After pulling
  the image below, verify container access with
  `./install_nvidia.sh --check --verify-container --image ghcr.io/teaalc/ai_bonsai27:latest`.
- **WSL2:** install a working NVIDIA Windows driver. `/dev/dxg` and `/usr/lib/wsl`
  must be available. `run.sh` supplies device access and the read-only driver
  mount. Do not use the native Linux installer or install Linux NVIDIA drivers
  inside WSL2.

The LLM and context must fit in GPU memory; there is no automatic CPU offload.
With images enabled, the image service keeps its VAE and next-request text
encoder in VRAM between requests; the transformer temporarily replaces the
text encoder during image generation. See [image memory behavior](docs/architecture.md#gpu-memory-and-serialization).
The default 32,000-token setup was runtime-tested on an RTX 5070 Ti Laptop GPU
with 12 GB VRAM. A warmed concurrent text benchmark and 1024×1024 image test
reached 12.40 GB device-wide peak (11.54 GiB), including background GPU usage;
this leaves very little headroom on this host. See the
[combined VRAM measurement](docs/research/image-performance.md#concurrent-llmimage-vram-measurement-2026-10-23). Bonsai 2.5's BF16 vision encoder runs on CPU and uses system RAM.
See [host setup and diagnostics](docs/host-setup.md) or
[Podman Desktop/direct-engine setup](docs/desktop.md) for detailed requirements.

## Quick start with run.sh

Run the following from that directory inside Linux or WSL2. `podman pull`
downloads the **container image** with the runtimes and APIs; it does **not**
include model weights.

```bash
podman pull ghcr.io/teaalc/ai_bonsai27:latest
BONSAI_IMAGE=ghcr.io/teaalc/ai_bonsai27:latest \
BONSAI_MODEL_DIR="$PWD/models" ./run.sh
podman logs -f bonsai2-27b
```

`run.sh` explicitly logs `LLM: enabled/disabled` and `Image model: enabled/disabled`
before container creation. On a terminal, `enabled` is green and `disabled` is
red. Redirected logs stay plain; `NO_COLOR=1` also disables colors. These lines
describe the selected configuration; follow the container logs to check model readiness.

First startup automatically downloads missing **model weights** into
`./models`, verifies new downloads against pinned SHA256 checksums, then loads
models. Allow time and Internet access for this first run. Later starts reuse
the persistent cache:

Run `./download_models.sh` to prefetch the same files without starting a
container. It follows the same model, service and image encoder selections.
See the [complete file lists](#files-downloaded-per-model) and
[cache verification and repair](docs/model-cache.md). The container checks
CUDA access before downloading. Keep the model directory when recreating it.

Ctrl+C stops following logs and leaves the container running. Once ready:

```bash
curl --fail http://localhost:8080/health
```

`run.sh` checks settings, configures GPU access, mounts the model cache and
starts the container. Without `BONSAI_IMAGE`, it selects the last local build,
`localhost/bonsai2-27b:latest`. If the selected image is missing, it prompts for a
remote reference; Enter accepts `ghcr.io/teaalc/ai_bonsai27:latest`. Pre-pull and
select the image explicitly as above for unattended startup. Pull errors or
closed stdin stop startup. The container name and published ports must be free.

The API is available at `http://localhost:8080/v1`. Clients continue to use
model ID `bonsai2-27b` with the Bonsai 2.5 weights. Both Blackwell engines use
the official PTQ1_0 GGUF with its built-in MTP head, two draft tokens, q8_0
main and draft K/V, Flash Attention, and the BF16 CPU vision projector.
[Pinned upstream artifacts](https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF/tree/28a7093cc25bc151cc2b284c5570f12ce343fdcf)

### Experimental Bonsai-Inference on Blackwell (SM120)

Start the standard PTQ1_0 MTP image with `./run.sh --experimental` to
select Bonsai-Inference P01.1 on CUDA compute capability 12.0. Put the flag
before any arguments destined for the server. `./run.sh --help` shows the
startup options. With direct Podman startup,
place `--experimental` immediately after the image reference. A regular
start uses the standard llama-server runtime. On Ampere (SM86) and Ada
(SM89, including the RTX 40 series), the flag logs that no experimental
engine is available and starts the standard runtime for that GPU.
Check `podman logs <container>` for `LLM mode=standard` or
`LLM mode=experimental`, followed by the selected engine, CUDA capability
and runtime directory. The API and MCP URLs, service settings and clients
are the same in both modes.

P01.1 serves text and image inputs with text output through the same
OpenAI-compatible API. The language model and q8_0 K/V state use CUDA0, and
the BF16 vision encoder uses CPU memory. The independent image generation
service has its own runtime. The hardware used for the P01.1 measurements
was an RTX 5070 Ti Laptop GPU on WSL2.

```bash
mkdir -p "$PWD/results/bonsai-inference-build-tmp"
TMPDIR="$PWD/results/bonsai-inference-build-tmp" ./tools/build-bonsai-inference-backend.sh
./image_build.sh
BONSAI_IMAGE_ENABLED=0 ./run.sh --experimental
```

Run the build steps from a prepared checkout. The standard image build
includes the prepared P01.1 runtime alongside the normal Blackwell runtime
and records it in `results/last-build.json`. Use a disk-backed temporary
directory for the native compilation. On SM120, an
experimental start requires an image containing P01.1 and the PTQ1_0 model
variant. The option requires the LLM service to be enabled.

#### Bonsai 2.5 benchmark · standard llama-server vs experimental P01.1

Four paired, warmed runs on the WSL2 RTX 5070 Ti Laptop GPU used identical
Bonsai 2.5 27B PTQ1_0 MTP weights, a 32,000-token context, and q8_0 K/V.
Values read **standard → experimental** and show medians across blocks.

| Workload | Prefill (input tok/s) | Decode (output tok/s) | End to end (s) |
| --- | ---: | ---: | ---: |
| Short text | 99.59 → 95.41 | 53.80 → 56.08 | 3.79 → 3.65 |
| 4K text, uncached | 688.22 → 699.18 | 58.67 → 61.63 | 8.48 → 8.27 |
| 30K text, uncached | 568.94 → 597.44 | 36.92 → 41.78 | 57.34 → 54.37 |
| 4K text, cache hit | 21.20 → 19.51 | 58.45 → 61.38 | 2.69 → 2.60 |
| Vision | 94.32 → 89.39 | 51.30 → 52.36 | 3.41 → 3.46 |
| **Suite total (84 timed requests per engine)** | — | — | **1058.36 → 950.43** |

P01.1 saved a median 4.90% of suite time across the four pairs. The median
was 3.24% when the unusually slow standard block in pair 2 was left out.
Vision time to first token was 1.88 → 1.98 seconds. All timed cases passed
and both engines failed the same separate exact-format quality check.
[Full results, ranges, and quality checks](docs/research/bonsai-25-engine-benchmark-20261202.md)

#### Historical Bonsai 2 benchmark · standard llama-server vs experimental P01.1

Warmed Bonsai 2 27B PTQ1_0 runs with a 32,000-token context on an RTX 5070 Ti
Laptop GPU under WSL2. Values read **standard → experimental**. Standard is
the same-day Prism llama-server replay. Experimental shows the range of
session medians across the original P01.1 run and three repeats.

| Workload | Prefill (input tok/s) | Decode (output tok/s) | End to end (s) |
| --- | ---: | ---: | ---: |
| Short text | 101.63 → 95.52–101.79 | 49.40 → 49.75–50.46 | 4.08 → 4.00–4.09 |
| 4K text, uncached | 663.23 → 688.33–699.40 | 60.03 → 61.54–63.21 | 8.25 → 7.80–7.95 |
| 30K text, uncached | 586.71 → 588.14–603.86 | 38.36 → 41.50–42.07 | 55.60 → 53.55–55.14 |
| 4K text, cache hit | 22.11 → 20.73–22.88 | 58.16 → 61.01–62.05 | 2.28 → 2.14–2.22 |
| Vision | 119.57 → 99.94–124.31 | 52.98 → 52.65–54.35 | 2.95 → 2.84–3.23 |
| **Suite total (63 timed requests)** | — | — | **720.1 → 698.4–715.5** |

The suite total sums client-observed request times through the final stream
event and excludes startup, warmups and separate quality checks. Cache-hit
prefill counts only new tokens. The protocol's weighted end-to-end score
ranged from 3.55% faster to 0.06% slower on P01.1 against the Prism replay.
[Full benchmark and measurement protocol](docs/research/bonsai-inference-p011.md#measurement-points)

P01 remains the stored Bonsai-Inference benchmark control. Its archived
image and the measured P01.1 image have local tags
`localhost/bonsai-inference:p01` and `localhost/bonsai-inference:p01.1`.
The dedicated `image_build.sh --bonsai-inference` benchmark image workflow
keeps its separate image tags and receipt.
Run the comparison with `python3 -B tests/compare-bonsai-inference.py`
and `--use-selected-reference` to verify and reuse the stored P01
measurements. The archived Prism measurements provide the llama.cpp comparison.
[Experiment record](docs/research/bonsai-inference-experiments.md)
[Combined prototype measurements](docs/research/bonsai-inference-next-round.md)
[P01 follow-up](docs/research/bonsai-inference-p01-followup.md)
[P01 threshold sweep and reproduction](docs/research/bonsai-inference-thresholds.md)
[P01.1 three-query attention](docs/research/bonsai-inference-p011.md)

### Network access

By default, `BONSAI_BIND_ADDRESS=all` publishes the API and MCP on **all IPv4
and IPv6 interfaces**, on Linux and WSL2. Public container listeners accept both
families; the supervised LLM behind the gateway remains on private loopback.
Set `BONSAI_BIND_ADDRESS=127.0.0.1` for IPv4 local-only access, `::1` for IPv6
local-only access, or a specific IPv4/IPv6 host address to select an interface.
Explicit `0.0.0.0` selects all IPv4 interfaces; explicit `::` selects all IPv6 interfaces.
After container creation, `run.sh` prints the OpenAI-compatible `/v1` and MCP
`/mcp` URLs, their configured ports, and detected host addresses. Services may
still be loading. Remote clients need a routable server address and an open
host firewall; WSL2 also depends on Windows networking and forwarding settings.
For example, use `./simple_request.sh <server-ipv4>:8080` or an IPv6 URL
such as `./simple_request.sh '[2001:db8::10]:8080'`. Request clients prefer IPv4 for hostnames
and retain IPv6 fallback; explicit IPv6 URLs exercise IPv6 directly.
For diagnostics, test both `curl --noproxy '*' -4 http://localhost:8080/health`
and `curl --noproxy '*' -6 http://localhost:8080/health`, then the server's LAN address.
The LLM and image generation are enabled by default. Bonsai 2.5 uses 32,000
context tokens, medium reasoning, MTP depth 2, Flash Attention and q8_0
main/draft KV caches.

## Select Neutrino-2

Select Neutrino-2, based on Inkling 2 Mini, with `BONSAI_LLM_MODEL=neutrino-2`.
These examples run only the language and image-understanding model. The first
command is optional because startup fetches the same missing files.

```bash
BONSAI_LLM_MODEL=neutrino-2 BONSAI_IMAGE_ENABLED=0 ./download_models.sh
BONSAI_LLM_MODEL=neutrino-2 BONSAI_IMAGE_ENABLED=0 ./run.sh
```

For a short local check with a smaller KV cache, also set `BONSAI_CTX_SIZE=4096`.

Use model ID `neutrino-2` at `http://localhost:8080/v1`. The MCP endpoint
`http://localhost:8081/mcp` offers `chat_completion` for text and inline
PNG, JPEG or WebP images. It takes OpenAI-style `messages`, optional
`reasoning_effort`, `enable_thinking` and `max_tokens`. Add image generation by
leaving `BONSAI_IMAGE_ENABLED` at its default.

The container serves Neutrino-2 through pinned NInfer-all with the original
Fermion EAGLE-3 head, two draft tokens, int8 K/V, and 32,000 context tokens
by default. The Q8_0 Inkling vision weights are kept in host memory and
evaluated on the GPU. Bonsai 2.5 continues to use its bundled llama-server.
[Neutrino-2 CUDA runtime and vision](https://iamwavecut.github.io/ninfer-all/docs/neutrino2.html)

Neutrino-2 is distributed under the Fermion Community License 1.1. Review
its terms for attribution, redistribution and commercial use. The required
attribution is “Powered by Neutrino, Fermion Research”.
[Pinned model license](https://huggingface.co/WaveCut/Neutrino-2-NInfer-all/blob/1961f0f291f4e2779f9689bb942ba7a5bc39d533/LICENSE.md)

## Files downloaded per model

The names below are the exact flat filenames in `BONSAI_MODEL_DIR`, which
defaults to `./models`. Each enabled service downloads only its selected
files. The container image supplies the inference runtimes.

### Bonsai 2.5 27B

| Component | Cache file |
| --- | --- |
| Language model, tokenizer and integrated MTP drafter (default) | `Ternary-Bonsai-2.5-27B-PTQ1_0-mtp.gguf` |
| Language model, tokenizer and integrated MTP drafter (optional PQ2_0 image, in place of PTQ1_0) | `Ternary-Bonsai-2.5-27B-PQ2_0-mtp.gguf` |
| BF16 vision encoder and projector (both variants) | `Ternary-Bonsai-2.5-27B-mmproj-BF16.gguf` |

### Neutrino-2

| Component | Cache file |
| --- | --- |
| Language model and tokenizer, Inkling 2 Mini Q8_0 vision encoder/projector, and Fermion EAGLE-3 drafter in one bundle (5.92 GB) | `Neutrino-2-ninferall-v4.ninfer` |
| Fermion Community License | `Neutrino-2-LICENSE.md` |
| Attribution notice | `Neutrino-2-NOTICE` |
| Apache 2.0 license included with the bundle | `Neutrino-2-LICENSE-APACHE-2.0.txt` |

### Ternary Bonsai Image 4B

Both encoder profiles download these shared transformer, VAE and license files.

- `Bonsai-Image-4B-native--LICENSE`
- `Bonsai-Image-4B-native--NOTICE.md`
- `Bonsai-Image-4B-native--transformer-gemlite-int2--config.json`
- `Bonsai-Image-4B-native--transformer-gemlite-int2--gemlite_autotune.json`
- `Bonsai-Image-4B-native--transformer-gemlite-int2--quantization_config.json`
- `Bonsai-Image-4B-native--transformer-gemlite-int2--state_dict.pt`
- `Bonsai-Image-4B-native--vae--config.json`
- `Bonsai-Image-4B-native--vae--diffusion_pytorch_model.safetensors`

The default `BONSAI_IMAGE_ENCODER=native` also downloads Qwen3-4B HQQ encoder
weights, configuration, chat template and tokenizer files.

- `Bonsai-Image-4B-native--text_encoder-hqq-4bit--config.json`
- `Bonsai-Image-4B-native--text_encoder-hqq-4bit--qmodel.pt`
- `Bonsai-Image-4B-native--text_encoder-hqq-4bit--tokenizer--added_tokens.json`
- `Bonsai-Image-4B-native--text_encoder-hqq-4bit--tokenizer--chat_template.jinja`
- `Bonsai-Image-4B-native--text_encoder-hqq-4bit--tokenizer--merges.txt`
- `Bonsai-Image-4B-native--text_encoder-hqq-4bit--tokenizer--special_tokens_map.json`
- `Bonsai-Image-4B-native--text_encoder-hqq-4bit--tokenizer--tokenizer.json`
- `Bonsai-Image-4B-native--text_encoder-hqq-4bit--tokenizer--tokenizer_config.json`
- `Bonsai-Image-4B-native--text_encoder-hqq-4bit--tokenizer--vocab.json`

Set `BONSAI_IMAGE_ENCODER=small-cpu` to use the Qwen3-0.6B CPU encoder and
adapter. This profile downloads these files plus the shared files above.

- `Bonsai-Image-4B-adapter--LICENSE`
- `Bonsai-Image-4B-adapter--README.md`
- `Bonsai-Image-4B-adapter--adapter_v14_bal.safetensors`
- `Bonsai-Image-4B-adapter--src--adapter_lib.py`
- `Bonsai-Image-4B-small--LICENSE`
- `Bonsai-Image-4B-small--config.json`
- `Bonsai-Image-4B-small--merges.txt`
- `Bonsai-Image-4B-small--model.safetensors`
- `Bonsai-Image-4B-small--tokenizer.json`
- `Bonsai-Image-4B-small--tokenizer_config.json`
- `Bonsai-Image-4B-small--vocab.json`

## Select the services

Both the LLM and image generation are enabled by default (`BONSAI_IMAGE_LLM_ENABLED=1`,
`BONSAI_IMAGE_ENABLED=1`). The quick-start command above starts both services.
Use an image containing the image integration; a local build does not imply
that registry `latest` has already been published. See the
[image guide](docs/image-generation.md) for availability and complete usage.

**LLM only**, disabling image generation:

```bash
BONSAI_IMAGE=ghcr.io/teaalc/ai_bonsai27:latest \
BONSAI_MODEL_DIR="$PWD/models" BONSAI_IMAGE_ENABLED=0 ./run.sh
```

**Image generation only**, without loading or downloading LLM weights:

```bash
BONSAI_IMAGE=ghcr.io/teaalc/ai_bonsai27:latest \
BONSAI_MODEL_DIR="$PWD/models" \
BONSAI_IMAGE_ENABLED=1 BONSAI_IMAGE_LLM_ENABLED=0 ./run.sh
```

With images enabled, REST shares port **8080** with the LLM API; MCP uses
`http://localhost:8081/mcp`. Image generation defaults to the optimized native
encoder, four steps and 512×512 output. PNG, JPEG and WebP are supported.
Set `BONSAI_IMAGE_ENCODER=small-cpu` to reduce VRAM usage by running a smaller
text encoder and its adapter on the CPU. **Prompt adherence and image quality
suffer compared with the native encoder**, especially for complex instructions.
This experimental option uses the staged `reference-v1` engine rather than the
optimized native engine; leave `BONSAI_IMAGE_ENGINE` unset when selecting it.
Reference images require the default native engine. With that engine,
REST `/v1/images/edits` and MCP `generate_image` accept up to **two reference
images**; describe each reference's role, features and the desired shared scene
in detail. Full examples and recommended resolutions are in the
[image guide](docs/image-generation.md#reference-image-policy).

Models belong in `./models`. Saved images and metadata belong in `./outputs`.
Local test reports stay in `./results`; development history lives in `docs/history/`.
For development checks, run only the service being changed: image-only with
`BONSAI_IMAGE_LLM_ENABLED=0`, LLM-only with `BONSAI_IMAGE_ENABLED=0`; enable both
only for work spanning both services.

MCP returns only a download URL and compact metadata: download immediately;
its temporary files are deleted within 15 minutes, even with persistence enabled.
REST base64 responses do not persist generated files by default; the example
scripts save the images they receive. Image-only memory figures do not describe
the combined LLM/image working set.

## Important startup variables

Set these before `./run.sh`; its container command lists each supported setting
explicitly with its fallback. Empty image settings use the container defaults;
`0` remains an explicit value, for example to disable a service.

| Variable | Default | Purpose |
| --- | --- | --- |
| `BONSAI_IMAGE` | `localhost/bonsai2-27b:latest` | Container image; select the pulled GHCR image explicitly |
| `BONSAI_MODEL_DIR` | Caller's `./models` | Persistent host model cache |
| `BONSAI_CONTAINER_NAME` | `bonsai2-27b` | Container name |
| `BONSAI_PORT` | `8080` | Published REST/LLM API port |
| `BONSAI_BIND_ADDRESS` | `all` | All IPv4/IPv6 interfaces; an explicit IPv4/IPv6 address restricts the host binding |
| `BONSAI_LLM_MODEL` | `bonsai2-27b` | Select `bonsai2-27b` or `neutrino-2` |
| `BONSAI_CTX_SIZE` | `32000` | Context tokens, 512–262144 for Bonsai or 512–131072 for Neutrino-2 |
| `BONSAI_REASONING_EFFORT` | `medium` | `low`, `medium` or `xhigh`; `high` is invalid |
| `BONSAI_IMAGE_ENABLED` | `1` | Image generation enabled; `0` selects LLM-only operation |
| `BONSAI_IMAGE_LLM_ENABLED` | `1` | `0` selects image-only operation when images are enabled |
| `BONSAI_IMAGE_MCP_PORT` | `8081` | Published MCP port; keep distinct from API and internal LLM port 8082 |
| `BONSAI_IMAGE_WIDTH`, `BONSAI_IMAGE_HEIGHT` | `512` | Default generated image dimensions |
| `BONSAI_IMAGE_STEPS` | `4` | Default image-generation steps, 1–8 |
| `BONSAI_IMAGE_HOST_OUTPUT_DIR` | Caller's `./outputs` | Host directory for saved images and metadata |
| `BONSAI_IMAGE_SAVE_OUTPUTS` | `0` | `1` saves REST base64 generation outputs server-side too; MCP always expires |

Boolean settings accept `0` or `1`; disabling both services is invalid.
`BONSAI_BASE_URL` selects the endpoint for request/test clients, not the server
bind address. All settings, including download limits, image memory controls
and container-only paths, are in the [configuration reference](docs/configuration.md).

## Test the running container

Wait for `/health` to return HTTP 200, then use the tests for the enabled mode:

```bash
curl --fail http://localhost:8080/health
curl --fail http://localhost:8080/v1/models
```

For the LLM, send a short text request:

```bash
curl --fail http://localhost:8080/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"bonsai2-27b","messages":[{"role":"user","content":"What is 19 + 23?"}],"max_tokens":128,"chat_template_kwargs":{"enable_thinking":false}}'
```

For Neutrino-2, use `"model":"neutrino-2"` in the same request. This short smoke test disables thinking. For normal reasoning requests allow
more completion tokens. Test vision with `./simple_request.sh`; it sends the
included image and prints JSON, without generating an image.
The shared gateway (enabled by default) accepts PNG, JPEG and WebP inputs for
`/v1/chat/completions`. Inline `data:image/webp;base64,...` images are automatically
converted to PNG on CPU before forwarding to the VLM. Dimensions and decoded
RGBA pixels, including full and partial transparency, are preserved without
resizing or background compositing; EXIF orientation is applied. No client
changes are required. PNG/JPEG inputs and streamed responses retain their
existing behavior. Direct Bonsai LLM-only mode serves PNG/JPEG. Neutrino-2 keeps the shared
gateway and MCP active in LLM-only mode. This is separate from image-generation REST/MCP output and reference
codecs. See the measured checks in `RECHERCHE.md`.

For image generation:

```bash
curl --fail http://localhost:8080/v1/images/status
./simple_image_request.sh
```

The image script saves its response and image under `./outputs`. Use the same
text benchmark for either LLM. It discovers the model through `/v1/models`.

```bash
./simple_text_benchmark.sh       # LLM: ten exchanges; can take several minutes
./simple_image_benchmark.sh      # Images: excluded warmups, timed requests and quality images
```

Run only scripts for enabled services. For a different API port or host, prefix
the client command with `BONSAI_BASE_URL=http://HOST:PORT`. The testing guide
also covers the fresh-container benchmark with excluded warmups and
checksum-bound evidence. [Testing](docs/testing.md) ·
[Image guide](docs/image-generation.md) · [API examples](docs/api-examples.md)

The [Bonsai 2.5 coding comparison](docs/research/bonsai-25-coding-20261130.md)
records the pinned PTQ1_0 MTP candidate, the ten paired Python tasks, and the
command to reproduce the comparison on the local LLM runtime.

The [Blackwell batch tuning report](docs/research/blackwell-batch-tuning-20261130.md)
records interleaved decode and prefill measurements on the RTX 5070 Ti Laptop
GPU and includes the benchmark command.

The [LLM inference reference protocol](docs/research/llm-engine-reference-v1.md)
defines the frozen workload and measurement boundaries for comparing inference
engines, with a pinned local llama.cpp reference.
The project copy of the [inference optimisation skill](tools/skills/inference-optimisation/SKILL.md)
includes optional observations from the Bonsai tuning runs.

For training-free reasoning experiments, use the opt-in
[request policies and paired mini benchmark](docs/research/reasoning-efficiency.md).
The default suite compares **60 tasks per policy**: 20 easy, 20 medium and
20 hard, each with six coding tasks. It draws from GSM8K, BBH, ARC-Challenge,
HumanEval and the integer-answer subset of MATH-500, with excluded warmups
and a hard 20-minute supervisor. See the [difficulty protocol](docs/research/reasoning-suite.md). It records
actual usage, latency, paired quality regressions and identified evidence.
Its small sample cannot prove a quality loss below 0.5 percentage points.
Run it against an LLM-only container (`BONSAI_IMAGE_ENABLED=0`); production
reasoning and GPU defaults are unchanged.
The separate expanded fixture uses **120 tasks: 40 per difficulty**, retaining
the previous 60 tasks and consuming the frozen holdout as development data.
Run `tests/run-reasoning-benchmark120.sh`; its outer deadline is 2390 seconds,
while the original 60-task wrapper retains its 20-minute limit.
The [synthetic termination suite](docs/research/synthetic-reasoning-60.md)
adds 30 easy and 30 hard authored development probes. Each tier contains ten
proof, ten software and ten philosophy tasks. Its public-request exporter
excludes private answers and checks; software is graded in restricted containers,
while proof and philosophy require blinded substantive review. These probes
are in-sample development material, not independent quality evidence.
`tests/run-synthetic-reasoning-benchmark.sh --policy baseline --output <new-directory>`
runs all60 plus six retained excluded warmups against the identified local
LLM-only runtime. The other frozen references are `bounded-delimiter` and
`bounded-fallback-margin12-128`. The synthetic-only ceiling is7200 seconds,
with a shared240-second generation deadline per task and8192 per-attempt cap;
all retry costs count. Original benchmark deadlines remain unchanged. Use
`python3 -B tests/synthetic_reasoning_benchmark.py --audit <run-directory>` to
check execution evidence. This audit does not assign substantive quality.
The [strategic reasoning proposal](docs/research/strategic-reasoning.md)
describes adaptive exits and retained alternative paths. Its
[executable API prototype](docs/research/strategic-reasoning-prototype.md)
adds opt-in checked early answers, input-dependent budgets, charged baseline
replays and a confidence-coverage diagnostic. GPU-state branching remains a
design; broad early acceptance is experimental and has no quality guarantee.
The optional [Blackwell MTP probability hook](docs/research/mtp-confidence-gap.md)
fixes missing per-token target probabilities for observation. Build it with
`./tools/build-blackwell-backend.sh --mtp-probabilities`, then
`./image_build.sh --blackwell-source`. It preserves MTP2 and GPU placement,
adds measurement overhead, and does not itself reduce reasoning tokens. Its raw
records include UTF-8 fragments and suppressed stop bytes. Probability requests
require non-streaming responses; ordinary streaming remains supported.
For a matched larger-cap comparison, pass `--max-tokens 8192
--request-timeout 240` to both baseline and candidate; the default stays 4096.
The completion cap includes reasoning and the visible answer. A fully returned
length-capped first controller attempt is counted as a failure with its raw
costs, then the suite continues only after confirming the server is idle.
For a consistently cached single-slot comparison, pass `--cache-prompt` to
every arm. The fallback follow-up policies are `bounded-fallback-margin12`,
`bounded-fallback-margin12-64`, `bounded-fallback-margin12-128` and
`bounded-live-continuation`, all with `--budget 128`. They require the optional
native reasoning-controls build. Sparse checks retain sentence boundaries
and wait at least 64/128 newly accepted reasoning tokens between due checks;
the default interval 0 preserves the previous behavior. Live continuation uses
an observational 512-token checkpoint within one unchanged native request,
with an 8192-token completion cap. It is a longer first attempt, not external
pause/resume or a reconstructed text prefix. Its possible public-risk replay
raises the aggregate ceiling to 16,384 generated tokens; every token is charged.
`tools/reasoning_statistics.py` audits complete runs and produces exploratory
paired task bootstrap intervals, exact McNemar tests, per-attempt costs and GPU
power estimates. Nonstreaming TTFT stays unknown. The shared generation deadline
is 240 seconds across all attempts of one task when `--request-timeout 240`
is selected; grading and retokenization diagnostics are outside task timing.
The [completed follow-up](docs/research/reasoning-followup-20261112.md) repeats
57/60 with 35,733 generated tokens and 614.563 task seconds for interval64,
versus bounded at 57/60, 38,043 and 651.688: 6.07% fewer tokens and 5.70% less
measured time. Its native controls remain opt-in. The 50% original target and
0.5-point population quality tolerance are unestablished. The protocol and
complete statistics are in `data/research/strategic-20261112-followup/`.
The [expanded 120-task comparison](docs/research/reasoning-expanded-20261113.md)
changes that ranking: dense/64 lose two/one bounded-correct answers.
Interval128 matches bounded at 115/120 with 80,386 versus 83,706 generated
tokens (3.97% fewer), but task time is effectively equal (1538.91/1538.83 s).
The original baseline scores 114/120 with 96,443 tokens and 1832.08 s.
Live continuation scores 108/120 despite normal completion of every task.
All arms have full coverage; capped tasks remain charged and scored as failures.
The 50% target and 0.5-point population quality tolerance remain unestablished.
The [experiment journal](RESEARCH.md) is updated after each experiment, including
failed and incomplete runs. Passive trace diagnostics and checksum-bound
comparisons live in `tools/reasoning_diagnostics.py` and
`tools/compare_reasoning_runs.py`; neither issues model requests.
The append-only trace adapter and its separate synthetic repair probe are
experimental. Specific short error notes improved 3 of 15 controlled cases
without observed damage, but cost 3.85 times as many tokens as unchanged
continuation. This does not establish benchmark savings or a safe pruning gate.
See the journal for numeric self-estimation failures and all charged probe costs.
The November 12 sampler/bounded-first profiles are opt-in and retain the original
request as their fallback. Their strict retry idle gate and actual all-attempt
costs are described in the [suite guide](docs/research/reasoning-suite.md).
`tools/reasoning_leaderboard.py` builds a descriptive, checksum-audited ranking;
unknown-cost partial runs cannot occupy a full-suite rank.
The [November 12 results report](docs/research/reasoning-results-20261112.md)
collects the baseline, Top 10, separate native-image cohort and independent
follow-up feasibility screens. Calculator delegation increased total tokens;
activation steering saved 5.18% on twelve authored cases. Neither advances.
Python delegation saved 47.75% on sixteen independent cases, but lost one
previously correct answer and is rejected. A router between the tested full
and short endpoints cannot reach 50% even under hindsight selection on its
independent training screen, so no router was trained.
Terminal Python delivery saves 20.45% tokens on twenty independent tasks but
fails its fixed 50% gate. Retrieved procedural cards and protected notation
fail their component gates; text-marker and private-JSON compute protocols
fail prerequisites before comparative efficacy testing.
`tools/trace_diagnostics.py` reads finalized saved runs without model requests
and reconciles per-attempt costs while counting descriptive text features.
These features are neither correctness estimates nor safe stopping rules.
Chinese reasoning passed that small gate but failed its incomplete sixty-task
attempt. The current best reproduced zero-paired-loss candidate saves 22.24%
actual generated tokens (16.78% historical prompt-plus-completion saving);
the full 50%/0.5-point goal remains unmet.

The final matched sixty-task pair on the restored original single slot with
32,000 context tokens confirms bounded-delimiter at 57/60 versus 56/60,
38,043 versus 48,925 generated tokens and 654.809 versus 941.222 task seconds:
22.24% less generation and 30.43% less measured time. Both full arms pass the
identity/index/cost audit; exact saved controller replay also passes. Count all generated thinking, final answers, judges and rejected
attempts once using actual completion usage; prompt/cache counters are separate
diagnostics. Python-terminal regresses to 53/60 for only 3.95% fewer generated
tokens and is rejected. The three-prefix judge arm is incomplete and unranked;
a separate readiness-question diagnostic fails its fixed prerequisite.
The separate earlier research cohort used GPU slot0 for main reasoning and
slot1 for readiness checks, reporting 16128 context tokens per slot after
alignment. Its own matched time saving was 22.87%; keep those times separate.
The development server is restored to one slot and exactly32,000 context tokens;
production defaults remain unchanged. MTP-2 stays fixed. See
[RESEARCH.md](RESEARCH.md) for preregistration and partial-run limitations.

The optional native prototype uses
`./tools/build-blackwell-backend.sh --reasoning-controls`, followed by
`./image_build.sh --blackwell-source`. This alternative patch includes the
probability hook; select it instead of `--mtp-probabilities`. It adds
default-disabled `reasoning_end_margin`, `reasoning_end_min_tokens`,
`reasoning_marker_penalty`, `reasoning_rank_entropy_lambda`,
`reasoning_end_check_interval` and `completion_soft_checkpoint` request controls.
The entropy parameter is a SyncThink-inspired research adaptation: full raw-vocabulary
entropy, zero-based end-token rank, accepted generated reasoning tokens in the
current block plus one, pacing ceiling 8192, and no punctuation requirement.
Its default -1 disables it; the single preregistered research arm uses 0.8.
Its independent twelve-case pilot saved 56.66% total tokens and 59.45% request
time, but lost two baseline-correct answers (10/12 versus 12/12). It is rejected;
no sixty-task evaluation or production promotion follows.
Its build requires pinned-vocabulary
sampler tests and retains the executable and test log in the runtime inventory.
Native margin12 was also repeated on all 60: 56 correct, 45,387 generated
tokens and 1,035.659 task seconds. Its 7.23% generation saving does not improve
measured latency on its own. The fixed fallback-combination projection was
initially deferred by the 50% gate. The separately authorized follow-up now
measures the combination: dense fallback reaches 57/60, 35,557 generated tokens
and 616.084 seconds; sparse variants and reverse-order confirmation are reported
in the linked follow-up. Historical and fresh runtime timings stay separate.

This experimental build needs independent API gates and a fresh matched
baseline before performance comparisons; it is not a deployment recommendation.
The opt-in `--single-policy caveman` tests terse internal notes while retaining
normal final-answer requirements. Its frozen8192-cap trial was negative and
incomplete: on23 returned task pairs it used52394 tokens versus31496 baseline,
with20 versus22 correct. The next request timed out; full-suite cost remains
unknown. It is an experimental request policy, with no runtime-default change.

Use `--single-policy baseline` to run the full 60-task suite once per
configuration; each invocation keeps the 20-minute supervisor.
Add `--observe-confidence` to that baseline command for passive, checksum-bound
top-20 window measurements. It does not change stopping or enable pruning.

## Stop, restart or change settings

```bash
podman stop bonsai2-27b
podman start bonsai2-27b
podman logs -f bonsai2-27b
```

`podman start` reuses the original settings. To change environment variables,
ports or service modes, stop and remove the container, then rerun with the new
settings. Keep the same model directory to reuse downloaded weights:

```bash
podman stop bonsai2-27b
podman rm bonsai2-27b
BONSAI_IMAGE=ghcr.io/teaalc/ai_bonsai27:latest \
BONSAI_MODEL_DIR="$PWD/models" \
BONSAI_CTX_SIZE=16384 BONSAI_PORT=8090 \
BONSAI_BIND_ADDRESS=127.0.0.1 ./run.sh
```

To update, pull the desired image and recreate the container. Saved models and
outputs remain in their host directories.

## Troubleshooting

Start with `podman ps -a` and `podman logs --tail 100 bonsai2-27b`.
The API is ready only when `/health` returns HTTP 200.

| Symptom | Action |
| --- | --- |
| Missing `libcuda.so.1`, CUDA query failure or CDI error | On native Linux run `./install_nvidia.sh --check --verify-container --image ghcr.io/teaalc/ai_bonsai27:latest`; check driver/CDI setup. On WSL2 check the Windows driver, `/dev/dxg` and `/usr/lib/wsl` |
| Podman 4 rejects `additionalGids` | On native Linux use `./install_nvidia.sh --repair-cdi`; see [host setup](docs/host-setup.md) for permission limitations |
| Out of GPU memory | Stop other GPU workloads, reduce `BONSAI_CTX_SIZE`, set `BONSAI_IMAGE_ENABLED=0` for LLM-only, or set `BONSAI_IMAGE_LLM_ENABLED=0` for image-only |
| Container name or port already in use | Recreate the old container or select a unique name and free API/MCP ports |
| Download appears stalled or cache lock times out | Inspect logs and shared-cache users; see [cache recovery](docs/model-cache.md) before removing locks |
| GHCR authentication failure | For a private package, use `podman login ghcr.io --username YOUR_GITHUB_USERNAME` with authorized `read:packages` credentials |
| Client cannot connect | Check health/logs, published port, bind address and firewall; remote clients use the server's LAN address, not `0.0.0.0` |
| Image endpoint missing | Enable `BONSAI_IMAGE_ENABLED=1` and recreate with an image containing the image integration |

Successful downloads or host `nvidia-smi` alone do not prove container GPU
access. Host drivers supply actual CUDA driver libraries; a backend override
cannot fix missing GPU access. See [host diagnostics](docs/host-setup.md) and
[Desktop setup](docs/desktop.md) for deeper checks.

Image builds retain the Ampere, Ada and Blackwell backends, including prepared
specialized Ada/Blackwell runtimes. A separate packing stage stores byte-identical
backend libraries once and preserves each backend path with relative symlinks.
Different library versions, upstream checksums and license files are preserved;
verified host bundles are unchanged. See [building](docs/building.md).

## Further documentation

- [Image generation, REST, MCP and references](docs/image-generation.md)
- [Complete configuration reference](docs/configuration.md)
- [Model cache, download recovery and offline transfer](docs/model-cache.md)
- [Build the container and optional backends](docs/building.md)
- [Versioning, releases and publication](docs/releases.md)
- [Container architecture](docs/architecture.md) and [research decisions](docs/research/README.md)
- [Developer maintenance and documentation](docs/development.md)
- [Validation and recorded measurements](docs/validation.md), [research index](RECHERCHE.md)
- [Documentation website and playable model-built demo](https://teaalc.github.io/ai_bonsai27/)

Experimental SM89 reasoning controls can be prepared separately with
`BONSAI_BUILD_JOBS=2 ./tools/build-ada-reasoning-backend.sh`, then selected explicitly
using `./image_build.sh --ada-reasoning-source`. This uses the newer pinned Prism
source and unchanged mandatory controls patch, packaged for `89-real` under
`data/backends/ada-reasoning-source/runtime`. The normal Ada profile and default
image selection stay unchanged. Compilation and native tests alone do not validate
PTQ1_0/MTP inference on Ada; run identified, warmed API and benchmark checks on the
actual deployment GPU before claiming compatibility or speedups.
The experimental profile has now passed identified text, vision and coding API
checks on the RTX4070 Ti Super VM. Its synthetic reference comparisons are
recorded in the [termination-suite report](docs/research/synthetic-reasoning-60.md);
they do not establish a quality-preserving token saving on that task mix.

## License

Project-owned material is available under the source-available
[MIT + No Capture License (MITNC-1.1)](LICENSE), identified as
`LicenseRef-MITNC-1.1`. The container image records this identifier in its OCI
license label and includes the project license at `/opt/bonsai/LICENSE`.

Bundled third-party software and downloaded models remain under their respective
licenses. Copies distributed under the previous MIT license retain the terms
supplied with those copies.
