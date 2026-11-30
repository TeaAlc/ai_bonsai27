# Working in this repository

## Purpose and runtime requirements

This project runs Bonsai 2 27B PTQ1_0 MTP Lean with BF16 vision through a
Bonsai-compatible llama-server in rootless Podman. Preserve these defaults:

- All language-model weights, embeddings, MTP weights, KV caches, and recurrent
  state run on CUDA0. Do not introduce automatic CPU offloading.
- Check actual CUDA driver access before downloading models, even with a
  backend override. Keep NVIDIA_DRIVER_CAPABILITIES=compute,utility in the image.
- The separate BF16 vision encoder/projector runs on CPU and system RAM through
  `--no-mmproj-offload`.
- All GPU architectures default to MTP `draft-mtp` with `n_max=2`; Flash Attention is enabled; main and draft
  K/V cache types are `q8_0`.
- Context defaults to exactly 32,000 tokens; validate 512–262144 before Bash arithmetic. The API model ID is `bonsai2-27b`, and the
  host API is published on all IPv4 and IPv6 interfaces, port 8080 by default.
  BONSAI_BIND_ADDRESS defaults to all; explicit IPv4/IPv6 addresses override it.
- Linux and WSL2 are required runtime targets. With run.sh and no explicit
  bind override, public container listeners and host ports must accept IPv4
  and IPv6. Keep the supervised LLM loopback private behind the gateway.
  Print reachable OpenAI-compatible and MCP URLs with their ports after
  container creation, including bracketed IPv6 URLs. Validate localhost in
  both families and a non-loopback host address. Clients prefer IPv4 for
  hostnames and retain IPv6 fallback; explicit IPv6 must work directly.
- Do not claim stock Podman Desktop Hyper-V supports NVIDIA CUDA. A separately
  GPU-provisioned Hyper-V Linux guest is conditional on working guest drivers,
  NVIDIA CDI, and actual CUDA checks; it has not been tested here.
- Native Linux uses NVIDIA CDI. WSL2 uses `/dev/dxg` and a read-only mount of
  `/usr/lib/wsl`. No sudo rights are available; host drivers are prerequisites.
- Bundled backends support compute capabilities 8.6/8.9 and 12.0. Only WSL2 with
  an RTX 5070 Ti Laptop GPU has been runtime-tested here.

## Layout and workflow

- Development runs must enable only the services under active work: image-only
  changes use `BONSAI_IMAGE_LLM_ENABLED=0`; LLM-only changes use
  `BONSAI_IMAGE_ENABLED=0`. Enable both only when the work covers both services.
  Avoid loading unused model weights or running unrelated inference checks.

- `prepare.sh`: download pinned models and backend bundles, verify SHA256, and
  extract backends. Do not build the image here.
- `create_realease.sh`: reconcile public Git/GHCR release history, calculate the
  version through semrel, create a local annotated release tag, then call
  image_build.sh as the final action. Roll back the new tag on build failure; never
  move existing tags or push implicitly. --offline uses only local tags.
- `image_build.sh`: verify extracted backend files and build the image using
  `Containerfile`. Determine the image version through `tools/version.sh` and
  semrel, then tag the successful build with its SemVer version and `latest`.
  Include prepared Ada and Blackwell source runtimes by default; explicit
  --ada-source/--blackwell-source require them, --published-only omits both.
  Keep image creation in this script. Build immutable source/backend snapshots and atomically record results/last-build.json with image identity and dependency inventory.
- `image_push.sh`: publish the last built image to the project GHCR package
  under its version and `latest` tags. Prefer Podman and support Docker fallback.
  Publish the exact image from the receipt, including development and rebuilt
  images. Do not require matching Git release tags or a clean build. Version and
  latest registry tags are mutable and must be updated on every push; preserve
  Git refs. Verify the newly published version and promote its exact manifest to
  latest. Prompt for a token unless `--token` was supplied, use password-stdin, and clean
  up temporary credential files. Never commit credentials.
- `run.sh`: validate startup settings, check the selected local image, and prompt
  for a remote reference if missing (Enter accepts ghcr.io/teaalc/ai_bonsai27:latest).
  Pull only after confirmation; engine errors and closed stdin stop startup.
  Prepare GPU access and start the container with --pull=never.
- `data/models/download.sh`: shared pinned model metadata and locked, resumable,
  SHA256-verified downloads for missing model files. Use atomic directory locks,
  not flock on model mounts; shared filesystems may not implement it. Keep pins shared with
  `prepare.sh`. Existing nonempty readable model files are reused; --verify and --repair are explicit pinned-cache operations. Forward stop signals through the supervised download worker and release only its owned lock.
