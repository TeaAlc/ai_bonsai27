# Validation and recorded measurements

[Back to README](../README.md). Run project commands from the repository root.

Run a fresh identified suite against its own containers on port 18080:

```bash
BONSAI_MODEL_DIR="$HOME/bonsai-models" ./tests/run-qa.sh
```

The suite starts a 16k server, checks the API, two vision fixtures, three coding
problems with 23 assertions, and the included unicorn image. It then starts the
same image with an 8k context and records `/props`. Containers are removed on
exit, and the model cache is retained. `BONSAI_PORT` can select another free port;
`BONSAI_IMAGE` can pin the image under test. `BONSAI_TEST_READY_SECONDS` bounds readiness waiting (default 600, allowed 1–3600 seconds), with per-health-call timeouts of at most three seconds. The API tests all use
`BONSAI_BASE_URL`. The 16k test requires a context of at least 16384 tokens.

Evidence is saved under `results/runs/<suite-id>/`, with image/container IDs,
source revision, model hashes, GPU capability/backend, context, timestamps,
responses, timings, and a checksum-bound server log. QA rejects empty summaries,
wrong answers, mismatched runs/images, and altered logs. To inspect a saved run:

```bash
python3 -B tests/qa.py results/runs/<suite-id>
```

For individual tests against an existing local Podman container, explicitly set
`BONSAI_TEST_CONTAINER`, `BONSAI_TEST_SUITE_ID`, `BONSAI_TEST_RUN_DIR`,
`BONSAI_BASE_URL`, and `BONSAI_CTX_SIZE`. Keep those settings shared across its
API/vision/coding tests. Passing saved-evidence QA does not prove a new live run.
Coding programs run in restricted containers without network access; a separate
harness must complete its assertions, and timed-out containers are removed.

Offline regression fixtures can be run with:

```bash
./tests/run-regressions.sh
./tests/test-runtime.sh             # real GPU dependency checks; needs Podman
python3 -B tests/test-coding-runner.py # real restricted-container failure checks
./tests/test-container-download.sh  # real PID 1 stop/lock cleanup; needs Podman
BONSAI_MODEL_DIR="$HOME/bonsai-models" ./tests/test-offline-start.sh
```

Python entry points disable bytecode caching. Use `python3 -B` for extra commands;
avoid `py_compile` and `compileall`. All local evidence remains excluded from Git.
## Image generation and shared API validation

Start an image-only or combined container as described in the
[image generation guide](image-generation.md). The two public REST clients are:

```bash
./simple_image_request.sh --size 1024x1024 --prompt 'A red fox in snow'
./simple_image_benchmark.sh --result results/image-rest-benchmark.json
```

The benchmark always runs two excluded warmups at each resolution, three timed
images at 512 square, three at 1024 square, and four complex 512-square quality
cases. Image files and raw requests/responses go under `./outputs`; the summary
report goes under `results/`. Timings stop before local output-file writes.
Reports include actual CUDA allocated/reserved peaks and image-process RSS;
missing counters remain null. The four quality renders need a manual checklist
review, rather than an automatic aesthetic score.

For checksum-bound container identity, raw MCP evidence and GPU telemetry:

```bash
python3 -B tests/benchmark-image.py http://127.0.0.1:8081/mcp \
  bonsai-image outputs/image-identified
python3 -B tests/audit-image.py --require-warm outputs/image-identified
# After adding a checksum-bound manual review:
python3 -B tests/audit-image.py --require-warm --require-quality outputs/image-identified
```

The destination must be new. The MCP path exercises the same REST runtime.
Do not edit benchmark scripts or their imports while a run is active. An audit
of saved files is not a new inference run. Comparing image hashes can establish
that a previous visual review applies unchanged; it is not a new independent
quality rating.

`tests/test-image-api.py` covers validation, persistence, batching, concurrency,
failure recovery, upstream errors, SSE, headers and compressed response bytes.
It requires the bundled HTTP dependencies; run it with container Python:

```bash
podman run --rm --pull=never -v "$PWD:/project:ro" \
  --entrypoint /opt/bonsai/image-env/bin/python \
  "${BONSAI_IMAGE:-localhost/bonsai2-27b:latest}" \
  -B /project/tests/test-image-api.py
```

