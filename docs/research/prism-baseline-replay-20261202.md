# Prism llama-server baseline replay and P01 comparison, December 2, 2026

The requested stability check replayed the [original Prism SM120 image](llm-engine-reference-v1.md)
from the archived llama.cpp measurement. The local image ID is
`sha256:011a682412ffa20e58ed4c185d62e41bc1d66b2f35b1b1059561f93f89bbf4d8`.
The engine comparison uses the [same-day P01 replay](bonsai-inference-p01-baseline-replay.md).
P01 is the selected Bonsai-Inference build. The archived Prism and P01
measurements remain the references for their respective purposes.

Both replays used the same WSL2 RTX 5070 Ti Laptop GPU and driver 617.14,
the same launcher and SSE client revisions, the frozen text and Vision
plans, and the same effective server arguments and model files. Each arm
had three fresh Vision containers and three fresh text containers, with
45 timed text requests and 18 timed image requests after excluded warmups
and the prescribed cache primes. Runtime settings were one slot, 32,000
context tokens, 2,048 / 512 batching, Flash Attention, MTP depth two, q8_0
main and draft K/V, CUDA0 for the LLM and CPU BF16 Vision. Image generation
was disabled.

The archived Prism text runner predates loaded-library capture. Its image
and executable were verified against the archive. The archived Vision
identity contains backend library hashes and these matched the fresh Prism
Vision and text processes. The launcher changes add Vision validation and
identity collection. The frozen requests, SSE timing boundaries, cache
schedule and effective launch arguments matched.

## Results

Rates and latencies are medians of three block medians. TTFT is the time
from client HTTP request start to the first generated SSE delta, including
reasoning. For Vision it includes the image submission and CPU encoder.
Internal Vision stage measurements were unavailable. The native Vision
prompt counter includes image work.

| Metric | Prism stored | Prism replay | P01 stored | P01 replay | Fresh P01 vs. Prism |
|---|---:|---:|---:|---:|---:|
| Short prefill, input tok/s | 96.93 [93.98–105.45] | 101.63 [101.44–107.67] | 102.35 [97.29–105.08] | 100.73 [100.41–107.88] | -0.89% |
| Short decode, output tok/s | 46.20 [42.88–51.23] | 49.40 [48.33–50.64] | 52.07 [51.86–52.61] | 51.21 [49.74–51.48] | +3.65% |
| Short TTFT, s | 0.226 [0.206–0.245] | 0.217 [0.209–0.218] | 0.217 [0.213–0.224] | 0.222 [0.215–0.227] | +2.22% |
| Short end-to-end, s | 4.386 [3.962–4.689] | 4.085 [3.975–4.168] | 3.884 [3.853–3.893] | 3.942 [3.914–4.057] | -3.50% |
| 4K prefill, input tok/s | 682.65 [643.74–692.61] | 663.23 [658.98–677.83] | 714.60 [683.04–723.50] | 714.30 [702.64–714.77] | +7.70% |
| 4K decode, output tok/s | 59.38 [59.35–61.78] | 60.03 [58.85–60.04] | 62.48 [60.27–65.22] | 62.68 [62.20–63.73] | +4.42% |
| 4K TTFT, s | 6.031 [5.946–6.396] | 6.209 [6.076–6.248] | 5.763 [5.693–6.029] | 5.764 [5.761–5.860] | -7.16% |
| 4K end-to-end, s | 8.055 [7.944–8.253] | 8.247 [8.107–8.324] | 7.621 [7.520–8.071] | 7.778 [7.676–7.788] | -5.69% |
| 30K prefill, input tok/s | 569.31 [556.45–585.10] | 586.71 [582.52–588.64] | 626.02 [621.71–629.31] | 607.62 [595.05–610.22] | +3.56% |
| 30K decode, output tok/s | 37.25 [34.91–37.53] | 38.36 [37.55–38.57] | 39.14 [39.05–39.27] | 37.79 [37.44–38.79] | -1.49% |
| 30K TTFT, s | 53.450 [52.013–54.691] | 51.869 [51.696–52.238] | 48.612 [48.358–48.958] | 50.079 [49.870–51.139] | -3.45% |
| 30K end-to-end, s | 56.756 [55.742–58.461] | 55.601 [55.450–56.073] | 52.291 [51.466–52.626] | 53.581 [53.322–54.658] | -3.63% |
| 4K cache hit prefill, input tok/s | 21.52 [18.41–21.95] | 22.11 [18.32–22.56] | 22.80 [21.98–23.76] | 22.61 [21.83–23.66] | +2.24% |
| 4K cache hit decode, output tok/s | 54.30 [51.51–58.97] | 58.16 [57.76–58.53] | 61.29 [59.87–63.41] | 61.32 [59.54–61.71] | +5.44% |
| 4K cache hit TTFT, s | 0.191 [0.188–0.223] | 0.189 [0.182–0.224] | 0.181 [0.174–0.187] | 0.182 [0.174–0.189] | -3.46% |
| 4K cache hit end-to-end, s | 2.432 [2.236–2.572] | 2.279 [2.261–2.283] | 2.159 [2.095–2.212] | 2.162 [2.159–2.206] | -5.13% |
| Vision prefill, input tok/s | 120.25 [113.99–127.55] | 119.57 [108.97–123.85] | 119.25 [117.11–128.58] | 113.58 [108.76–120.13] | -5.01% |
| Vision decode, output tok/s | 53.75 [53.69–54.63] | 52.98 [52.95–53.54] | 54.12 [54.03–54.89] | 54.71 [54.46–54.84] | +3.26% |
| Vision TTFT, s | 1.469 [1.384–1.564] | 1.476 [1.426–1.620] | 1.482 [1.374–1.511] | 1.555 [1.472–1.663] | +5.31% |
| Vision end-to-end, s | 2.902 [2.814–2.980] | 2.950 [2.875–3.078] | 2.902 [2.799–2.934] | 2.946 [2.886–3.068] | -0.12% |
| Peak global GPU, MiB | 9,938 | 9,317 | 9,344 | 9,224 | -1.00% |
| Peak server RSS, MiB | 6,369 | 6,369 | 6,369 | 6,369 | -0.01% |

