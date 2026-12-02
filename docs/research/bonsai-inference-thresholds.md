# P01 dispatch threshold experiments

The experiments use the archived P01 image on the WSL2 RTX 5070 Ti Laptop GPU.
The [selected reference](../../data/research/bonsai-inference-20261201/selected-reference.json)
keeps its existing workloads and recorded measurements. These experiments use
freshly interleaved controls for new test shapes and change one variable at a
time on the same image.

## Method

The server runs one slot, a 32,000-token context, logical batch 2,048,
microbatch 512, Flash Attention, q8_0 main and draft K/V, and CUDA0 for all
language-model state. The BF16 vision encoder stays on CPU. The runner checks
the installed executable, loaded backend libraries, model and projector
hashes, effective arguments, zero unexpected cache hits, AC power and
11,600 MiB global VRAM limit. Each block retains two excluded warmups and
three measured requests per size and fixture. The three pairs run in A/B,
B/A, A/B order with a new warmed container for each arm. Text and reasoning,
finish reason and reported usage must agree for each matched payload.

| Experiment | Control and variant | Dispatch input | Primary measurement |
| --- | --- | --- | --- |
| MTP | Two proposals versus one actual proposal with identical startup allocation | 128, 256, 512, 1,024, 2,048, 4,096 and 8,192 initial live tokens | Native decode rate over the 127 tokens after the first token |
| PTQ activation fusion | Existing dispatch versus disabled FWHT-to-MMQ fusion | 24, 31, 32, 48, 64, 96, 128, 256, 512 and 8,192 new uncached prompt tokens | Native prompt evaluation time |
| Vision | 24 versus 16 CPU encoder threads, with language threads held at 24 | Actual visual token count from square PNGs of 224, 256, 320, 384, 640 and 896 pixels per side | Streaming time from request submission to first generated text or reasoning delta |

Both MTP text fixtures use medium reasoning and a fixed 128-token completion.
The measured interval starts after the final prompt batch samples the first
token. The live context grows during that interval. The 128-token point tests
the gap between the earlier 21–24-token experiment and the initial 256-token
point. Prefill uses a 96-token cap on both explanation fixtures. It requires
non-repetitive generation and equality with the matched P01 control for
generated text, reasoning, finish and token counts. The small inputs
each fit in one microbatch. The 8,192-token point covers a full request made
up of multiple 512-token microbatches. The comparison includes the existing
32-column dispatch boundary along with the kernel's other eligibility rules.
Vision uses the same question for a red square and a blue circle, with both
oracle answers required at every size. Vision TTFT starts at local HTTP
submission of the encoded image and ends at the first nonempty generated
delta, including reasoning. Image preprocessing and CPU encoding each have
separate server event markers.

A threshold candidate must win the three matched block medians with
separated observed ranges on both fixtures for the primary metric, preserve
correctness and avoid a confirmed end-to-end regression. A direction change
between tested sizes brackets a potential boundary. An implementation needs
confirmation around the boundary and on a separate workload. The P01
measurements and defaults are independent of this diagnostic.

## MTP decode

Each pair shows the median of three arm block medians, from two proposals
to one actual proposal. Each measurement starts at the stated context
length and covers 127 decoded tokens after the first token.

| Starting tokens | CSV parser decode (tokens/s) | Library migration decode (tokens/s) |
| ---: | --- | --- |
| 128 | 56.90 → 58.46 | 54.86 → 54.31 |
| 256 | 58.42 → 58.62 | 56.25 → 54.42 |
| 512 | 54.93 → 55.20 | 54.50 → 54.01 |
| 1,024 | 54.75 → 53.29 | 53.41 → 53.28 |
| 2,048 | 49.29 → 50.56 | 56.77 → 54.63 |
| 4,096 | 49.31 → 49.47 | 53.14 → 50.50 |
| 8,192 | 46.39 → 47.31 | 47.80 → 47.69 |

At 2,048 tokens the CSV fixture favored one proposal by 1.9–6.6% in
all three paired blocks with separated decode ranges. The library
fixture's paired changes ranged from −9.4% to +2.3%. At 256 tokens
the library fixture favored two proposals in all three pairs and the
CSV result overlapped. At 8,192 tokens, the CSV decode rate increased in
all three pairs, with overlapping observed arm ranges. The library
fixture's full request took 0.5–3.9% longer with one proposal across the
three pairs, with separated ranges. The 128-token pairs changed direction
on both fixtures. Retain two proposals throughout the tested range.
All matched measured outputs and token counts agreed. With one proposal,
the increase in acceptance fraction comes with fewer absolute accepted
tokens. A later policy test needs acceptance by proposal position and
the cost of each draft and verification step.

