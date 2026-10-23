# Recorded container performance and validation

[Back to README](../../README.md). Run commands from the repository root.

## Performance and validation

**Current policy:** MTP=2 on every supported architecture; performance
benchmarks enable thinking at `medium` with exactly 32,000 context tokens.
The reason for this choice and older Ada/Blackwell/DFlash comparisons are in
[historical performance](../history/performance-20261002.md).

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
[identified cleanup measurement](../../data/research/repository-optimization-20261002/acceptance.json).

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
remain in [validation details](../validation.md).

Run a fresh identified API/vision/coding suite or offline regression fixtures:

```bash
BONSAI_MODEL_DIR="$HOME/bonsai-models" ./tests/run-qa.sh
./tests/run-regressions.sh
```

The live suite owns its 16k/8k containers and saves checksum-bound evidence under
`results/runs/<suite-id>/`. Coding runs only in restricted containers. Auditing
saved evidence with `python3 -B tests/qa.py results/runs/<suite-id>` does not prove
a fresh live test passed. See [validation details](../validation.md) for
individual test settings and runtime/failure-path checks.