- `data/gpu/detect.sh`: detect CUDA device 0 through the bundled libcuda probe,
  with nvidia-smi as a fallback; map
  8.6/8.9 to ampere-ada and 12.0 to blackwell. An explicit BONSAI_GPU_BACKEND
  must match the detected device; run.sh leaves selection to the container. Fail clearly on query errors or unsupported GPUs.
- `data/config.sh`: shared runtime fallback values; keep explicit Containerfile ENV
  in sync through tests/test-config.py.
- `data/logging.sh`: timestamped stderr logs with component, stage, and level.
  Error traps report exit status and line, never command text or credentials.
- `entrypoint.sh`: validate settings, preflight model cache paths, check actual
  CUDA access and the selected backend dependencies, then download missing models
  and assemble readable, commented
  argument groups before replacing itself with llama-server using `exec`.
- `download_models.sh`: download missing selected LLM/vision and image artifacts
  into the shared host cache. Respect service enable flags and image encoder
  selection; share image manifest/filenames with runtime downloads.
- `BONSAI_MODEL_DIR`: writable persistent model cache, defaulting to `./models` in the caller’s
  current directory; resolve relative paths before changing directories. GGUF,
  partial-download, and model lock files are excluded from Git.
- `data/backends/<backend>/`: downloaded archives and runtime binaries/libraries.
  Put additional project-supplied build/runtime dependencies in suitable `data/`
  subdirectories. Do not recreate a top-level `vendor/` directory.
- `data/research/`: retained research metadata and source inputs.
- `tools/build-blackwell-backend.sh`: prepare the pinned native SM120 Prism
  runtime in a pinned CUDA compiler container. Preserve the separate SM89 Ada
  runtime and original published bundles. Store binaries/licenses/provenance
  under data/backends/blackwell-source/runtime, excluded from Git. Select it
  automatically only on CUDA capability 12.0; Ada source is selected only on 8.9.
- `tools/`: all project-supplied build tooling, including the pinned semrel
  installer, binary cache, license, and version policy. Host GPU runtime
  dependencies remain under `data/`. Do not install build tools globally.
- `assets/`: committed assets, including `fairyland-unicorns-1080p.png`.
- `tests/`: automated tests. The top-level request example `simple_request.sh`
  sends the existing image asset and prints indented JSON; it must not generate
  an image. `simple_text_benchmark.sh` is the user-requested text benchmark: 10
  exchanges / 20 messages, approximately 16k cumulative API usage tokens, with
  full visible-answer history retained. Benchmarks always enable thinking with
  explicit `medium` reasoning, use a 4096-token completion cap, and verify
  nonempty reasoning and normally completed answers. Preserve actual usage;
  exceeding the approximate cumulative target is a warning, not failed inference.
  Distinguish cumulative usage from unique context tokens and decode speed from wall-clock throughput. Report per-exchange and
  token-weighted total prompt cache hits from actual API counters, including
  the first request; unknown counters must remain null. Count thinking tokens
  per exchange and in total: prefer actual API counters, otherwise label server
  retokenization of reasoning_content as an estimate. Never double-count them
  on top of completion usage. Save reports in results/.
- `tests/benchmark-worker.sh`: supervise owned timeout groups; forward stop
  signals before removing the owned monitor/container. Test direct parent stop,
  inherited stdin/env, and primary exit status through test-benchmark-worker.py.
- All reported benchmark comparisons must be warmed: execute and retain an
  excluded warmup phase for each backend/configuration and tested shape before
  collecting timing samples. Keep cold startup/compilation diagnostics separate;
  never describe sequential first requests as comparable independent cold starts.
  `tests/run-image-benchmarks.sh` runs fresh image-only containers for all four
  image variants. Protocol 2 uses two excluded warmups per resolution, then three
  measured requests at 512x512 and 1024x1024. The shared complex 512x512 prompts
  and forty predeclared visual criteria live in `tests/image-cases.json`.
  Review the actual images, bind observations and scores to PNG checksums, and
  distinguish prompt compliance from pixel similarity or aesthetic quality.
- `tests/benchmark_evidence.py`: capture/finalize/audit checksum-bound benchmark
  identities, raw requests/responses, quality and UTC telemetry. API-only reports
  do not satisfy identified acceptance. Do not edit scripts or imports during a run.