## PTQ prefill fusion

Each pair shows the median of three arm block medians, from existing P01
fusion dispatch to fusion disabled. The two early attempts stopped at fixture
checks. A 128-token cap stopped the first warmup during reasoning. With a
512-token cap, the unquoted `Q9` prompt elicited a request for clarification
from the pinned control. The complete comparison used fixed-length generation
and exact matched output checks on the two explanation fixtures. All matched
measured outputs and counts agreed.

| New input tokens | Binary search prefill (tokens/s) | Database migration prefill (tokens/s) |
| ---: | --- | --- |
| 24 | 113.7 → 116.8 | 107.6 → 110.9 |
| 31 | 139.5 → 139.8 | 137.4 → 133.7 |
| 32 | 138.7 → 141.2 | 139.1 → 139.6 |
| 48 | 199.0 → 199.5 | 204.6 → 198.8 |
| 64 | 244.8 → 249.7 | 257.1 → 245.3 |
| 96 | 311.0 → 327.4 | 335.8 → 318.7 |
| 128 | 371.3 → 377.2 | 401.0 → 379.0 |
| 256 | 508.3 → 512.9 | 495.4 → 511.0 |
| 512 | 627.5 → 607.0 | 620.7 → 615.1 |
| 8,192 | 696.1 → 690.3 | 690.4 → 682.0 |

The 24- and 31-token controls show the magnitude of short-shape variation
below the kernel's 32-column eligibility boundary. At 512 tokens, fusion
won all three native prefill and TTFT pairs with separated ranges on the
binary-search fixture. The second fixture showed overlapping ranges and
mixed paired directions. At 8,192, fusion TTFT was 11.781 → 11.878 s and
11.878 → 12.024 s when disabled. The paired TTFT changes on disabling it
were +0.6% to +1.0% and −1.8% to +6.7% respectively. The observed ranges
overlapped for both fixtures. Retain the current fusion eligibility rules.
Peak sampled global VRAM was 9,497 MiB for either arm, and the server's
resident-memory high-water mark was 6,369 MiB for either arm.

## Vision thread count

Each pair below shows the median of the three arm block medians, from 24 to
16 encoder threads. Red and blue each denote the corresponding input fixture.
All matched measured outputs and token counts agreed.

| Image tokens | Square side (px) | Encoder time, red / blue (s) | TTFT, red / blue (s) | Full request, red / blue (s) |
| ---: | ---: | --- | --- | --- |
| 49 | 224 | 0.536 → 0.327 / 0.466 → 0.334 | 0.905 → 0.701 / 0.841 → 0.710 | 2.073 → 1.850 / 2.169 → 2.064 |
| 64 | 256 | 0.614 → 0.393 / 0.587 → 0.401 | 0.979 → 0.771 / 0.938 → 0.764 | 2.059 → 1.868 / 2.210 → 2.029 |
| 100 | 320 | 0.747 → 0.626 / 0.811 → 0.627 | 1.213 → 1.069 / 1.219 → 1.034 | 2.340 → 2.186 / 2.542 → 2.383 |
| 144 | 384 | 1.116 → 0.922 / 1.043 → 0.989 | 1.661 → 1.407 / 1.562 → 1.508 | 3.256 → 3.027 / 2.928 → 2.897 |
| 400 | 640 | 3.705 → 3.666 / 3.674 → 3.650 | 4.509 → 4.488 / 4.536 → 4.454 | 5.883 → 5.848 / 5.840 → 5.751 |
| 784 | 896 | 8.547 → 8.687 / 8.461 → 8.694 | 9.840 → 10.044 / 9.755 → 10.038 | 11.149 → 11.446 / 11.185 → 11.449 |

At 49, 64 and 100 image tokens, both fixtures passed the decision rule.
The paired TTFT changes at those sizes were −37.6% to −8.9%, −23.1% to −8.1%,
and −25.7% to −4.5% respectively, with separated arm ranges for each fixture.
At 144 image tokens, the red fixture had overlapping TTFT medians despite
three favorable pairs. At 400 tokens the direction varied by block and
fixture. At 784 tokens the end-to-end ranges separated in favor of 24
threads on both fixtures. The measured candidate is 16 threads for up to
100 image tokens and 24 above that. The pinned `mtmd_encode_impl` has the
post-preprocessing count when it calls `clip_image_batch_encode`. A
candidate can select the thread argument there. The experiment set it at
initialization, so an integrated run should cover the cost of switching
between small and large images as well as a separate image workload. The
highest sampled global VRAM usage across both measurements was 9,540 MiB.

