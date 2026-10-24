# Ternary image generation: REST and MCP

[Back to README](../README.md) · [Validation](validation.md) ·
[Measured performance](research/image-performance.md)

Run commands from the repository root. Use a container built with the image
integration; the existence of a local build does not mean GHCR `latest` has
already been updated. See [building the container](building.md) for backend preparation and image creation.
The ordinary publication workflow is described in [releases](releases.md).

## Start the required services

The default enables both the LLM and ternary image runtime:

```bash
BONSAI_MODEL_DIR="$PWD/models" \
BONSAI_IMAGE_ENABLED=1 \
BONSAI_CONTAINER_NAME=bonsai-combined \
BONSAI_BIND_ADDRESS=127.0.0.1 ./run.sh
```

For image-only development without loading or downloading LLM weights:

```bash
BONSAI_MODEL_DIR="$PWD/models" \
BONSAI_IMAGE_ENABLED=1 BONSAI_IMAGE_LLM_ENABLED=0 \
BONSAI_CONTAINER_NAME=bonsai-image \
BONSAI_BIND_ADDRESS=127.0.0.1 ./run.sh
```

Choose an unused container name and free ports. These examples are alternatives,
not commands to start both containers on the same ports. Use `BONSAI_PORT` for a
nondefault public API port and `BONSAI_IMAGE_MCP_PORT` for a different MCP port.
Follow startup with `podman logs -f <container-name>`; Ctrl+C only stops following
the log. Stop the service with `podman stop <container-name>`.

| Mode | Settings | Public endpoints |
| --- | --- | --- |
| LLM-only | `BONSAI_IMAGE_ENABLED=0`, `BONSAI_IMAGE_LLM_ENABLED=1` | Direct llama-server on 8080 |
| Image-only | `BONSAI_IMAGE_ENABLED=1`, `BONSAI_IMAGE_LLM_ENABLED=0` | REST on 8080, MCP on 8081 |
| Combined (default) | Both flags `1` | Shared REST/LLM API on 8080, MCP on 8081 |

With images enabled, a gateway forwards LLM endpoints, including SSE, to the
internal loopback llama-server port (`BONSAI_IMAGE_LLM_PORT=8082`). MCP calls the
same image REST service; it does not load a second model. Image requests serialize
across both interfaces. LLM weights, caches and recurrent state remain on CUDA0;
the LLM's BF16 vision projector remains on CPU. Combined mode requires room for
both working sets; the image-only memory figures below are not their total.

## Models and generated files

`./download_models.sh` can prefetch all required artifacts before container
startup. Use `BONSAI_IMAGE_LLM_ENABLED=0 ./download_models.sh` to prefetch only
image files. It shares the runtime manifest, selected encoder and flat filenames.

`run.sh` mounts `BONSAI_MODEL_DIR` at `/models`. The examples select `./models`;
this is also the default when the setting is omitted. Image model weights, tokenizers, configurations and licenses use unique
flat `Bonsai-Image-4B-…` filenames directly in the model cache. Actual CUDA access
is checked before downloads. Missing artifacts are downloaded from pinned
revisions with resumable transfers, owned directory locks and SHA256 checks.
Verified older nested image-model files are reused through hard links.

Generated images and generation metadata belong in `/outputs`, mounted from
`./outputs` in the caller's directory. They do not belong in `/models`.

