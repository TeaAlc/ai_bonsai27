![Unicorns in a fairyland landscape](assets/fairyland-unicorns-1080p.png)

# Bonsai 2 27B: run locally with Podman

The container provides local NVIDIA GPU inference with:

- **Text chat and reasoning:** Bonsai 2 27B through an OpenAI-compatible API,
  including streamed responses.
- **Image understanding:** send images to the LLM through the same chat API.
- **Image generation (enabled by default):** Ternary Bonsai Image 4B through an
  OpenAI-compatible image REST API and MCP, with PNG/JPEG/WebP output and up to
  two reference images.

Both models start by default. You can also run the LLM alone or just the image model.
Start with a prebuilt container image; no local build is required.

- [Requirements and NVIDIA setup](#requirements-and-nvidia-setup)
- [Quick start with run.sh](#quick-start-with-runsh)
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
[combined VRAM measurement](docs/research/image-performance.md#concurrent-llmimage-vram-measurement-2026-10-23). The LLM's vision encoder runs on CPU and uses system RAM.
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

| Selected mode | Models downloaded if missing |
| --- | --- |
| LLM-only | Bonsai 2 27B and its vision projector |
| LLM + image generation (default) | LLM/vision files plus the image model, text encoder and VAE |
| Image-only | Image model, text encoder and VAE; no LLM files |

No manual model download is required. To prefetch models without starting the
container, run `./download_models.sh`. By default it prepares LLM, vision, image
model, text encoder, VAE, tokenizers and licenses in `./models`. The same service
flags select LLM-only or image-only downloads; see [model cache](docs/model-cache.md).
Actual CUDA access is checked before automatic container model downloads. Keep the model directory when recreating the container.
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

The API is available at `http://localhost:8080/v1`, with model ID `bonsai2-27b`.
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
Both models are enabled by default. Other defaults are 32,000 context tokens,
medium reasoning, MTP depth 2, Flash Attention and q8_0 main/draft KV caches.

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
| `BONSAI_CTX_SIZE` | `32000` | LLM context tokens, 512–262144; larger contexts need more VRAM |
| `BONSAI_REASONING_EFFORT` | `medium` | `low`, `medium` or `xhigh`; `high` is invalid |
| `BONSAI_IMAGE_ENABLED` | `1` | Image REST and MCP enabled; `0` selects LLM-only operation |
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

This short smoke test disables thinking. For normal reasoning requests allow
more completion tokens. Test vision with `./simple_request.sh`; it sends the
included image and prints JSON, without generating an image.
The shared gateway (enabled by default) accepts PNG, JPEG and WebP inputs for
`/v1/chat/completions`. Inline `data:image/webp;base64,...` images are automatically
converted to PNG on CPU before forwarding to the VLM. Dimensions and decoded
RGBA pixels, including full and partial transparency, are preserved without
resizing or background compositing; EXIF orientation is applied. No client
changes are required. PNG/JPEG inputs and streamed responses retain their
existing behavior. Direct LLM-only mode bypasses this gateway and still requires
PNG/JPEG. This is separate from image-generation REST/MCP output and reference
codecs. See the measured checks in `RECHERCHE.md`.

For image generation:

```bash
curl --fail http://localhost:8080/v1/images/status
./simple_image_request.sh
```

The image script saves its response and image under `./outputs`. To exercise
repeated requests and collect warmed timing samples:

```bash
./simple_text_benchmark.sh       # LLM: ten exchanges; can take several minutes
./simple_image_benchmark.sh      # Images: excluded warmups, timed requests and quality images
```

Run only scripts for enabled services. For a different API port or host, prefix
the client command with `BONSAI_BASE_URL=http://HOST:PORT`. Image/script details
are in the [image guide](docs/image-generation.md); text benchmark behavior and
reports are in [testing](docs/testing.md). More text/vision request examples are
in [API examples](docs/api-examples.md).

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