## q8_0 verifier attention at 8,192 live tokens

This supplements the [256- and 512-token E29 calibration](bonsai-inference-p01-followup.md#e29-reproducibility-at-256-and-512-tokens).
The probe uses 8,192 live and padded tokens and the P01 scheduler's 11 KV
splits. The implementation and measurement method are otherwise the same
as E29. The two working sets retain one repeated or eight rotated KV
addresses. Direct and CUDA Graph outputs passed byte parity and guard checks
in all six fresh processes. Four warmup pairs per process and working set
are excluded from the twelve timed pairs.

| KV addresses | Median kernel time, two → three columns (µs) | Median paired change | Observed paired range | Faster pairs |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 331.59 → 230.17 | −30.3% | −43.3% to −22.5% | 72/72 |
| 8 | 413.04 → 312.90 | −24.4% | −31.4% to −5.4% | 72/72 |

This is an isolated kernel measurement. E29's 512-token point remains the
first verified gain on the tested grid. The [full P01.1 benchmark](bonsai-inference-p011.md)
measures the runtime dispatch through the API and includes the exact
8,192-token workload separately from this kernel probe.

## Reproduction

Run from the repository root with the pinned P01 image and model files
available locally. Build the Vision interposer against P01's pinned Prism
headers. The interposer checks the inherited settings before changing only
the encoder thread count. Its source is
[`tests/fixtures/bonsai-vision-threads.cpp`](../../tests/fixtures/bonsai-vision-threads.cpp).
The default MTP and prefill sweeps include 8,192 text tokens. The commands
below preserve the split between the initial text and Vision runs and their
supplements.

```bash
out=results/bonsai-inference-thresholds-repro
mkdir -p "$out"
python3 -B tests/benchmark-bonsai-thresholds.py mtp --output "$out/mtp" \
    --sizes 256 512 1024 2048 4096
python3 -B tests/benchmark-bonsai-thresholds.py mtp --output "$out/mtp-supplement" \
    --sizes 128 8192
python3 -B tests/benchmark-bonsai-thresholds.py prefill --output "$out/prefill"

g++ -shared -fPIC -I "$prism_source/tools/mtmd" -I "$prism_source/include" \
    -I "$prism_source/ggml/include" tests/fixtures/bonsai-vision-threads.cpp \
    -ldl -o "$out/vision-threads.so"
python3 -B tests/benchmark-bonsai-thresholds.py vision --output "$out/vision" \
    --vision-hook "$out/vision-threads.so" \
    --sizes 224 384 640 896 \
    --vision-plan data/research/llm-engine-reference-v1/vision-plan.json.gz
python3 -B tests/benchmark-bonsai-thresholds.py vision --output "$out/vision-refinement" \
    --vision-hook "$out/vision-threads.so" \
    --sizes 256 320 \
    --vision-plan data/research/llm-engine-reference-v1/vision-plan.json.gz
```

Run the standalone `q8-attention-verifier.cu` probe with `8192` and
`8192 reverse` once in each of three repetitions. The measured compiler,
inputs and runner are recorded under `attention-8192` in the evidence.

The measured runs are under `results/bonsai-inference-thresholds/`. Each
mode has a fixture plan, per-run identity and telemetry, raw requests and
SSE traces, and a checksum index. `comparison.json` retains all measured
samples and matched block medians for that mode.

| Evidence directory | Index SHA256 |
| --- | --- |
| `mtp` | `922661888e5748aed0881e3806ae49b36c256e22316eefb468ab3760cbcd82f5` |
| `mtp-supplement` | `186a668181e1c2d68c1ddb8a77ca77a507e675605d9e6b5f3b146584b12fa59c` |
| `prefill-retry` | `b9d5cd738c099b9ff44d021556614377bd0f57440e2a9f615f8dcbcfff6bd3dd` |
| `vision` | `8fa3416a8e4682287db07208da97c4451532d5eb5bdffc389d5a88a43f387b96` |
| `vision-refinement` | `19bf719c825d4ec3b376ed3db0e79c93c5d0153309387e74180da37d5450874f` |
| `attention-8192` (`evidence.json`) | `07905f7069a8fedcba73ef4d997b53dc020c36de0b9f4fd52308ff7a713811a0` |