The test uses a fake image runtime and needs no GPU. Offline regressions also
include `tests/test-image-clients.py`, which exercises both public scripts over
real local HTTP fixtures. `tests/test-image-residency.py` requires the bundled
Torch and real CUDA access to test packed/plain tensors, shared storage, views,
repeat transfers and activation rollback. Run it with the same GPU device and
read-only driver mounts as the project's container on the selected host.
Optional live SDK tests are `tests/test-image-live.py` and
`tests/test-image-combined.py`; their `--help` lists endpoint/evidence arguments.
They require OpenAI Python SDK 2.29.0 in a separate QA environment.

To exercise LLM API, vision and coding through the shared gateway:

```bash
BONSAI_MODEL_DIR="$PWD/models" \
BONSAI_IMAGE_ENABLED=1 BONSAI_IMAGE_LLM_ENABLED=1 \
BONSAI_PORT=18086 BONSAI_IMAGE_MCP_PORT=18087 ./tests/run-qa.sh
```

This suite checks LLM behavior through the proxy, not image-generation capacity
at those contexts. It still creates its own 16k and 8k containers.

Recorded acceptance on October 23, 2026 passed nine HTTP contract tests, four
real-CUDA residency tests, both script fixtures, automatic download of a missing
pinned artifact, an identified 14-image warmed MCP run, and a separate 14-image
REST run. Eighteen additional SDK/MCP images covered URLs, mixed concurrency and
repeat reuse. All ten timing/quality comparison images matched the accepted
reference byte-for-byte; the carried-forward manual score is 33/40.

The shared gateway passed identified LLM/vision/coding QA at 16k/8k in
`results/runs/20261023T093455Z-216706/`. Native image/LLM JSON and SSE generation,
including a simultaneous LLM reply during a 1024 image, passed at 512 LLM context
tokens and batch/ubatch 64. LLM-only startup separately retained 32,000 tokens
and medium reasoning. These tests do not establish 32k combined image capacity.
The final committed runtime's 1024-square smoke output also matched its baseline.
See [measured evidence and memory scope](research/image-performance.md).

## Historical WSL2 measurements

These recorded runs are separate from the current Ada comparison in
[RECHERCHE.md](../RECHERCHE.md). They are not fresh measurements of the current image.

The following performance figures were recorded before the original hardening work:

On **WSL2 with an RTX 5070 Ti Laptop GPU (12 GB)**, the 16k API test, both vision function tests, and all 23 coding assertions passed. The saved QA audit reported **14/14 checks passed**. A 15,009-token prompt was processed at **629 prompt tokens/s**. Three coding generations measured **60.5, 57.8, and 54.8 generated tokens/s**. These are individual measurements on this notebook, not guaranteed throughput elsewhere. MTP `n_max=2` was active; it is not necessarily the fastest setting for every prompt.

A separate vision quality check (`results/vision/quality-check.json`) sent a synthetic image (`results/vision/quality-check.png`) through `/v1/chat/completions`. The model correctly described a red square at the upper left and a blue circle at the lower right. This verifies a simple image request, not general photo understanding or OCR. These historical artifacts are local evidence, excluded from Git, and may not exist in another checkout.

The recorded server log showed **66/66 language-model layers on CUDA0**, a 5,995.31 MiB CUDA0 model buffer, `q8_0` K/V caches for main and draft contexts, Flash Attention, and `CLIP using CPU backend` for vision. A later GPU snapshot showed **9,078 of 12,227 MiB** in use, including other processes; it is not an isolated model-only VRAM measurement.

A new development-image run on **2026-09-30** passed **18/18 identified QA
checks**, both vision shapes, the unicorn description, and all 23 coding
assertions. It processed 15,009 prompt tokens at **696.1 prompt tokens/s**;
the coding responses measured **61.4, 68.6, and 59.4 generated tokens/s**.
MTP counters were **68/72, 76/88, and 66/78 accepted/drafted tokens** for those
coding requests. Detailed logs verified GPU allocation, main/draft Flash
Attention and q8 caches, and CPU vision. Evidence:
`results/runs/20260930T152810Z-495703/`, image
`ce3dda017fddc4c8e421bb698873c060aa1da4038bee96bdcfb4283975c591e2`
(marked dirty during development). These observations are separate from the
older measurements above and from a later clean release verification.

The final **clean 1.4.0 release image** also passed **18/18 QA checks**, all 23
coding assertions, vision and the unicorn image, 16k/8k context verification,
both backend dependency checks, download stop/read-only-cache tests, and a
warm-cache OpenAI request with networking disabled. Its source is
`de4b8edccb4940c9d005f89a77ae199fa142c5a8`, with local release tag `v1.4.0`;
image ID `f39b06302ab6b70df04157cc8729a121eb4adf31f0dec52af31701b376f81c6b`.
Evidence: `results/runs/20260930T154315Z-510298/`. It measured **703.9 prompt
tokens/s** on 15,009 tokens and **67.0, 66.9, and 64.6 generated tokens/s** on the
three coding cases. The release workflow built both `1.4.0` and `latest` locally;
GHCR publication of this release remains a separate step. Subsequent documentation
commits do not change this built image's source identity or release tag.