- `tests/benchmark-backends.sh`: repeated fresh-container backend experiments,
  32,000-token context, thinking enabled at medium effort, image/executable evidence,
  a 600-second deadline per conversation, GPU telemetry and memory summaries,
  and quality probes for each repetition. Optional DFlash replaces MTP and keeps draft weights on CUDA0; failed
  runs must not count as completed benchmarks. DFlash remains workload-specific
  and experimental; earlier timeout/load evidence was contaminated by an
  external GPU workload. Clean PDL-enabled DFlash/DFlash2 runs passed, and
  zero-free-memory split failure is reproduced.
- The project copy of the [inference optimisation skill](tools/skills/inference-optimisation/SKILL.md)
  includes optional observations from the Bonsai tuning runs. The
  [LLM reference protocol](docs/research/llm-engine-reference-v1.md) documents
  the stored baseline workflow and refresh conditions.
- `results/`: local test evidence, excluded from Git.
- `other_repo/`: local repository copies for integration, excluded from Git and
  build snapshots. Preserve imported commit history and executable file modes;
  verify ignored backend inventories before reusing supplied binaries.
- Use `/tmp/bonsai27/` for temporary work. Build scripts honor the standard
  `TMPDIR` variable, defaulting to that directory.

## Configuration and readability

Readability takes precedence over elegance. In startup commands, list supported
environment variables explicitly with a defined empty or numeric fallback;
avoid indirect argument-array assembly and automatic prefix-based forwarding.
Container consumers must handle those empty/default values deliberately.

Write documentation, code comments, prompts, and user-facing script messages in
English. Keep shell scripts readable: consistent indentation, descriptive names,
short functions, commented option groups, and Bash arrays for argument lists.
Quote variables and preserve the boundaries of forwarded arguments.

Project-specific environment variables use the `BONSAI_` prefix:
`BONSAI_CTX_SIZE`, `BONSAI_REASONING_EFFORT`, `BONSAI_MODEL_DIR`, `BONSAI_PORT`, `BONSAI_BIND_ADDRESS`, and
`BONSAI_BASE_URL`, `BONSAI_IMAGE`, `BONSAI_GHCR_USER`, and
`BONSAI_PUSH_ENGINE`. `BONSAI_BENCHMARK_RESULT` selects the text benchmark JSON
report path. Container settings also include `BONSAI_GPU_BACKEND`,
`BONSAI_MODEL`, and `BONSAI_MMPROJ`. Runtime controls also include
`BONSAI_CONTAINER_NAME`, `BONSAI_DOWNLOAD_WAIT_SECONDS` (600), and
`BONSAI_DOWNLOAD_TIMEOUT` (3600); download limits accept 1–86400 seconds. Keep standard external variables such as
`TMPDIR`, `LD_LIBRARY_PATH`, and `GGML_CUDA_BATCH_INVARIANT` under their official
names.

Bonsai 2's template accepts reasoning values `low`, `medium`, and `xhigh`.
The project default is `medium`; the model's official default is `xhigh`.
`low` may behave like `xhigh`, and `high` is invalid. Document the accepted values
in the startup script comments. Verify model-specific changes against official
model documentation and the pinned backend, not generic llama.cpp assumptions.

## Image versioning

Use the pinned semrel binary through `tools/version.sh`; do not implement a
second commit parser or hardcode the llama-server commit as the image version.
The wrapper normalizes annotated tags in a temporary snapshot because the
pinned tool compares tag hashes against commit hashes. Original Git refs must
remain unchanged. Version calculation is local, rejects shallow history, and
uses reachable stable SemVer tags. Build both the version and `latest` tags.
Use `tools/tag-release.sh` for explicitly requested local release tagging from
a clean built image; never move published release tags.
Keep Git tagging and publication disabled for builds; use `image_push.sh` for
authorized registry publication. Determine the push version from the built
image label, not newly committed but unbuilt changes. Test push logic with
`tests/test-image-push.py`; Docker fallback needs separate storage or an import.
Run `tests/run-regressions.sh` for offline fixtures. Use the shared project
lock in tools/project.sh for preparation/build/release/tag/push operations.
Run `tests/test-version.sh`, `tests/test-create-release.sh`, and
`tests/test-release-tag.sh` when changing versioning or release tooling.
Run `tests/test-model-download.sh` when changing model downloads or cache paths.
Run `tests/test-native-build.py`, `tests/test-package-backend.py`,
`tests/test-config.py`, `tests/test-benchmark-evidence.py`, and
`tests/test-compare-benchmarks.py` for shared tooling and benchmark contracts.
Run `tests/test-blackwell-source.py`, `tests/test-ada-source.py`, and
`tests/test-build-snapshot.py` when changing source runtime packaging.
Run `tests/test-gpu-backend.sh` and `tests/test-cuda-probe.sh` when changing
backend detection; `tests/test-runtime.sh` checks dependencies with real GPU
access and verifies missing CUDA fails before any model download.
`BONSAI_IMAGE` pins a runtime image; its default is the last successful local
build through `localhost/bonsai2-27b:latest`.