The Prism replay's weighted end-to-end median was **1.62% lower** than its
archive. The two envelopes overlap. Short decode increased by 6.94% with
overlapping block ranges. The 4K prefill median decreased by 2.85%, while
30K prefill increased by 3.06%. Both prefill ranges overlap. The 30K decode
median increased by 2.97%, with the block ranges narrowly separated.

P01's weighted end-to-end median was **3.78% lower** than fresh Prism,
compared with **7.06% lower** for the two archives. On the fresh Prism
scale, the envelopes are 0.9804–1.0182 for Prism and 0.9517–0.9816 for P01.
The largest clear text gain is at 4K, where P01 prefill improved by 7.70%
and end-to-end latency fell by 5.69%, with separated block ranges. The 30K
end-to-end ranges are also separated, with a 3.63% lower median. At 30K,
P01's decode rate was 1.49% lower with overlapping ranges. Vision
end-to-end medians are within 0.12%. P01's Vision TTFT median was 5.31%
higher with overlapping ranges. The replays took place in separate
sessions on the same day. The comparison is descriptive and unpaired.

All four arms matched on timed output text, reasoning, finish reasons,
usage, cache counters and draft counters. The new Prism run passed both
long-context retrievals, the nine API checks, both image checks and the
tool round trip. The global GPU peaks include desktop use. Prism idle
usage was 1,170 MiB in the replay and 1,595–1,753 MiB in the archive. P01
idle usage in its replay was 792–1,077 MiB. The measurement therefore
does not isolate a difference in engine memory allocation.

## Evidence

Raw manifests, streams, telemetry and qualification results are under
`results/prism-baseline-verification-20261202T080630Z/`. The
`compare-replays.py` audit reused the canonical stream and identity
validators for the four arms. It checked the raw file hashes and attached
the per-block metrics, ranges, and evidence identities to
`verification.json`.

| Artifact | SHA256 |
|---|---|
| `text/evidence-index.json` | `feea38955ce1ff759ef26584491ecbca33fa7a8fa065901cef604cf1ef370d36` |
| `vision/evidence-index.json` | `54dfdbaf288eb89fe6e06b337395402e0800c406cce1507e460db16bbd061ad7` |
| `verification.json` | `31ba85c4117b0ff7a42203395b6c9cc4e6ff4533a39cd56eea24377a49859a06` |

On the same idle GPU host, replay the archived image with the same runner
used for P01 and these arguments.

```sh
image=sha256:011a682412ffa20e58ed4c185d62e41bc1d66b2f35b1b1059561f93f89bbf4d8
plans=data/research/llm-engine-reference-v1
out="results/prism-baseline-verification-$(date -u +%Y%m%dT%H%M%SZ)"
python3 -B tests/run-llm-engine-reference.py --image "$image" \
    --vision-plan "$plans/vision-plan.json.gz" --output "$out/vision"
python3 -B tests/run-llm-engine-reference.py --image "$image" \
    --plan "$plans/plan.json.gz" --output "$out/text"
```
