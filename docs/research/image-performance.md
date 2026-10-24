# Native staged image baseline and performance optimization

[Research index](README.md) · [Current image API](../image-generation.md)

This report retains dated research and measurements. Earlier experiment settings
and API descriptions are historical; use the current guide for public behavior.

## Accepted reference: native-staged-v1

The user selected the native HQQ Qwen3-4B text encoder, staged execution and
full BF16 VAE decode as the new performance baseline on 2026-10-23. The
reference is frozen in `data/image/reference/staged_v1.py`; its exact runtime
SHA256, image/model identity, settings, ten PNG checksums and measured results
are retained in `data/research/image/native-staged-reference-v1.json`.
The old `BONSAI_IMAGE_PROFILE=baseline` remains the historical all-resident
control for compatibility; it is not the newly accepted performance baseline.

Reference warm medians: 8.257 s at 512 square and 12.939 s at 1024 square,
3.121 GB allocated / 3.173 GB reserved peak at both resolutions. Four diffusion
steps, guidance 1.0, 512 native conditioning tokens, no VAE tiling and a
3,500,000,000-byte CUDA allocator ceiling are fixed. All ten timing/complex-QA
images matched the original all-resident output byte-for-byte (33/40 manual
prompt-compliance checks). Startup and warmups are excluded from these timings
but remain subject to the memory ceiling.

## Bottleneck evidence before changes

Saved 1024-square reference phase timings put encoder preparation/encoding at
5.04–5.54 s, four-step denoising at 5.73–5.76 s, and full VAE decode at
0.48–0.52 s. Other request costs include transformer construction/loading,
cleanup, transfers, PNG serialization and HTTP. The encoder is reconstructed
and HQQ-to-GemLite patched for every request, despite immutable weights.
There is no prompt-embedding cache; repeated prompts must still be encoded.

## Primary-source research

