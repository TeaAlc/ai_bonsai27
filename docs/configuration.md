# Runtime configuration reference

[Back to README](../README.md). Run commands from the repository root.

## Configuration

### Host startup variables

These are the core host startup variables read by `run.sh`. Image-service
variables are listed separately below and forwarded by the script.

| Variable | Default | Purpose |
| --- | --- | --- |
| `BONSAI_MODEL_DIR` | Caller’s `./models` | Host directory mounted read/write at `/models`; created if missing |
| `BONSAI_CTX_SIZE` | `32000` | Context window in tokens; integer 512–262144 (VRAM permitting) |
| `BONSAI_REASONING_EFFORT` | `medium` | Reasoning effort: `low`, `medium`, or `xhigh` |
| `BONSAI_PORT` | `8080` | Available host TCP port, 1–65535 |
| `BONSAI_BIND_ADDRESS` | `all` | All IPv4/IPv6 interfaces; explicit IPv4/IPv6 address selects a host binding (`127.0.0.1` or `::1` for local-only access) |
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

## Image-service variables

`run.sh` lists forwarded settings explicitly. Empty image-service settings select
the defaults below inside the container, just like unset settings. The literal
value `0` is preserved: it disables flags or the CUDA allocator allowance where
documented, and remains invalid for positive-only limits such as steps/timeouts.
Internal supervisor variables are not forwarded from the host.

| Variable | Default | Meaning |
| --- | --- | --- |
| `BONSAI_IMAGE_ENABLED` | `1` | Load/serve the image service when `1` |
| `BONSAI_IMAGE_LLM_ENABLED` | `1` | Run the existing LLM when `1`; `0` enables image-only development |
| `BONSAI_IMAGE_ENGINE` | `host-cache-hidden` for staged/native; otherwise `reference-v1` | Selected optimization; `host-cache` retains unused encoder logits for comparison |
| `BONSAI_IMAGE_PROFILE` | `staged` | `baseline`: all resident, full decode; default staged/native: persistent VAE, alternating encoder/transformer, encoder prefetched after decode; `reference-v1` preserves fully separated residency |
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
| `BONSAI_IMAGE_SAVE_OUTPUTS` | `0` | Save REST generated images and metadata when 1; REST URL responses always save; MCP downloads always expire within 15 minutes |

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

On Linux and WSL2, `run.sh` publishes REST and MCP on all IPv4 and IPv6
interfaces by default. Public container sockets accept both families. The
supervised LLM remains private on loopback port 8082. Explicit host bindings
accept IPv4 or IPv6, without URL brackets. The script prints concrete `/v1`
and `/mcp` URLs after creation, including IPv6 bracket notation, configured
ports, loopback and detected routable interface addresses. Startup may still
be in progress. Remote access requires host routing and firewall permission;
WSL2 additionally depends on Windows networking. Request clients prefer IPv4
for hostnames and fall back to IPv6; explicit IPv6 URLs connect directly.

The shared gateway automatically converts inline base64 WebP image content in
JSON chat-completion requests to PNG before forwarding to the LLM. The CPU
conversion preserves decoded RGBA pixels and alpha without flattening or
resizing, applies EXIF orientation, and uses the first frame of animated WebP.
It does not fetch remote image URLs. Existing image upload bounds apply:
30 MiB per JSON chat request, 10 MiB per WebP file, and at most 16,777,216
pixels per converted image. Invalid WebP returns an OpenAI-style HTTP 400;
oversized chat bodies return HTTP 413. The proxy recalculates Content-Length
and continues streaming upstream responses. Direct LLM-only mode bypasses
this gateway and still accepts PNG/JPEG rather than native WebP.