## Python: never create bytecode caches

Do not create `__pycache__` directories or `.pyc` files anywhere in this project.
Run Python with `python3 -B` or `PYTHONDONTWRITEBYTECODE=1`. Keep
`sys.dont_write_bytecode = True` before other imports in the test entry points,
so invoking them through ordinary `python3` also disables import caching.
Do not use `py_compile` or `compileall`: they explicitly write bytecode even when
ordinary import caching is disabled. For syntax checks use `ast.parse` with
`python3 -B`; use `bash -n` for shell scripts.

## Validation and documentation

Run checks appropriate to the change. For runtime changes, build through
`./image_build.sh`, then use the actual OpenAI-compatible API to validate behavior.
Use outside-sandbox access when needed and authorized by the active session.
Do not install host drivers or rely on sudo.

The API tests are `tests/test-api.py`, `tests/test-vision.py`, and
`tests/test-coding.py`. All three use `BONSAI_BASE_URL` and identified evidence through
`BONSAI_TEST_RUN_DIR`, `BONSAI_TEST_SUITE_ID`, and `BONSAI_TEST_CONTAINER`.
Use tests/run-qa.sh for owned 16k/8k containers and a shared suite identity. The long-context test
requires at least a 16k window. Execute generated code only in the existing
restricted Python container setup.

`tests/qa.py <run-directory>` audits identified saved evidence, including a
checksum-bound server log and the explicitly related 8k /props response. Passing that audit does not prove a fresh runtime test passed.
Clearly distinguish recorded measurements, new measurements, and untested
platforms. Do not present external benchmarks as measurements from this host.

Preserve pinned download revisions, checksums, and upstream license files.
Do not modify verified upstream bundle contents just to make a check pass.
Update `README.md` after workflow or configuration changes; keep model/backend
research and measured evidence in `RECHERCHE.md` current. Both are English.

## Commits

After completing requested work and updating the documentation, create a commit.
Use an English Conventional Commit subject compatible with semantic-release,
for example `feat: add GPU inference container (by Codex)`. Choose the type
that describes the change (`feat`, `fix`, `docs`, `refactor`, or `chore`).
End the complete commit message with the exact attribution `(by Codex)`;
if a body is included, put the attribution at the end of that body.
Inspect staged changes before committing and exclude downloaded binaries,
models, bytecode caches, credentials, and local test outputs.

## Image REST/MCP contract

- The selected image engine is `host-cache-hidden` for staged/native. Keep the
  frozen `data/image/reference/staged_v1.py` and its checksum-bound baseline.
- The image REST process is the only CUDA image owner. MCP calls the loopback
  REST API; never load another image runtime in the MCP process.
- With image generation enabled, public port 8080 is the shared gateway and
  llama-server uses an internal loopback port (BONSAI_IMAGE_LLM_PORT, 8082).
  LLM-only operation preserves its direct llama-server path and defaults.
- The shared VLM gateway converts inline base64 WebP chat images to PNG on
  CPU, retaining decoded RGBA/alpha, orientation and dimensions without
  background compositing or resizing. Preserve PNG/JPEG inputs, request
  settings, and streamed upstream responses. Direct LLM-only mode bypasses it.
- Model artifacts use unique flat filenames in `/models`. Outputs and generation
  metadata belong in `/outputs`, mounted from the caller's `./outputs`. Base64
  responses do not save files by default. Never write image outputs to models.
- `simple_image_request.sh` and `simple_image_benchmark.sh` exercise REST. Every
  measured shape needs two excluded warmups before its three timed requests.
  Keep complex 512 quality renders separate from timings and do not fabricate
  automated quality scores. Missing memory counters remain null.
- Run tests/test-image-api.py using the bundled container Python, plus the real
  REST/MCP and LLM API checks. Include tests/test-image-clients.py in offline
  fixtures and run tests/test-image-residency.py with real CUDA access.
