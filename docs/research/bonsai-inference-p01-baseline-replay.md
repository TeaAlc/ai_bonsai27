# Bonsai-Inference P01 baseline replay, December 2, 2026

The selected Bonsai-Inference implementation and its [stored P01 baseline](../../data/research/bonsai-inference-20261201/selected-reference.json)
both use runtime commit `3fb2ef4397c824fc9b5537a7bd714cdc816cf692` and local
image `sha256:6e368e0761d7abd4c548d99707e4080ee75916b0291425dd4ba8f0bc5ff69efa`.
The replay was requested to check the stability of that baseline. The archival
P01 and original Prism llama.cpp evidence remain available at their selected
paths.

The replay followed the [reference protocol](llm-engine-reference-v1.md) on
WSL2 with the same RTX 5070 Ti Laptop GPU and NVIDIA driver 617.14. It used
three fresh Vision containers followed by three fresh text containers, with
the frozen fixtures, excluded warmups and cache priming. Timing included 45
text and 18 Vision requests. Both sessions used the same launcher and SSE
client checksums, model and projector, effective arguments, image and loaded
libraries. The language model used single-slot CUDA0, 32,000 context tokens,
2,048 / 512 batching, Flash Attention, MTP depth two and q8_0 main and draft
K/V. Vision used the CPU BF16 projector. The image generation service was off.

## Results

The ranges span three block medians. TTFT runs from request submission to the
first generated SSE delta. Vision TTFT also includes reading and processing
the image. The Vision server's native prefill counter describes the entire
reported prompt phase. It includes image work and is not an isolated language
prefill rate. Cache-hit prefill describes only the evaluated suffix.

| Metric | Stored P01 median [range] | Replayed P01 median [range] | Change |
|---|---:|---:|---:|
| Short prefill, input tok/s | 102.35 [97.29–105.08] | 100.73 [100.41–107.88] | -1.59% |
| Short decode, output tok/s | 52.07 [51.86–52.61] | 51.21 [49.74–51.48] | -1.65% |
| Short TTFT, s | 0.217 [0.213–0.224] | 0.222 [0.215–0.227] | +2.04% |
| Short end-to-end, s | 3.884 [3.853–3.893] | 3.942 [3.914–4.057] | +1.47% |
| 4K prefill, input tok/s | 714.60 [683.04–723.50] | 714.30 [702.64–714.77] | -0.04% |
| 4K decode, output tok/s | 62.48 [60.27–65.22] | 62.68 [62.20–63.73] | +0.32% |
| 4K TTFT, s | 5.763 [5.693–6.029] | 5.764 [5.761–5.860] | +0.02% |
| 4K end-to-end, s | 7.621 [7.520–8.071] | 7.778 [7.676–7.788] | +2.07% |
| 30K prefill, input tok/s | 626.02 [621.71–629.31] | 607.62 [595.05–610.22] | -2.94% |
| 30K decode, output tok/s | 39.14 [39.05–39.27] | 37.79 [37.44–38.79] | -3.45% |
| 30K TTFT, s | 48.612 [48.358–48.958] | 50.079 [49.870–51.139] | +3.02% |
| 30K end-to-end, s | 52.291 [51.466–52.626] | 53.581 [53.322–54.658] | +2.47% |
| 4K cache hit prefill, input tok/s | 22.80 [21.98–23.76] | 22.61 [21.83–23.66] | -0.84% |
| 4K cache hit decode, output tok/s | 61.29 [59.87–63.41] | 61.32 [59.54–61.71] | +0.05% |
| 4K cache hit TTFT, s | 0.181 [0.174–0.187] | 0.182 [0.174–0.189] | +0.43% |
| 4K cache hit end-to-end, s | 2.159 [2.095–2.212] | 2.162 [2.159–2.206] | +0.14% |
| Vision prefill, input tok/s | 119.25 [117.11–128.58] | 113.58 [108.76–120.13] | -4.76% |
| Vision decode, output tok/s | 54.12 [54.03–54.89] | 54.71 [54.46–54.84] | +1.10% |
| Vision TTFT, s | 1.482 [1.374–1.511] | 1.555 [1.472–1.663] | +4.95% |
| Vision end-to-end, s | 2.902 [2.799–2.934] | 2.946 [2.886–3.068] | +1.52% |

The weighted end-to-end ratio was **1.0184** relative to the stored P01
median of 1.0000. The stored envelope was 0.9848–1.0240 and the replay
was 1.0073–1.0386 on the same scale. The aggregate reproduced within the
protocol's 3% engineering margin, with overlapping observed envelopes.
This was a separate same-image replay across sessions.

The 30K block ranges were disjoint for prefill, decode, TTFT and end-to-end
latency. Decode was 3.45% slower and TTFT was 3.02% higher. Short decode also
had disjoint block ranges with a 1.65% lower median. Vision TTFT was 4.95%
higher with overlapping block ranges. Treat these differences as observed
same-image variability when interpreting future comparisons. The two
sessions establish no cause for the performance shift.

All timed request signatures matched the archive, including visible text,
reasoning, finish reasons and usage, cache and draft counters. Both long
retrievals, all nine API checks, both image checks and the tool round trip
passed. Internal Vision stage timers were unavailable in the timed blocks.
Sampled global VRAM peaked at 9,224 MiB versus 9,344 MiB. Idle global VRAM
varied from 792 to 1,077 MiB in the replay and from 1,190 to 1,208 MiB in
the stored run. Peak server RSS rounded to 6,369 MiB in both sessions.
The archived P01 baseline remains selected for future comparisons.

## Evidence and reproduction

The raw requests, SSE streams, quality results, startup diagnostics and GPU
samples are in `results/p01-baseline-verification-20261202T071017Z/`. The
`verification.json` report stores both sets of block medians, observed ranges,
checksums and percent differences. The evidence was validated against both
old and new indexes.

| Artifact | SHA256 |
|---|---|
| `text/evidence-index.json` | `c61ff93b28cc90eab4e5f6b8b135c71462a9da949f84d18d27a8ead55ce7ecbe` |
| `vision/evidence-index.json` | `e82021c4ed25add93ea9aec0bd4b72b7f2a12d2f2e4ebc22df7182193089a2e2` |
| `verification.json` | `7e6db199d2fb4e575df9f9b6e3c3ae2c6a8adf5697bf8684e1ae425ce70e30e4` |

Run the following sequentially on the idle GPU host with the pinned image and
verified model files already available. The retained replay wrapper adds a
four-observation idle check under the runner's shared GPU lock before each
block.

```sh
image=sha256:6e368e0761d7abd4c548d99707e4080ee75916b0291425dd4ba8f0bc5ff69efa
plans=data/research/llm-engine-reference-v1
out="results/p01-baseline-verification-$(date -u +%Y%m%dT%H%M%SZ)"
python3 -B tests/run-llm-engine-reference.py --image "$image" \
    --vision-plan "$plans/vision-plan.json.gz" --output "$out/vision"
python3 -B tests/run-llm-engine-reference.py --image "$image" \
    --plan "$plans/plan.json.gz" --output "$out/text"
```