Set persistence and host/container directories using the
[image-service configuration reference](configuration.md#image-service-variables).
REST base64 responses do not save generated files by default. MCP always saves
only a temporary download, deleted within 15 minutes.

REST URL responses always save the image and metadata needed for retrieval.
Those REST files have no automatic expiration. The two example scripts explicitly save images received
from the API, even when service-side persistence is disabled. Their raw request/
response files accompany those images under their output run directory; benchmark
summary reports default to `results/`.

## Generate through REST

```bash
curl --fail http://127.0.0.1:8080/v1/images/generations \
  -H 'Content-Type: application/json' \
  -d '{"model":"bonsai-image-4b","prompt":"A red fox in a snowy forest","size":"1024x1024","n":1}'
```

Responses contain `created`, `data[].b64_json` containing image bytes encoded as
base64, and a `bonsai[]` extension with actual per-image timing, memory and
checksum metadata. `GET /v1/models` lists `bonsai-image-4b`, alongside the LLM
when enabled. No equivalent OpenAI token-usage values are fabricated.

| Request field | Behavior |
| --- | --- |
| `prompt` | Required string, 1–8000 characters, not whitespace-only |
| `model` | Accepts aliases such as `gpt-image-1`; always runs pinned ternary Bonsai |
| `size` | `auto` or omitted uses env defaults; otherwise `WIDTHxHEIGHT`, multiples of 32 in 256–2048 |
| `n` | 1–10 images, generated sequentially; default 1 |
| `output_format` | `png` (default), `jpeg`, or lossless `webp`; REST converts the model PNG |
| `response_format` | `b64_json` default or `url` |
| `steps` | Local extension, 1–8; default 4 |
| `seed` | Local extension, uint32; default 42; increments per batch image with wraparound |

Unsupported controls such as `quality`, `style`, `background`,
`output_compression`, `moderation`, `user`, and `stream` are ignored. Output is
PNG by default, with configured conditioning and guidance 1.0. This endpoint returns
final JSON; image edits, partial-image streaming and the Responses API image tool
are not implemented. LLM API requests are forwarded to llama-server unchanged.
Validation failures use an OpenAI-style JSON `error` object.

For a URL response, set `"response_format":"url"`. Retrieve the returned URL on
the same public API origin: `/v1/images/<id>.<output_format>`. This works with custom host
ports as well. OpenAI Python SDK 2.29.0 was tested against the local endpoint
using a placeholder API key; no OpenAI-hosted model is contacted.

## Generate through MCP

Configure Streamable HTTP at `http://127.0.0.1:8081/mcp`. The tools are
`image_status` and `generate_image`:

```bash
curl --fail http://127.0.0.1:8081/mcp \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"generate_image","arguments":{"prompt":"A red fox in a snowy forest","width":512,"height":512,"steps":4,"seed":42}}}'
```

MCP returns a compact structured result containing `id`, `url`, `expires_at`,
format, size and checksum. It never embeds image bytes or base64 in the tool
result. **Download the image immediately** to your own storage: downloads expire
within 15 minutes, and the server deletes the temporary image files and in-memory
tracking metadata even with `BONSAI_IMAGE_SAVE_OUTPUTS=1`. Image bytes are not
cached in MCP memory; the in-memory index holds only file names and deadlines.
A background sweeper
runs without further requests. Expired URLs return 404; downloads use
`Cache-Control: no-store`. Restarting the MCP invalidates outstanding links and
removes orphaned temporary files. Other REST output files are unaffected.

Download URLs use the MCP request's host, scheme and port (including IPv6), under
`/images/{id}.{format}`. A client UI may download/render them separately; only
explicit visual inspection should add the image to the agent's model context.
Client-owned downloads are outside the server's retention policy. Deletion
releases application references and unlinks files; it is not secure erasure of
storage media or client/network caches.

Its width, height,
steps and seed arguments are translated into the shared REST request. REST and
MCP with the same settings produce identical comparison images.

## Run the two example scripts

With the service already running:

```bash
./simple_image_request.sh --size 1024x1024 --prompt 'A red fox in snow'
./simple_image_benchmark.sh
```

Both accept `--base-url` and `--output-dir`:

```bash
BONSAI_BASE_URL=http://127.0.0.1:18080/v1 \
./simple_image_request.sh --n 2 --output-dir ./outputs/manual

./simple_image_benchmark.sh --base-url http://127.0.0.1:18080 \
  --result results/image-benchmark.json
```

Use `--help` for the options. `BONSAI_IMAGE_SEED`, `BONSAI_IMAGE_STEPS`,
`BONSAI_IMAGE_HOST_OUTPUT_DIR` and `BONSAI_IMAGE_REQUEST_TIMEOUT` configure the
clients. `BONSAI_IMAGE_BENCHMARK_RESULT` overrides the benchmark report path.
The benchmark uses fixed performance prompts at 512 and 1024 square: two
excluded warmups per resolution, three timed requests per resolution, and four
complex 512-square quality renders. It reports min/median/max request times,
CUDA allocated/reserved peaks, process RSS and image checksums. Missing memory
counters remain null. Quality renders require manual inspection; no automatic
quality score is invented. This script is API-only; use the identified evidence
workflow in [validation](validation.md#image-generation-and-shared-api-validation)
when a container-bound acceptance report is required.

## Selected defaults and measured limits

The default staged/native engine is `BONSAI_IMAGE_ENGINE=host-cache-hidden`:
the full BF16 VAE remains on CUDA0, while the native text encoder and ternary
transformer alternate between CUDA0 and their prepared system-RAM weights.
After decoding, temporary tensors are released and the text encoder is loaded
again before the response is returned. The next request reuses that GPU-resident
encoder without another weight transfer. Idle GPU memory is consequently higher
than in the earlier fully staged implementation. The encoder supplies hidden
states without unused vocabulary logits. Defaults remain 512 square, four steps, guidance 1.0,
seed 42 and 512 conditioning tokens. `reference-v1` preserves the frozen staged
reference; the experimental small CPU encoder remains optional and has lower
measured prompt compliance. The [configuration reference](configuration.md#image-service-variables)
lists all image settings.

`BONSAI_IMAGE_ENCODER=small-cpu` runs Qwen3-0.6B and its adapter on CPU to
reduce VRAM requirements, at the cost of prompt adherence and image quality.
Leave `BONSAI_IMAGE_ENGINE` unset to select its `reference-v1` engine. This
experimental path does not support reference images: REST rejects them with
HTTP 400 and an OpenAI-style `invalid_request_error`; MCP passes the REST
message through as a tool error. Use the default native engine for references.

The [current residency comparison](research/image-performance.md#persistent-vae-and-next-request-encoder-2026-10-23)
measured an 8.39 s warm REST median at 1024 square, a 3.19 GB
reserved CUDA peak and about 3.05 GB reserved while idle. All ten comparison
PNGs were byte-identical. Encoder prefetch is included in response latency.
For queued 1024-square work, three images took 24.90 s instead of 25.71 s
(median of three queues after two excluded warmups), about 3.3% higher throughput.

Earlier fully staged measurements on the tested RTX 5070 Ti Laptop GPU under
WSL2 (before persistent VAE/encoder prefetch):

| Shape | Warm REST median | Allocated / reserved CUDA peak |
| --- | ---: | --- |
| 512 square | 3.65 s | 2.98 / 3.01 GB |
| 1024 square | 8.39 s | 2.98 / 3.01 GB |

Cold preparation/warmups reached 3.43 GB reserved; process RAM reached about
7.25 GB RSS, including 4.53 GB of reusable component storage. All ten timed/
quality comparison PNGs were byte-identical to the accepted reference. The
four complex 512-square scenes retain their earlier manual score of 33/40.

GB means decimal GB. These are image-process allocator/RSS measurements, not
whole-device or whole-container totals. Driver/context allocations are not
fully captured by the CUDA allocator counters. Windows/desktop/other-app memory
is separate from the application's budget; a sampled idle GPU total is not a
measurement of the OS alone. No physical 4 GB card was available for testing.
Combined native image/LLM inference was tested at 512 LLM context tokens and
batch/ubatch 64; proxy LLM QA passed at 16k/8k and LLM-only startup at its normal
32,000 tokens. Combined image generation at 32k has not been established on this
host. Detailed identities and separate REST/MCP timing series are retained in
[the performance report](research/image-performance.md).

## Tested resolution and aspect-ratio presets

The [complete format screen](research/image-formats.md) covers the previously
proposed 256–1024-pixel preset table. All 22 new formats and three refreshed
controls generated successfully: 225 images with two excluded warmups at each
exact shape, three timed requests and four complex quality cases. Four rectangle
sizes explicitly demonstrated upstream were excluded from the new screen.

| Candidate | Warm median | Fixed-seed checks | Qualification |
| --- | ---: | ---: | --- |
| 384×384 | 3.02 s | 35/40 | Small preview; count errors remain |
| 768×768 | 5.54 s | 35/40 | Square detail/time compromise; no general optimum established |
| 384×512 | 3.29 s | 36/40 | Compact portrait; duplicated cylinder/food errors remain |
| 1024×512 | 5.02 s | 35/40 | Wide scenes; breakfast/umbrella failures remain |
| 576×1024 | 5.47 s | 35/40 | Tall people scenes; shop title was incorrect |

All 100 complex images were inspected, using the same 40 predeclared criteria
per shape. 288×512 lost the blue sphere/fused colors and scored 24/40. Larger
sizes did not monotonically improve compliance; 576×768 produced a detached cat
head and floating umbrella. Scores are not aesthetic/statistical rankings.
Use the full table and observations before choosing a preset for a particular
scene. Do not change the service default based only on this small seed set.

The screen's maximum allocated/reserved CUDA values were approximately
2.984/3.035 GB; maximum sampled image-process RSS was 7.307 GB. This reused the
prepared-weight service and does not replace the earlier cold 3.43 GB reserved
measurement. Retained CUDA tensor allocation returned to exactly 9,571,328 bytes
after every request. Driver/context/background memory remain separate.

A [small 2:3/3:2 follow-up](research/image-formats.md#supplement-320x480-and-480x320)
also verified **320×480** and **480×320**: all 18 images succeeded with two
excluded warmups per shape, 3.12 s warm medians, 3.007 GB reserved CUDA peak and
7.307 GB process RSS. The eight complex images were inspected: 33/40 (one
uncertain basket check) and 34/40. Both are useful previews; small output size
saves little VRAM because the native encoder determines the peak. The same
fixed-seed and process-memory limitations apply.

### Seed sensitivity of 512×1024

The original 30/40 result did not establish a resolution defect. A
[matched-seed follow-up](research/image-formats.md#follow-up-seed-sensitivity-at-512x1024)
replayed the original images exactly and tested five additional seed sets on
512×1024, 448×896 and 576×1024: all 87 generations succeeded. New-set means were
31.8/40, 29.0/40 and 31.6/40 respectively, using 20 new quality images per size.
The original 30/40 was a weaker selected draw; the original wider-control 35/40
was favorable. The data do not justify excluding 512×1024. Text/count/placement
errors remain real across sizes. This is evidence about four fixed motifs,
not a general quality guarantee or a formally established outlier.

## Recommended output resolutions

These presets are recommended for REST (`size`) and MCP (`width`, `height`).
The same dimensions apply to PNG, JPEG and WebP. Quality still depends on the
prompt and seed; the measured comparisons remain in [the format study](research/image-formats.md).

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

## REST capability discovery and MCP schema

`GET /v1/images/status` returns runtime settings and memory diagnostics alongside
`capabilities`. Clients can discover `output_formats` (`png`, `jpeg`, `webp`),
`recommended_sizes` (all 16 presets above), `default_output_format`,
`response_formats`, `dimension_limits`, `encoding` and `ignored_fields`.
Recommendations do not restrict other valid dimensions or promise the measured
memory budget for sizes above 1024. Configured width/height, steps and seed are
reported separately at the top level; these apply when request values are omitted.

MCP `tools/list` describes `generate_image` with required `prompt`, optional
`width`, `height`, `steps`, `seed`, and `output_format`. Its `output_format` schema
has the enum `png`, `jpeg`, `webp` and defaults to PNG. Omitted numeric parameters
use the server's environment configuration. `image_status` forwards the same
REST status response, including capabilities. Generation returns one MCP image
block with `image/png`, `image/jpeg` or `image/webp`, followed by a JSON text block
containing that image's metadata. MCP does not own another CUDA runtime.

REST generation responses have the following structure (image bytes abbreviated):

```json
{
  "created": 1792756800,
  "output_format": "webp",
  "size": "768x1024",
  "data": [{"b64_json": "<base64-encoded WebP>"}],
  "bonsai": [{
    "id": "<image-id>",
    "success": true,
    "output": null,
    "sha256": "<delivered-file-sha256>",
    "source_png_sha256": "<model-png-sha256>",
    "output_format": "webp",
    "media_type": "image/webp",
    "seconds": 0.0,
    "conversion_seconds": 0.0
  }]
}
```

This is a structural example, not a measurement. Metadata also includes actual
model settings, per-stage timing, CUDA counters and process RAM counters.
`seconds` measures model generation, `conversion_seconds` measures CPU encoding
and output hashing; neither includes HTTP transfer. Pixel statistics describe
the source PNG. With `response_format: "url"`, each data item contains `url`
instead of `b64_json`, and `output` names its saved file in `/outputs`.
Malformed input returns HTTP 400 with `error.message`, `error.type`, `error.param`
and `error.code`; inference/conversion failures return HTTP 500. Image requests
are serialized across REST and MCP, including sequential `n` batches.

## Reference-image scope

The isolated ternary reference experiment completed 65 calls with one to four 512×512 reference inputs, three difficulty levels and three measured seeds after two warmups per configuration. One reference preserved identity reliably in easy/medium scenes; multiple distinct objects repeatedly lost markings or merged. Four references at 1024×1024 output took 16.47 seconds median, 3.414 GB warmed CUDA allocator reservation and 7.258 GB cumulative peak process RSS; allocator memory does not establish total process VRAM. The experimental preprocessing path now matches official Diffusers reference tokens and denoising bit-exactly. See [full corrected measurements and limitations](image-references.md). The subsequent integration exposes up to two references through REST `/v1/images/edits` and MCP; see the policy and usage below.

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
