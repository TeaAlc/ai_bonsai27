# Container architecture

[User quick start](../README.md) · [Build](building.md) ·
[Configuration](configuration.md) · [Research decisions](research/README.md)

## Build and persistent data

`prepare.sh` verifies pinned model/backend inputs; it does not build the image.
`image_build.sh` snapshots verified inputs and creates the container image,
recording its identity and dependency inventory in `results/last-build.json`.
Model weights are downloaded into the persistent cache, not baked into layers.
Native backend compiler tools run separately; publication is explicit through
`image_push.sh`. See [build instructions](building.md) and [releases](releases.md).

| Host data | Container location | Purpose |
| --- | --- | --- |
| `BONSAI_MODEL_DIR` (examples use `./models`) | `/models` | LLM GGUF/projector and unique flat image-model artifacts; writable cache |
| `BONSAI_IMAGE_HOST_OUTPUT_DIR` (normally `./outputs`) | `/outputs` | Explicitly saved generations and metadata, including URL responses |
| `results/` | Not mounted by default | Host test evidence and build receipts |

Base64/MCP responses do not save generated files by default. Example clients
explicitly save received images. Neither references nor generations belong in
the model cache. Temporary model views supply upstream directory layouts
without changing the flat persistent artifact names.

Public REST and MCP use IPv4/IPv6 dual-stack sockets; direct LLM-only mode
binds `::`. Host `run.sh` publishes both families without a host-IP restriction
by default (`BONSAI_BIND_ADDRESS=all`). An explicit IPv4/IPv6 bind selects a
host NIC/address. The supervised LLM stays on private loopback behind the
public gateway. Network publication is identical for Linux CDI and WSL2 dxg.

## Startup and process ownership

1. Host `run.sh` validates settings, resolves persistent paths relative to the
   caller, selects a locally available or explicitly confirmed/pulled image,
   configures GPU devices/mounts and invokes Podman with `--pull=never`.
2. The container entrypoint validates settings and cache paths and checks actual
   CUDA driver access before downloading missing models. Backend selection must
   match CUDA device 0. Native Linux uses NVIDIA CDI; WSL2 uses `/dev/dxg` and
   read-only `/usr/lib/wsl` driver libraries.
3. In LLM-only mode, the entrypoint prepares the LLM cache/backend and replaces
   itself with `llama-server` using `exec`. No image supervisor or gateway runs.
4. With images enabled, the entrypoint starts `data/image/launcher.py` after the
   CUDA check. The supervisor completes image artifact preparation, starts the
   REST and MCP processes, and starts the ordinary LLM entrypoint on an internal
   loopback endpoint if the LLM is enabled. Image-only mode skips LLM preparation.
5. The supervisor forwards stop signals to its child process groups. An
   unexpected child exit ends the supervised service and shuts down its siblings;
   stop/exit handling is not a distributed restart mechanism.

## Interfaces and request routing

Defaults below describe routing; the authoritative environment-variable list is
[configuration](configuration.md). Host `BONSAI_PORT` may differ from the public
container port. Internal llama-server is never published by `run.sh`.

| Mode | REST/LLM API | MCP | Internal llama-server |
| --- | --- | --- | --- |
| LLM-only | Direct llama-server, container port 8080 | Absent | No separate internal endpoint |
| Image-only | Image REST service, container port 8080 | `/mcp`, port 8081 | Absent |
| Combined | Shared gateway, container port 8080 | `/mcp`, port 8081 | `127.0.0.1:8082` |

The host bind address defaults to `0.0.0.0`; local-only startup uses
`BONSAI_BIND_ADDRESS=127.0.0.1`. The gateway owns image endpoints and forwards
LLM requests, including SSE streams, to llama-server. `/v1/models` combines
available model IDs. Readiness is queried through `/health`; it is not a proof
that every requested image size or concurrent workload fits available memory.

| Request | Execution path |
| --- | --- |
| Text chat / LLM vision | Client → public API → llama-server (direct in LLM-only mode) |
| Image generation | Client → `/v1/images/generations` → REST-owned image runtime |
| Reference editing | Client → `/v1/images/edits` → CPU input decoding → same image runtime |
| MCP generation/editing | MCP client → `generate_image` → loopback REST → same image runtime |
| MCP status | MCP client → `image_status` → REST status |

## GPU memory and serialization

LLM weights, embeddings, MTP weights, KV caches and recurrent state stay on
CUDA0. Its separate BF16 vision encoder/projector stays on CPU through
`--no-mmproj-offload`. There is no automatic LLM CPU offload.

The REST process is the **only image CUDA owner**. MCP is an HTTP client and
never instantiates image models. The default `host-cache-hidden` image runtime
keeps the full BF16 VAE on CUDA0 after its first use. Text encoder and transformer
alternate on CUDA0, using prepared system-RAM weights between phases; they never
overlap each other. After decoding and releasing its temporary tensors, the
runtime reloads the text encoder before returning the response. Idle residency
therefore consists of VAE plus text encoder. Request timing includes this reload.
Failed requests offload the large components so the next request can recover.
This staging does not move LLM tensors.
A shared REST lock serializes image calls, including sequential `n` requests,
and remains held until a cancelled request's worker has finished cleanup.

The image lock does not serialize LLM inference against image inference. Combined
mode needs room for both working sets; the image allocator budget is neither a
whole-device cap nor a hardware memory partition. Allocated, reserved, driver/
context and whole-device memory differ. See [measured limits](research/image-performance.md).

## Reference conditioning and output conversion

`data/image/inputs.py` bounds and decodes PNG/JPEG/WebP inputs on CPU. Public
editing accepts one or two references via multipart uploads or JSON data URLs;
remote URLs, File API IDs and masks are rejected. References are normalized to
fit a 512-pixel longest edge with dimensions divisible by 16. Detailed prompts
must identify each source's role, retained features and the shared scene.

`data/image/reference_runtime.py` extends the selected runtime with the validated
Diffusers VAE preparation, reference IDs and token conditioning. Exact tensor
layout matters for the BF16 VAE path. Reference hooks/tokens are removed after
requests, including failure cleanup. The frozen
`data/image/reference/staged_v1.py` baseline remains unchanged and text-only.
See [reference research](image-references.md) for quality limitations and evidence.

The runtime generates PNG. REST performs requested JPEG or lossless WebP
conversion; WebP preserves alpha when present. JPEG composites transparency
on white. MCP receives the converted response from REST. Output formats and
image-edit transport are documented in the [image guide](image-generation.md).

## Verification and evidence

Use the [four simple user scripts](../README.md#test-the-running-container) for
smoke tests and warmed benchmarks. Deeper acceptance contracts and recorded
results are in [validation](validation.md). Historical measurements are retained
under [history](history/container-validation.md); research findings are indexed
separately under [research](research/README.md). This architecture description
does not establish untested platform support or a fresh runtime test result.
