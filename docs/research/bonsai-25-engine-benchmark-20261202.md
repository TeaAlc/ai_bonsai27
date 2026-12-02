# Bonsai 2.5 engine benchmark · December 2, 2026

Experimental P01.1 finished the suite faster in all four pairs, with a
median paired time saving of 4.90%. The largest phase gain was 30K decode,
up 13.15%. Vision time to first token rose 5.04%. All 84 timed requests per
engine passed their checks. Both engines failed the same separate
exact-format probe.

## Runtime and workload

Standard runs used Prism llama-server for SM120. Experimental runs used the
packaged Bonsai-Inference P01.1 selected by `--experimental`. Both ran from
image `sha256:858eb5910049381dab4d5bc2d16341df3568c68127efd2220316d94fc198066d`
on the WSL2 RTX 5070 Ti Laptop GPU with driver 617.14. Both used Bonsai 2.5
27B PTQ1_0 MTP, the same CPU BF16 vision projector, CUDA0 for all language
model state, Flash Attention, MTP depth 2, and q8_0 main and draft K/V. The
context was 32,000 tokens with one slot, logical batch 2,048, and microbatch
512. Request settings used medium reasoning, temperature 0, and a fixed seed.
The two `llama-server` launchers had identical bytes. The process library
maps confirmed that each loaded its own server implementation and CUDA
library.

The engine order alternated across pairs. Each engine started a fresh
container for Vision and another one for text. Every shape had its own
excluded warmups. The [v1 protocol](llm-engine-reference-v1.md)
defines the request fixtures and measurement boundaries. Native prefill and
decode come from server timing counters. TTFT and end-to-end use the same
client clock and end at the first nonempty generated SSE delta and `[DONE]`,
respectively. Vision TTFT includes receipt, preprocessing, and encoding of
the inline image. This run records these stages together in TTFT. Cache-hit
prefill measures only the four newly processed input tokens.

The paired score is the relative reduction in the sum of measured request
latencies in each pair. The suite total adds measured request latencies
across all blocks. Both calculations exclude container startup,
warmups, cache primes, and separate qualification requests.
Workload tables report the median and observed range of the per-block
medians. Global VRAM includes the desktop and is sampled at roughly one
second intervals.

## Warmed performance

Bracketed values show the observed range of block medians.

| Workload | Mode | Requests | Prefill (tok/s) | Decode (tok/s) | TTFT (s) | End to end (s) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Short text | Standard | 24 | 99.59 [95.74–100.75] | 53.80 [51.91–54.12] | 0.22 [0.21–0.23] | 3.79 [3.75–3.91] |
| Short text | Experimental | 24 | 95.41 [93.33–105.37] | 56.08 [54.58–57.34] | 0.23 [0.21–0.25] | 3.65 [3.56–3.73] |
| 4K text, uncached | Standard | 12 | 688.22 [664.03–712.04] | 58.67 [56.61–61.33] | 5.98 [5.79–6.20] | 8.48 [8.32–8.74] |
| 4K text, uncached | Experimental | 12 | 699.18 [693.19–741.22] | 61.63 [61.20–61.98] | 5.89 [5.56–5.94] | 8.27 [7.93–8.31] |
| 30K text, uncached | Standard | 12 | 568.94 [421.66–597.26] | 36.92 [21.29–37.99] | 53.49 [50.95–72.16] | 57.34 [54.79–79.26] |
| 30K text, uncached | Experimental | 12 | 597.44 [588.69–620.15] | 41.78 [41.08–43.70] | 50.94 [49.07–51.70] | 54.37 [52.30–55.13] |
| 4K text, cache hit | Standard | 12 | 21.20 [17.88–21.72] | 58.45 [57.00–60.28] | 0.19 [0.19–0.23] | 2.69 [2.65–2.75] |
| 4K text, cache hit | Experimental | 12 | 19.51 [18.60–22.10] | 61.38 [60.02–63.92] | 0.21 [0.19–0.22] | 2.60 [2.51–2.65] |
| Vision | Standard | 24 | 94.32 [54.23–107.27] | 51.30 [50.37–53.95] | 1.88 [1.66–3.25] | 3.41 [3.10–4.80] |
| Vision | Experimental | 24 | 89.39 [82.20–102.00] | 52.36 [49.35–54.78] | 1.98 [1.73–2.15] | 3.46 [3.33–3.59] |

| Pair | Order | Standard (s) | Experimental (s) | Experimental time saved |
| ---: | --- | ---: | ---: | ---: |
| 1 | Standard → Experimental | 239.81 | 232.39 | +3.10% |
| 2 | Experimental → Standard | 310.49 | 235.04 | +24.30% |
| 3 | Standard → Experimental | 248.49 | 240.45 | +3.24% |
| 4 | Experimental → Standard | 259.57 | 242.55 | +6.56% |
| **All** | | **1058.36** | **950.43** | **+10.20%** |

The suite time saving is 4.90% at the paired median, with a range of
3.10–24.30%. Pair 2 contributes most of the difference in the raw totals.
Its standard 30K requests took 72.20–82.65 seconds each. Median GPU
utilization during those requests ranged from 88.5% to 93.0%, with sampled
lows of 3–8%. The cause is unconfirmed. Keeping only pairs 1, 3 and 4 as
a sensitivity check gives a 3.24% paired median and totals of 747.87 and
715.39 seconds. The Vision and cache-hit time-to-first-token medians
exceeded the protocol's 3% regression threshold. Their observed block
ranges overlap.

Global VRAM peaked at 9,699 MiB on standard and 9,649 MiB on experimental.
Global idle VRAM across the starts ranged from 1,286 to 1,475 MiB. Both
engines accepted 7,132 of 9,188 MTP draft tokens in timed requests.

## Correctness

Every timed case, excluded warmup, cache prime, and the 16K and 31K
retrievals passed their respective oracles for both engines. Matched timed
requests produced identical reasoning, visible answers, finish reasons,
token counts, and MTP counters. All 24 timed Vision queries per engine
identified the image correctly.

Both engines scored 8/9 on the separate API quality suite in every block.
The modular-inverse probe requires the visible answer to be exactly `15`.
Both returned `15` and included a derivation in the visible response. The
launcher evidence indexes retain the resulting failed qualification status
for each text block. The timing comparisons use the verified request
reports and preserve those qualification failures.

The failed probe stopped the launcher's qualification sequence. Both engines
passed the two standalone non-streaming Vision cases and the full tool-result
round trip in separate containers after timing was complete. Evidence for
these checks is under `quality-completion/` within the raw host results.

## Reproduction and evidence

Run the [reference launcher](../../tests/run-llm-engine-reference.py) with
`--model-generation 2.5 --image IMAGE_ID --repetitions 1` and a unique
`--output` directory for each track. Use `--plan
data/research/llm-engine-reference-v1/plan.json.gz` for text and
`--vision-plan data/research/llm-engine-reference-v1/vision-plan.json.gz` for
Vision. Add `--experimental` for P01.1. Start with standard then experimental,
reverse the order in pair two, and repeat those orders in pairs three and four.

The raw host evidence is in `results/bonsai25-engine-benchmark-20261202T162929Z/`.
Each text and Vision track has an evidence index, an executable and weight
inventory, GPU samples, and timestamped SSE and usage records.
[Retained block metrics and evidence hashes](../../data/research/llm-engine-reference-v1/bonsai25-engine-comparison-20261202.json)