## Current quality and speed checks

`python3 -B tests/test-quality.py` adds nine reasoning, instruction, JSON, and
tool-call probes. Use the same identified `BONSAI_TEST_*` settings as the other
API tests. Final performance verification uses `./simple_text_benchmark.sh`:
thinking is always enabled at explicit `medium` effort, with a 4096-token
completion cap. Missing reasoning or truncated answers fail validation. The
approximate 16k cumulative usage target may be exceeded by complete reasoning;
that deviation is recorded and warned about, rather than classified as failed
inference. Functional QA probes retain their own task-specific settings.

Repeated performance runs use `tests/benchmark-backends.sh`, with a 600-second
deadline per conversation and interval-filtered GPU memory summaries beside
the timestamped telemetry. Report total VRAM usage as a global measurement,
not a container allocation. All architectures default to MTP=2; alternative
draft strategies remain explicit experiments. Image, run.sh, and benchmark
defaults use exactly 32,000 context tokens; the owned long-context QA suite
still explicitly tests 16k/8k windows. Thinking-token totals prefer actual API
counters, with clearly labeled server-retokenization estimates as a fallback. Historical benchmarks with
thinking disabled are labeled and do not represent the current policy.
The October 1–2 Ada experiments and paired comparisons against the original
GHCR image are documented in [RECHERCHE.md](../RECHERCHE.md). Small regression
probes do not establish general model quality.

## Local integration verification — 2026-10-02

After importing the eight commits through `b875b68` from the supplied local
checkout, a fresh standard development image passed the complete offline
regression runner, syntax checks, real CUDA dependency/failure checks, and
18/18 identified API QA checks on the RTX 5070 Ti Laptop WSL2 host. Both vision
fixtures, all 23 coding assertions, the unicorn image request, and 16k/8k
context checks passed. The run used local image `1.5.0`, marked dirty during
integration; it is not a published release. Evidence:
`results/runs/20261002T143103Z-1520949/`. See the integration section in
[RECHERCHE.md](../RECHERCHE.md) for the image identity and measured throughput.
The supplied optional Ada runtime was inventory/provenance-verified locally;
its imported native-Linux performance results are separate host measurements.

## Portable benchmark evidence

`simple_text_benchmark.sh` delegates to `tests/text_benchmark.py` and produces
an API-only report. `tests/benchmark-backends.sh` starts owned fresh containers
and produces identified evidence under `run-<n>/`. Run
`python3 -B tests/benchmark_evidence.py audit PATH/run-1` to verify checksums,
identity, actual medium-reasoning requests, usage/cache/thinking totals,
decode throughput, interval VRAM, and separate quality probes. A partial or
failed index is diagnostic evidence and cannot satisfy acceptance.

GPU telemetry is acquired with TZ=UTC, recorded in telemetry.json, and scoped
to the conversation's measured interval. Memory includes the desktop and other
processes; one-second samples can miss brief peaks. Retained older CSV data
requires an explicit timezone argument to summarize-gpu-memory.py. Ambiguous
DST wall timestamps and missing counters are skipped rather than guessed.

The benchmark harness uses tests/benchmark-worker.sh to supervise its owned
timeout process group. A parent INT/TERM is forwarded immediately to the client;
cleanup stops the worker and monitor, removes only the owned container, and
finalizes a cancelled/partial index without replacing the primary exit status.
Direct-parent signal fixtures and a real container cancellation check cover the
nested-timeout escape discovered during cleanup acceptance.

## Per-format image screening

`tests/benchmark-image-formats.py` tests the fixed preset plan with independent
warmups for every exact width/height pair, including rectangles of equal width
and different heights. It records deployed source and container/image identity,
raw REST requests/responses, dimensions/checksums, memory and GPU telemetry.
Use a new directory under `outputs/` and an image-only container:

```bash
python3 -B tests/benchmark-image-formats.py \
  --container bonsai-image-ready-20261023 \
  --output-dir "$PWD/outputs/image-formats-new-run"
python3 -B tests/audit-image-formats.py outputs/image-formats-new-run
```