- [Diffusers model/group offloading](https://huggingface.co/docs/diffusers/optimization/memory)
  describes keeping inactive components in CPU RAM and transferring them when
  needed. Group prefetching/streams may increase GPU and host memory; custom
  weight-dependent device casting can be incompatible. Whole-component reuse
  is the first candidate because the reference already enforces sequential
  residency and the deployed quantized modules need explicit handling.
- [PyTorch pinned-memory/nonblocking guide](https://docs.pytorch.org/tutorials/intermediate/pinmem_nonblock.html)
  explains synchronization and pinned host transfers. Pinning is not assumed
  to be faster: it consumes host memory and must be measured. No prefetch may
  overlap two large GPU components beyond the existing allocator ceiling.
- [GemLite](https://github.com/dropbox/gemlite) supports custom low-bit kernels.
  Inspection of the installed **0.5.1.post1** source shows `get_tensor_args()`
  reads W_q/scales/zeros on each forward, with a separate scalar `device` field.
  HQQ-packed layers register parameters, whereas the project's checkpoint
  loader assigns several packed tensors as plain attributes. Generic
  `Module.to()` alone therefore cannot guarantee complete offload.
- The installed HQQ 0.2.8.post1 `prepare_for_inference` performs multiple patch
  passes and GemLite packing. Repeating it for unchanged weights is avoidable.
- [Pinned Qwen3 implementation](https://github.com/huggingface/transformers/blob/v5.9.0/src/transformers/models/qwen3/modeling_qwen3.py)
  computes vocabulary logits in the CausalLM wrapper after producing hidden
  states. The image conditioner uses only intermediate hidden states 9/18/27.
  A hidden-state-only call can avoid unused logits without substituting the
  encoder. Tail-layer pruning and compiler fusion are higher-risk candidates;
  output identity must be demonstrated, not assumed.

## Evaluation order and constraints

1. Reuse fully prepared modules in host RAM. Preserve packed dtype/scales;
   transfer only the currently active component to CUDA0. Restore immutable
   CPU tensor references after use to avoid unnecessary GPU-to-CPU copies.
   Include plain GemLite tensor attributes and device metadata, not only the
   registered state dict. Account for increased process RAM.
2. Separately evaluate bypassing unused vocabulary logits using the same native
   encoder hidden states. No token-cap reduction, alternative encoder, fewer
   diffusion steps, prompt-output caching or VAE replacement is permitted.
3. Keep asynchronous prefetch, pinned-host storage, torch.compile/CUDA graphs,
   and tail pruning as later candidates unless the first changes are
   insufficient. Their extra memory, stable-address requirements or numerical
   changes could violate the selected reference contract.

Each candidate must use two excluded warmups per resolution, three timed
requests at 512/1024, and the same four complex 512-square quality cases.
Require every measured PNG to match native-staged-v1, preserve 4-step settings,
log startup plus generation allocated/reserved peaks, and keep the conservative
3500 MB allocator ceiling. Whole-device NVIDIA samples include the desktop;
allocator accounting alone is not proof on a physical 4 GB GPU. No such GPU is
available on this host. A paired fresh reference rerun is needed to separate
real improvements from changed thermals or host load.

## Results

The storage-alias-preserving implementation completed all 14 requests for each
candidate (four warmups, six timing images, four complex quality images).
Paired fresh-container results, four steps and identical prompts/seeds:

| Engine | 512 median s (range) | 1024 median s (range) | Warm peak allocated / reserved GB | Quality |
| --- | --- | --- | --- | --- |
| reference-v1 | 8.015 (7.991–8.264) | 12.356 (12.243–12.467) | 3.121 / 3.173 | 33/40 |
| host-cache | 3.677 (3.613–3.846) | 8.639 (8.604–8.688) | 3.121 / 3.165 | Identical comparison PNGs |
| host-cache-hidden, selected | 3.693 (3.497–3.973) | 8.600 (8.533–8.928) | 2.984 / 3.007 | Identical comparison PNGs |

The selected engine reduces median request time by 53.9% at 512 square and
30.4% at 1024 versus the paired reference. The two cache variants have similar
time within this small sample; hidden-only is selected for its lower memory.
All ten selected timing/quality PNGs match both the fresh reference and original
accepted outputs byte-for-byte. The previous four-image manual rubric therefore
applies unchanged (33/40); this is verified identity, not a new independent
visual rating or proof for every possible prompt.

Including startup and warmups, selected allocated/reserved peaks were
3.141/3.431 GB. Selected maximum reported RSS was approximately 7.25 GB, including
4.530 GB of reusable component storage. Warm reference RSS was about 2.72 GB;
its lifetime RSS high-water mark was higher during component construction.
The optimization exchanges system RAM for repeated HQQ preparation time.
All 14 selected requests succeeded; after every request CUDA allocated memory
returned to exactly 9,571,328 bytes. Four actual-CUDA storage/view/rollback tests
also passed. This finite sequence is not a long-duration stress guarantee.

Raw paired evidence: `results/image-native-optimization-alias-20261023/`.
The first failed alias-duplicating attempt below remains excluded. The selected
configuration becomes the default only for staged/native; legacy all-resident
and the small encoder keep reference-v1. The frozen reference is unchanged.

### Rejected first cache attempt: alias duplication

The initial `host-cache` run completed its first 512-square warmup but failed
on the second with a 742 MiB allocation request beyond the 3500 MB allocator
cap. It is **not** a completed benchmark and supplies no accepted speed result.
Evidence: `results/image-native-optimization-20261023/host-cache/`.
The first offload retained 5.308 GB of host tensors: generic parameter moves had
materialized duplicate copies of storage shared by distinct Parameter objects
(the native tied embedding/vocabulary head). A same-Parameter-object toy test
was insufficient to detect that distinction.

The revised transfer groups by underlying storage, dtype and device, copies
each storage once, and reconstructs exact tensor views/offsets/strides. New real
CUDA tests cover distinct Parameter objects sharing storage, offset buffer
views, repeated round trips, and cleanup after failed activation. The allocator
limit is unchanged. The failed evidence is retained rather than counted.

### Whole-device memory accounting

With every owned image service stopped at 08:39 UTC, five NVIDIA samples each
reported 1898 MiB (1.85 GiB / 1.99 decimal GB) whole-device use. This is the
combined Windows/desktop/driver/other-app baseline, not isolated OS memory.
Task Manager totals of 4.7–4.8 GB cannot be assigned entirely to the model.
Whole-device-minus-idle remains only an incremental estimate; neither WSL's
missing per-process counters nor unit differences justify an exact OS split.
Raw samples: `results/image-no-model-gpu-baseline.json`.

## Shared REST/MCP architecture and compatibility

The selected engine is packaged in the regular container. Image weights remain
pinned downloads into the mounted model cache rather than image layers. One
ASGI process owns CUDA and exposes the image REST API plus a streaming LLM
proxy on public port 8080. The MCP process on its configurable port is only an
HTTP client of that service. When image generation is disabled the original
LLM-only exec path remains in use; no gateway or image Python process starts.
When enabled, llama-server listens on its own loopback-only port (8082 by
default) with the existing CUDA placement, MTP/cache and context defaults.

The [official OpenAI image generation guide](https://developers.openai.com/api/docs/guides/image-generation)
was fetched for the `POST /v1/images/generations`, `prompt`, `model`, `n`, `size`
and `data[].b64_json` contract. This is compatibility with the Image API request
shape, not an implementation of OpenAI's models or all image capabilities.

| Contract element | Local behavior |
| --- | --- |
| `prompt` | Required nonempty string, at most 8000 characters |
| `model` | Accepted/ignored alias; always the pinned ternary Bonsai model |
| `size` | `auto` uses env dimensions; otherwise multiples of 32 in 256–2048 |
| `n` | 1–10 sequential generations; no batched CUDA residency |
| `response_format` | PNG `b64_json` default; `url` stores and serves PNGs |
| `seed`, `steps` | Local extensions; uint32 seed and 1–8 steps |
| quality/style/background/output format/moderation/user/stream | Ignored; final JSON with PNG, configured native conditioning and guidance 1.0 |
| response | `created`, `data`, actual `size`/`output_format`, `bonsai` measured metadata |
| token usage | Omitted: there is no equivalent billable OpenAI token accounting |
| edits/partial-image streaming/Responses image tool | Not implemented; unknown image endpoints return an error |
| errors | JSON `error` object with message/type/param/code and appropriate HTTP status |

A single application lock spans all images in each REST request. MCP uses that
same REST handler, preventing duplicate model loads or parallel GPU stages.
Image work runs off the event loop; it retains the lock until worker completion,
including cancellation/cleanup. Validation occurs before GPU work. LLM traffic
streams request bodies and raw response chunks, preserves query strings, status,
end-to-end headers and compression, and strips hop-by-hop headers including
Connection-nominated fields. The upstream is fixed to loopback; request Host
headers cannot redirect it. Upstream connection/timeout failures return 502/504.
The proxy does not buffer an entire LLM response or fabricate backend counters.

Only model weights, tokenizers, configurations and licenses belong in `/models`.
Unique flat `Bonsai-Image-4B-…` names avoid collisions with GGUF files. A temporary
symlink view recreates upstream's directories. Existing verified nested files
are hard-linked into the flat cache without copying/redownloading weights.
Locks, resumable downloads and SHA256 verification remain driver-first.

Generated files and per-generation metadata belong in `/outputs`, mounted from
the caller's `./outputs`. `BONSAI_IMAGE_SAVE_OUTPUTS=0` leaves ordinary REST base64
responses in memory only. Explicit persistence or REST URL responses save atomically;
REST URL files have no automatic expiration. MCP now returns temporary download
links whose image files and tracking metadata expire within 15 minutes. The example request and benchmark
scripts save their received images/raw responses in their own output run folders.
Old locally generated `/models/image-output` files were moved to
`outputs/legacy-image-output-20261023`; model files were preserved.

## REST acceptance measurements

The new `simple_image_benchmark.sh` exercised the real container through REST:
two excluded warmups per shape, three timed requests per shape and four complex
512-square quality renders. All ten timed/quality outputs match the accepted
reference PNG checksums exactly.

| Shape | Warm median s | Min–max s | Allocated / reserved GB | Max reported current process RSS GB |
| --- | ---: | --- | --- | ---: |
| 512 square | 3.645 | 3.547–3.715 | 2.984 / 3.007 | 7.190 |
| 1024 square | 8.393 | 8.109–8.473 | 2.984 / 3.007 | 7.221 |

The same cold/warmup-inclusive reserved peak was 3.431 GB. RSS is the image REST
process, not the whole container, Windows or the LLM. CUDA peaks are allocator
counters; external CUDA context/driver allocations are not fully covered.
Whole-device/idle differences remain estimates of application impact on WSL.
No physical 4 GB GPU is available for a hardware acceptance run.

Raw REST report: `results/image-rest-final-benchmark.json`; generated images and
raw requests/responses: `outputs/image-benchmark-20261023T092113Z-ddfc5dbe/`.
Retained measurements and rubric: `data/research/image/native-cache-optimization-20261023.json`.

OpenAI Python SDK 2.29.0 compatibility checks passed against this container:
18 additional images, identical SDK/REST/MCP output, two-image public URL
retrieval with SHA256 validation, OpenAI-style validation exceptions, four
concurrent mixed REST/MCP calls, and ten sequential reuse requests. All stress
requests retained exactly 9,571,328 CUDA tensor bytes after completion; their
reserved peak stayed within the existing 3500 MB budget. This is a finite reuse
check, not a claim of indefinite stability. Evidence:
`outputs/image-sdk-mcp-live/report.json`.

Nine HTTP contract tests cover malformed/oversized bodies, dimensions/counts/
seeds/steps, ignored fields, batching/seed wraparound, URL/path protection,
explicit persistence, serialization/failure recovery, model listing, disabled
LLM behavior, upstream failures, exact compressed bytes and SSE forwarding.
Both public scripts are also exercised over real HTTP fixtures. Four real-CUDA
storage tests cover shared parameter storage, tensor views, repeated transfers
and rollback. A deliberately missing pinned NOTICE artifact was successfully
downloaded and SHA256-verified in an otherwise complete flat model cache,
without any LLM/model-weight download. Logs remain in `results/`.

The final identified MCP run on image
`53fb4a7c1cde392933f776cade6eb4f0b1644e6aa9d678b2711abf03e2074e0b`
passed all 14 renders and the checksum-bound warmup/quality audit. Its medians
were 3.693 s / 512 and 8.978 s / 1024; allocated/reserved peaks stayed
2.984/3.007 GB. This run includes MCP overhead and NVIDIA telemetry polling;
it is a separate sequence from the REST timing table, not a pooled estimate.
Every one of its ten timing/quality PNGs matches the original accepted images.
Evidence: `outputs/image-final-identified/`, including retained runtime sources,
container/image identities, raw RPCs, telemetry and the carried-forward rubric.

Shared-port LLM QA passed through the gateway at 16,384 tokens (actual ~15k-token
recall, chat, two BF16 CPU-vision fixtures, three sandboxed coding tasks and the
existing image request) plus the explicitly related 8,192-token properties run.
The identified audit passed:
`results/runs/20261023T093455Z-216706/`.

Combined functional tests also passed with both models loaded: LLM JSON, real
512/1024 PNG generation and OpenAI SDK SSE afterward. A second run additionally
submitted an LLM request while a 1024 image was being generated; the LLM reply
arrived before the image completed, verifying the gateway remained responsive.
On this 12 GB WSL GPU these combined image tests deliberately used **512 LLM
context tokens and batch/ubatch 64** for joint headroom. They are not 32k combined
capacity tests. No default was reduced or automatic CPU offload introduced.
Evidence: `outputs/image-combined-qa/report.json` and
`outputs/image-combined-concurrent-qa/report.json` with command line/container
identity under `results/image-combined-*`.

A separate LLM-only smoke run verified the direct PID-1 llama-server path,
public 8080 listener, **32,000-token default**, CUDA0-only placement, medium
reasoning and a normally completed correct answer. Offline regressions and the
real-driver dependency/pre-download failure checks passed for the final runtime.
The shared gateway still requires enough GPU/RAM for both working sets;
image-only memory results must not be read as the combined LLM-plus-image total.

## Persistent VAE and next-request encoder (2026-10-23)

The default native host-cache runtime now keeps the complete BF16 VAE on CUDA0
once first used for decoding. Encoder and transformer remain mutually exclusive.
After denoising, the transformer returns to its prepared host weights; after VAE
decode, temporary tensors are released and the encoder is loaded again before
returning the response. Idle residency is VAE plus encoder. This changes residency,
not weights, prompts, steps or image arithmetic. Reference encoding reuses the same
resident VAE. Errors release active large components before the next request.

An initial attempt loaded the VAE before first encoder autotuning and exceeded
the existing 3500 MB allocator limit. Loading it first at decode avoids that
cold-start failure. The corrected final image completed all benchmark requests.
The application target remains **4 GB total VRAM**; 3500 MB is an internal
allocator allowance, not a replacement for that requirement.

Warmed, image-only REST measurements on the same RTX 5070 Ti Laptop / WSL2 host,
four steps, identical prompts/seeds, two excluded warmups per configuration
followed by three measured requests. The requested performance focus is now
1024 × 1024; previously collected 512 timings remain only in the raw archive:

| Resolution | Previous REST median (range) | Resident VAE REST median (range) | Previous / new CUDA reserved peak | Previous / new process RSS maximum |
| --- | --- | --- | --- | --- |
| 1024 × 1024 | 8.24 s (8.03–8.36) | 8.39 s (7.97–8.59) | 3.01 / 3.19 GB | 7.22 / 7.03 GB |

These single-request medians do **not** establish a speed improvement. Encoder
prefetch is included in the previous request's measured time, not hidden outside
the benchmark. Moving the encoder transfer alone does not reduce queue work;
removing VAE transfers can reduce it. The ranges overlap.

The new allocated peak is 3.16 GB; excluded cold preparation reached 3.43 GB
reserved. At idle, allocated/reserved CUDA storage is 3.03/3.05 GB, compared with
0.010/0.025 GB previously. Prepared host storage drops from 4.53 to 4.36 GB,
because the resident VAE no longer needs a host snapshot.

Whole-device sampling observed a maximum of 5833 MiB, against 2360 MiB idle
both before and after the image-only run: an estimated application increment of
3.64 GB including allocations outside PyTorch. This is sampled device-level
subtraction, not a process counter or proof on a physical 4 GB card. The WSL
NVML process query returned no usable process memory counters. Initial preparation
was not continuously sampled. Later combined LLM checks are separate and do not
belong to this image-only memory series.

All six measured PNGs and all four separate complex 512 quality PNGs match the
previous variant byte for byte. Actual quality scenes were inspected: object
relations and clothing remain consistent; existing lettering and scoped-counting
errors remain. The existing 33/40 baseline is unchanged; no automated score is
invented. Checksums bind the observations to the actual rendered files.

Evidence: `results/resident-before.json`, `results/resident-after.json`, their
container/server records, raw requests/responses/PNGs under
`outputs/resident-before/` and `outputs/resident-after-final/`, and the retained
summary `data/research/image/resident-vae-prefetch-20261023.json`.

### Queued 1024 × 1024 requests

A separate matched queue experiment used two excluded warmups per variant,
then three batches of three simultaneously submitted REST requests. The existing
single-worker lock serialized image computation. Prompt, seed and four-step
settings matched; total queue time includes encoder prefetch, PNG encoding and
responses. Both queue variants ran without additional GPU telemetry polling.

| 1024 × 1024 measurement | Previous fully staged | Persistent VAE + prefetched encoder |
| --- | ---: | ---: |
| Three-image queue median | 25.71 s | 24.90 s |
| Queue range, three repetitions | 25.53–25.79 s | 24.84–25.34 s |
| Throughput from median queue | 7.00 images/min | 7.23 images/min |

Observed queue time decreased 3.15%; throughput increased 3.25%. This modest
advantage is specific to this host and sample, not a guarantee for other
workloads. All nine 1024 outputs per variant matched their counterpart exactly.
Quality checks remain separate 512-square renders; no further 512 timing runs
were performed after the user's resolution-focus change.

Queue evidence: `results/resident-queue-{before,after}.json`, frozen
`results/resident-queue-benchmark.py`, runtime inventories, container logs and raw
request/response/PNG files under `outputs/resident-queue-{before,after}/`.

## Concurrent LLM/image VRAM measurement, 2026-10-23

The current image was tested with both services enabled, a 32,000-token LLM
context, default CUDA0 weights/MTP and q8 K/V caches, CPU vision projection,
and the native staged image engine with persistent VAE/encoder prefetch.
A full ten-turn text conversation and two 1024-square image warmups were excluded.
The measured ten-turn text benchmark then overlapped three sequential 1024-square
image requests (four steps, seed 42). Device telemetry was sampled approximately
every 0.14 s; raw UTC timestamps are retained.

| Measurement | Result |
| --- | ---: |
| Device-wide peak during actual image computation | 11,798 MiB / 11.52 GiB / 12.37 GB |
| Device-wide peak across the complete measured conversation | 11,821 MiB / 11.54 GiB / 12.40 GB |
| Background/device usage before / after the test container | 1,581 / 710 MiB |
| Estimated additional application peak using those baselines | 10.00–10.85 GiB / 10.74–11.65 GB |
| Image REST times, three warmed requests | 22.23 / 28.33 / 29.66 s |
| Image CUDA allocator reserved peak | 3,185,573,888 bytes / 3.19 GB |
| Text benchmark | 10/10 exchanges, 372.67 s, 20,352 cumulative API tokens |
| Successful images / CUDA OOM errors | 3/3 / 0 |

All three PNG checksums equal the existing fixed-prompt reference. The text
benchmark completed with medium thinking and normally completed answers.
Cumulative API usage exceeded the approximate 16k target; actual usage is
retained. The configured context was 32,000 tokens, but the largest individual
prompt was 1,254 tokens: this is not a full-32k-prompt stress test.

These are host-device readings on the tested RTX 5070 Ti Laptop under WSL2,
including background/driver/display usage. Per-process GPU memory was `N/A`.
The changing background baseline prevents an exact attribution to this container
or the OS. No shared-GPU-memory counter was captured, so successful execution
does not establish that all allocations remained in dedicated VRAM; driver
paging cannot be excluded. Only about 0.12–0.14 GiB of the reported usable capacity
remained near peak. This is evidence of successful operation on this host, not
a recommendation that a 12 GB device has comfortable headroom.

The previous image-only container was stopped during the experiment and restored
afterward. Retained summary and checksum inventory:
`data/research/image/combined-32k-vram-20261023.json`. Local evidence:
`results/combined-32k-20261023/` (identified image/container, arguments, model
hashes, raw API requests/responses, telemetry, logs and frozen runner), with
PNGs in `outputs/combined-32k-20261023/`.