The new format audit checks identity, the full plan/order, preceding successful
shape warmups, raw PNG dimensions/hashes, metadata and recomputed timing/memory
summaries. `--require-quality` additionally requires the checksum-bound manual
40-criterion-per-shape review; it does not create or reuse a score automatically.
`tests/test-image-formats.py` exercises invalid warmup evidence and is included
in offline regressions. Do not edit scripts/imports during measured runs.

The October 23 format screen passed all 225 generations over 25 shapes and the
bound visual audit of 100 complex images. The scope was 22 new formats plus
three refreshed controls; four explicitly documented rectangles were excluded.
The [full report](research/image-formats.md) includes all timing ranges,
VRAM/RAM values and visual observations, plus the limits of fixed-seed scores.


For resolution/seed follow-ups, a fixed plan can set `quality_seed_offsets`.
Offset zero preserves the original per-case seeds; additional offsets generate
matched new sets. The seed-study plan uses six sets, 24 quality images per shape
and 87 total requests across three shapes. Original selected results are excluded
from new-seed means. The auditor derives expected request/review counts from the
plan while retaining exact-shape warmup and raw-evidence checks. The
[512×1024 follow-up](research/image-formats.md#follow-up-seed-sensitivity-at-512x1024)
records label-hidden review, original byte replay and the limits of conditional
paired bootstrap intervals.

## PNG, JPEG and WebP validation

`tests/test-image-api.py` uses the bundled HTTP/Pillow environment to check
format validation before inference, base64 and URL responses, MIME types,
filename suffixes, output/source checksums, explicit persistence and MCP-to-REST
format forwarding. RGBA and palette PNG fixtures include fully transparent and
partially transparent pixels: lossless WebP must reproduce their RGBA bytes
exactly. JPEG must decode as RGB with white behind transparent pixels. Existing
serialization, failure recovery and LLM proxy contracts are checked in the same
focused test.

Against an already running image service, run the real codec comparison with
Pillow available (the bundled container Python includes it):

```bash
python3 -B tests/test-image-codecs-live.py --output-dir outputs/image-codecs
```

It excludes two warmups at each of 512×512 and 1024×1024, generates all three
formats through REST and MCP, checks byte identity across both interfaces,
checks lossless WebP pixels against PNG, and retrieves all three URL formats.
The JSON report records source/output checksums, encoding time, memory counters,
file sizes and JPEG PSNR. PNG remains the default for existing benchmarks;
conversion does not change inference settings. The public request and benchmark
scripts also accept `--output-format png|jpeg|webp`.

### Image capability and reference checks (2026-10-23)

The bundled-Python image API suite checks REST capability discovery and the MCP
`output_format` enum alongside conversion and delegation. Live checks covered
PNG/JPEG/WebP with the official OpenAI Python SDK, shared LLM JSON/streaming and
image requests, plus real-CUDA image residency. Generation request/response
fields remain compatible with the existing OpenAI image-generation contract;
capability discovery is an additive project endpoint.

`tests/experiment-image-references.py --output-dir /outputs/<run>` is an isolated
GPU experiment, not a service test. Run it with the bundled container Python,
flat model cache mounted at `/models`, image-only settings and no concurrent
owned model service. It generates four 512×512 reference inputs, then runs two
excluded warmups and three measurements for each of zero through four inputs,
a reversed-order control and four-input 1024×1024 output. Do not edit the harness
or its imports while running it. Review actual PNGs against the retained plan;
the resulting scores are manual prompt-compliance observations, not automated
quality measurements. See the [recorded results](research/image-formats.md#reference-image-experiment-2026-10-23).

The expanded `tests/experiment-image-reference-matrix.py` protocol takes
`--plan`, `--sources` and `--output-dir`. Use the retained
`data/research/image/reference-matrix-plan-20261023.json` and the four initial
source PNGs. It runs twelve 512-square configurations plus a four-reference
1024-square check, with two excluded warmups and three **different measured
seeds** per configuration. Review all 39 measured outputs. The companion
`tests/experiment-image-reference-conformance.py` compares the staged reference
denoising loop against Diffusers' complete Klein pipeline with identical
precomputed embeddings/reference tokens and starting noise. It tests one and
four references; it does not independently validate VAE quality or establish
equivalence to the original unquantized model. See [reference research](image-references.md).


Public reference-edit validation must exercise `/v1/images/edits` using one and
two actual images through multipart and JSON data URLs, then repeat through
MCP `generate_image`. Confirm counts above two and invalid inputs fail before
CUDA execution, output codecs match their MIME types, text-only requests still
work after editing, and per-request reference hooks/tokens cannot leak to later
requests. `tests/test-image-api.py` includes CPU fixtures for decoding, resizing,
counts, invalid sources, unsupported masks and multipart field conversion.
The selected production reference path is `data/image/reference_runtime.py`;
`data/image/reference/staged_v1.py` remains frozen.

### Public reference-edit integration (2026-10-23)

The rebuilt image `d6977b7c3a7c` passed 13 REST fixture tests, the public
image-client fixture and four real-CUDA residency tests. Real image-only
requests passed for REST multipart (one reference), REST JSON (two), MCP
(one and two), and PNG/JPEG/lossless WebP outputs. All four conditioned source
PNG checksums exactly match the corrected experimental medium-1/medium-2
seed-42 samples. A text-only request before and after editing was byte-identical,
confirming request conditioning did not leak. REST rejected zero/three/four
references; MCP advertises maxItems=2 and rejected three references.

Images were visually inspected: composition and the known feature-mixing
limitations remain unchanged. This verifies integration, not better model
quality. These are functional checks, not warmed performance benchmarks.
Local evidence: `outputs/image-edit-integration-20261023/report.json`,
`results/image-edits-live.log`, and retained request scripts in `results/`.

Concurrent requests to the shared gateway also passed: a real
`bonsai2-27b` chat completion and a two-reference edit completed successfully,
with the same source PNG checksum as image-only operation. This resource-scoped
functional check used an explicit 512-token LLM context; it does not establish
concurrent capacity at the normal 32,000-token default. Evidence:
`results/image-edits-combined.json` and the related container/server logs.

Final local image: `1452152601f3` (`localhost/bonsai2-27b:1.6.0` and
`latest`). It differs from the integration-tested runtime only by removal of
one trailing blank line; the 13 REST fixtures passed again in that final image.
The checksum-bound summary is retained in
`data/research/image/reference-api-integration-20261023.json`.
The final image also passed another real two-reference REST edit with the
expected experimental source PNG checksum; its live MCP schema advertises
maxItems=2 and detailed prompt guidance. Local final evidence:
`results/image-edits-final-live.json`.

### Host startup refactor and documentation layout (2026-10-23)

The host-only `run.sh` refactor passed `tests/test-run-image.sh` and
`tests/test-config.py`. Fixtures include confirmed image pulls, failure statuses,
all service modes, caller-relative model/output directories and arguments with
spaces. A real WSL2 image-only launch through `run.sh` also passed container
CUDA preflight, REST health/status and MCP `tools/list` against the existing
local image. The owned test container was stopped and removed afterwards.
Local evidence: `results/run-refactor-startup.log`,
`results/run-refactor-live.json`, container inspect and server logs. This was
a launch/interface smoke test, not fresh image-quality or performance testing;
no container runtime implementation changed.

Current architecture is documented in [architecture](architecture.md);
research reports are indexed under [research](research/README.md). Full
environment tables belong in [configuration](configuration.md). Historical
LLM measurements formerly in build/test guides are retained in
[the dated archive](history/llm-measurements-20261003.md).

## Persistent VAE and encoder prefetch (2026-10-23)

Rebuilt local image `a76e9801a225` keeps the complete VAE on CUDA0 after first
decoding and preloads the text encoder after output decoding, before returning
REST/MCP results. Real-CUDA residency tests passed all six cases, including
mutual exclusion, component reuse, tied/plain tensors and recovery from a failed
forward. The bundled Python passed all 13 REST fixtures; public-client and
configuration fixtures passed as well.

The real public integration passed multipart one-reference PNG, JSON
two-reference WebP, MCP one-reference JPEG and two-reference PNG. All four source
PNGs matched the accepted experimental reference checksums; text-only output
before and after reference editing was identical. Excess references were
rejected. A simultaneous LLM chat and two-reference edit also passed through the
shared gateway. That combined check explicitly used a 512-token LLM context and
batch/ubatch 64; it is not evidence for combined capacity at 32,000 tokens.

Warmed image-only before/after series used two excluded warmups per shape,
three measured requests each at 512 and 1024 square and four separate complex
512 quality images. All ten comparison PNGs were byte-identical. See the
[residency measurements](research/image-performance.md#persistent-vae-and-next-request-encoder-2026-10-23)
for request latency, memory scope and the failed initial cold-start experiment.

Evidence: `results/resident-{before,after}.json`,
`results/resident-residency-tests-final.log`, `results/resident-api-tests.log`,
`outputs/image-resident-integration-20261023/report.json`,
`results/resident-combined-live.json` and the identified combined container/logs.
