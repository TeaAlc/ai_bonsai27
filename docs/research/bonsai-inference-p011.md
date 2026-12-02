# P01.1 three-query q8_0 attention

P01.1 derives from the selected P01 runtime and adds a three-column SM120
vector Flash Attention dispatch for the measured single-sequence Bonsai 2
shape. The dispatch threshold is 512 occupied KV cells, including the current
microbatch, before cache padding.

The graph gate follows the attention shape, so three-token text prefill tails
can qualify as well as MTP verification batches. Image embedding microbatches
retain the original dispatch. The P01.1 native build profile is pinned on the
candidate branch. The selected P01 source stays on `bonsai-inference`, with its
original image saved as `localhost/bonsai-inference:p01`.

The hypothesis is that sharing one tile across all three verification queries
reduces decode time for the 4K and 30K cases. Short decode, prefill and CPU
Vision stages should remain within the observed P01 block variability.
Qualification requires matching deterministic outputs and token counters,
passing the protocol gates, and staying under the existing VRAM cap. A
weighted end-to-end gain within the observed variability is inconclusive.

Run the frozen reference text and Vision plans with three blocks each and
their prescribed excluded warmups. Compare with the saved P01 and original
Prism measurements using the existing request and identity audits.

An independent Sol-6.2-Medium review verified the source patch preimages and
the placement of the reuse check after the live KV update. The reviewer
identified the shared build profile and the three-token prefill scope, and
flagged the need to verify the production split count because the standalone
kernel probe fixed the split count for both variants.

## Runtime and reproduction

- Experiment ID `P01.1`. Base commit `2f6ab280c0cab9a63fef31373fc32e77fd080507`.
  Measured variant commit `df649c9354a90954baf39e7c38406ce5c91ec5ed`.
- Image `sha256:7ea4cae62ecbd469df11227ecd7016b2423976b1e3603ef60daa7a64402086ce`.
  The local opt-in tag is `localhost/bonsai-inference:p01.1`.
  The native build manifest has SHA-256
  `eea1931e645f6bbbb98ab191bb4fb71487212c5f251f0606dd1fb5ccc93a73fa`.
- WSL2, RTX 5070 Ti Laptop GPU and NVIDIA driver 617.14. Bonsai 2 27B
  PTQ1_0 MTP Lean, CUDA0 for language inference, BF16 Vision on the CPU,
  `q8_0` main and draft K/V, two MTP proposals, Flash Attention, 32,000
  context tokens, batch 2,048, microbatch 512 and batch invariance enabled.
- Raw runs, build receipt, comparison scripts and supplemental diagnostics
  live in `results/p011-full-benchmark-20261202T084912Z/`. The captured
  idle-check wrapper delegates to the canonical runner with three fresh
  containers per track. Before each block it confirms AC power, four idle
  GPU samples and no other Podman containers or CUDA compute processes.

```bash
evidence=results/p011-full-benchmark-20261202T084912Z
work="results/p011-rerun-$(date -u +%Y%m%dT%H%M%SZ)"
plan=data/research/llm-engine-reference-v1
image=sha256:7ea4cae62ecbd469df11227ecd7016b2423976b1e3603ef60daa7a64402086ce
python3 -B "$evidence/wait-for-idle-reference.py" --image "$image" \
  --vision-plan "$plan/vision-plan.json.gz" --output "$work/vision"
python3 -B "$evidence/wait-for-idle-reference.py" --image "$image" \
  --plan "$plan/plan.json.gz" --output "$work/text"
python3 -B "$evidence/audit-p011.py" "$work"
```

The `run-full.sh` copy in the evidence directory records the invocation of the
selected-reference comparator and the separate 8,192-token, CUDA-trace and
Vision diagnostics.
The comparison uses the stored P01 and Prism llama-server blocks and their
earlier same-day replays. The candidate had its own sequential session.
The local `latest` and `1.8.0` tags resolve to the archived P01 image.
The native build used `./tools/build-bonsai-inference-backend.sh` and
`./image_build.sh --bonsai-inference` in that order. The reasoning sampler
and UTF-8 build tests and the local native-build, backend-packaging,
build-snapshot, config, benchmark-evidence, benchmark-comparison and
Blackwell-source checks passed.

## Measurement points

The [reference protocol](llm-engine-reference-v1.md) defines native prefill
from the start of slot prompt processing through sampling the first token.
The rate counts only newly processed input tokens, including Vision embeddings
on image requests. Cache-hit prefill therefore measures only the remaining
suffix. Native decode starts at that first token and ends at the server's
last timed generation step. The numerator excludes the first token and counts
accepted output tokens. Streaming TTFT starts just before the client opens the
request and stops at the first nonempty reasoning or content event. Vision
TTFT includes the image upload and processing. E2E ends at the SSE `[DONE]`
event. GPU memory is sampled globally and server RAM is the resident
high-water mark. Startup to health is measured separately.

The weighted E2E profile uses 35% short text, 35% uncached 4K, 15% uncached
30K and 15% Vision. The cache-hit track is diagnostic. The comparison uses
the median and observed range of the three block medians for each metric.

## Full reference benchmark

The warmed reference runs started on 2026-12-02 at 08:49 UTC and finished at
09:15 UTC. All 63 timing samples passed across six fresh containers, with 45
text and 18 Vision samples. The text test also passed both long-context
retrievals, all nine API quality probes, both separate image probes and the
full tool round trip. All 21 distinct timed cases matched the archived and
replayed P01 and Prism arms in reasoning, visible output, finish reason, API
token and cache counts, and proposed and accepted MTP token counts. All 116
scheduled requests, including warmups, cache primes and the two retrievals,
also matched stored P01 on those fields. The checksum audit replayed the raw
API events and verified runtime identities, weights, request plans and server
parameters.

| Metric | Prism stored | Prism replay | P01 stored | P01 replay | P01 recheck 1 | P01 recheck 2 | P01.1 original | P01.1 run 1 | P01.1 run 2 | P01.1 run 3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Short text prefill (input tok/s) | 96.93 [93.98–105.45] | 101.63 [101.44–107.67] | 102.35 [97.29–105.08] | 100.73 [100.41–107.88] | 101.34 [100.39–104.46] | 99.13 [97.20–101.05] | 101.32 [98.67–102.19] | 101.79 [101.02–105.39] | 95.52 [94.37–99.94] | 101.40 [99.77–102.15] |
| Short text decode (output tok/s) | 46.20 [42.88–51.23] | 49.40 [48.33–50.64] | 52.07 [51.86–52.61] | 51.21 [49.74–51.48] | 48.82 [48.19–50.60] | 48.98 [48.69–49.32] | 49.89 [49.38–50.26] | 50.46 [50.46–50.68] | 49.75 [48.37–50.33] | 49.81 [48.26–49.84] |
| Short text TTFT (s) | 0.226 [0.206–0.245] | 0.217 [0.209–0.218] | 0.217 [0.213–0.224] | 0.222 [0.215–0.227] | 0.220 [0.214–0.223] | 0.225 [0.222–0.229] | 0.220 [0.217–0.225] | 0.216 [0.213–0.217] | 0.244 [0.218–0.245] | 0.219 [0.214–0.222] |
| Short text end to end (s) | 4.386 [3.962–4.689] | 4.085 [3.975–4.168] | 3.884 [3.853–3.893] | 3.942 [3.914–4.057] | 4.131 [3.989–4.185] | 4.123 [4.097–4.147] | 4.061 [4.022–4.087] | 4.004 [3.984–4.007] | 4.064 [4.037–4.169] | 4.090 [4.040–4.173] |
| 4K uncached prefill (input tok/s) | 682.65 [643.74–692.61] | 663.23 [658.98–677.83] | 714.60 [683.04–723.50] | 714.30 [702.64–714.77] | 688.05 [674.58–697.12] | 695.54 [692.83–730.55] | 698.11 [619.76–701.52] | 699.09 [685.49–701.18] | 699.40 [681.52–710.33] | 688.33 [682.08–716.10] |
| 4K uncached decode (output tok/s) | 59.38 [59.35–61.78] | 60.03 [58.85–60.04] | 62.48 [60.27–65.22] | 62.68 [62.20–63.73] | 59.68 [59.22–60.62] | 59.13 [58.73–63.91] | 63.21 [62.33–67.02] | 63.18 [61.49–64.76] | 61.54 [59.93–62.69] | 62.07 [59.79–64.20] |
| 4K uncached TTFT (s) | 6.031 [5.946–6.396] | 6.209 [6.076–6.248] | 5.763 [5.693–6.029] | 5.764 [5.761–5.860] | 5.984 [5.906–6.104] | 5.923 [5.638–5.945] | 5.900 [5.870–6.645] | 5.891 [5.872–6.007] | 5.888 [5.798–6.042] | 5.982 [5.753–6.037] |
| 4K uncached end to end (s) | 8.055 [7.944–8.253] | 8.247 [8.107–8.324] | 7.621 [7.520–8.071] | 7.778 [7.676–7.788] | 8.067 [7.933–8.089] | 7.855 [7.758–7.981] | 7.804 [7.684–8.468] | 7.828 [7.756–7.971] | 7.847 [7.787–8.084] | 7.948 [7.654–8.078] |
| 30K uncached prefill (input tok/s) | 569.31 [556.45–585.10] | 586.71 [582.52–588.64] | 626.02 [621.71–629.31] | 607.62 [595.05–610.22] | 600.31 [596.55–604.97] | 599.83 [577.05–605.10] | 603.86 [600.55–606.76] | 601.48 [591.56–608.23] | 589.81 [588.73–599.60] | 588.14 [585.09–599.32] |
| 30K uncached decode (output tok/s) | 37.25 [34.91–37.53] | 38.36 [37.55–38.57] | 39.14 [39.05–39.27] | 37.79 [37.44–38.79] | 38.39 [37.18–38.88] | 37.61 [37.25–37.96] | 41.67 [41.51–42.13] | 42.07 [41.62–42.21] | 41.50 [41.39–41.54] | 41.65 [41.56–41.69] |
| 30K uncached TTFT (s) | 53.450 [52.013–54.691] | 51.869 [51.696–52.238] | 48.612 [48.358–48.958] | 50.079 [49.870–51.139] | 50.692 [50.302–51.014] | 50.731 [50.298–52.739] | 50.396 [50.160–50.672] | 50.590 [50.040–51.445] | 51.601 [50.757–51.696] | 51.742 [50.781–52.016] |
| 30K uncached end to end (s) | 56.756 [55.742–58.461] | 55.601 [55.450–56.073] | 52.291 [51.466–52.626] | 53.581 [53.322–54.658] | 54.444 [54.005–54.801] | 54.533 [53.771–56.134] | 53.554 [53.379–53.935] | 53.737 [53.369–54.824] | 54.606 [54.147–55.163] | 55.135 [54.236–55.441] |
| 4K cache hit prefill (input tok/s) | 21.52 [18.41–21.95] | 22.11 [18.32–22.56] | 22.80 [21.98–23.76] | 22.61 [21.83–23.66] | 22.07 [18.36–22.66] | 21.62 [20.91–22.29] | 21.35 [18.39–22.23] | 21.85 [21.28–23.00] | 20.73 [15.95–21.10] | 22.88 [21.91–22.96] |
| 4K cache hit decode (output tok/s) | 54.30 [51.51–58.97] | 58.16 [57.76–58.53] | 61.29 [59.87–63.41] | 61.32 [59.54–61.71] | 58.73 [58.34–60.70] | 59.11 [57.77–61.10] | 61.99 [61.92–64.53] | 62.05 [61.01–62.14] | 61.51 [59.96–62.38] | 61.01 [60.27–61.12] |
| 4K cache hit TTFT (s) | 0.191 [0.188–0.223] | 0.189 [0.182–0.224] | 0.181 [0.174–0.187] | 0.182 [0.174–0.189] | 0.187 [0.182–0.226] | 0.192 [0.186–0.196] | 0.194 [0.186–0.227] | 0.189 [0.180–0.195] | 0.199 [0.197–0.257] | 0.181 [0.180–0.188] |
| 4K cache hit end to end (s) | 2.432 [2.236–2.572] | 2.279 [2.261–2.283] | 2.159 [2.095–2.212] | 2.162 [2.159–2.206] | 2.263 [2.253–2.269] | 2.244 [2.166–2.289] | 2.151 [2.102–2.155] | 2.139 [2.127–2.166] | 2.224 [2.171–2.229] | 2.180 [2.160–2.187] |
| Vision prefill (input tok/s) | 120.25 [113.99–127.55] | 119.57 [108.97–123.85] | 119.25 [117.11–128.58] | 113.58 [108.76–120.13] | 118.01 [110.13–125.26] | 90.85 [83.59–93.50] | 109.55 [96.48–118.28] | 124.31 [122.45–126.05] | 103.11 [98.45–104.08] | 99.94 [94.34–108.27] |
| Vision decode (output tok/s) | 53.75 [53.69–54.63] | 52.98 [52.95–53.54] | 54.12 [54.03–54.89] | 54.71 [54.46–54.84] | 54.07 [54.03–54.55] | 53.55 [52.64–53.65] | 54.35 [52.56–55.70] | 54.16 [53.94–54.21] | 52.65 [52.55–53.45] | 53.33 [52.79–54.24] |
| Vision TTFT (s) | 1.469 [1.384–1.564] | 1.476 [1.426–1.620] | 1.482 [1.374–1.511] | 1.555 [1.472–1.663] | 1.496 [1.410–1.605] | 1.942 [1.909–2.110] | 1.647 [1.496–1.846] | 1.420 [1.401–1.443] | 1.718 [1.696–1.802] | 1.767 [1.632–1.873] |
| Vision end to end (s) | 2.902 [2.814–2.980] | 2.950 [2.875–3.078] | 2.902 [2.799–2.934] | 2.946 [2.886–3.068] | 2.940 [2.839–3.023] | 3.364 [3.349–3.483] | 3.112 [2.966–3.228] | 2.837 [2.829–2.880] | 3.226 [3.156–3.247] | 3.227 [3.106–3.294] |
| Peak global GPU (MiB) | 9,938 | 9,317 | 9,344 | 9,224 | 9,876 | 9,558 | 9,323 | 9,422 | 9,418 | 9,439 |
| Peak server RSS (MiB) | 6,369 | 6,369 | 6,369 | 6,369 | 6,369 | 6,369 | 6,369 | 6,369 | 6,369 | 6,369 |
| Startup to healthy (s) | 9.03 [6.83–9.05] | 7.86 [6.75–9.08] | 7.99 [7.96–8.94] | 9.05 [6.80–9.24] | 7.88 [6.95–9.25] | 8.01 [6.84–8.07] | 9.02 [6.84–9.04] | 7.95 [7.95–8.06] | 7.93 [6.90–8.08] | 8.01 [6.91–9.21] |

The 11,600 MiB memory gate passed. Startup timings are sequential container
startup diagnostics and include host cache effects.

### Original run

P01 remains the selected engine. With each comparison normalized to its own
reference group medians, P01.1's weighted E2E was 3.87% slower than stored P01
and 2.00% slower than the same-day P01 replay. The observed envelopes against
stored P01 were 0.985–1.024 for P01 and 1.022–1.079 for P01.1. The comparator
also flagged the short-text (+4.53% latency) and Vision (+7.22% latency) tracks
against its 3% ceiling. Its automatic promotion rule was false.

P01.1 decoded the 30K case 6.46% faster than stored P01 and 10.26% faster than
its replay. Prefill at 30K was 3.54% slower than stored P01 and 0.62% slower
than the replay. The 30K end-to-end time was 2.41% above stored P01 and within
0.05% of the replay. The 4K case gained 1.17% in decode versus stored P01 while
losing 2.31% in prefill. The CPU Vision stage measurements below are diagnostic.
Separate sessions leave the source of the observed Vision slowdown unresolved.

Versus stored Prism llama-server, P01.1 was 3.45% faster on the weighted E2E
profile and 11.85% faster in 30K decode. Versus the Prism replay, the gains
were 1.82% and 8.62%. The weighted envelopes overlapped in both comparisons.
Vision E2E was 7.23% slower than stored Prism and 5.49% slower than its replay.

### Three repeat sessions

The repeats on 2026-12-02 reused the same image, frozen plans, launch
arguments, warmups and idle checks. Each session used three fresh text
containers and three fresh Vision containers. All 189 additional timed
requests passed, along with the long-context retrievals, API quality probes
and tool round trip in each session. The raw event audit again found
identical reasoning, text, finish reasons and token counts on all 21 distinct
timed cases against the four comparison arms. The token checks include
prompt, completion, cache, proposed MTP and accepted MTP counts. All 116
scheduled requests in each repeat also matched the original P01.1 session
on these fields. New peak global GPU use was 9,439 MiB against the
11,600 MiB cap.

The weighted E2E changes below use the saved reference medians. Positive
percentages mean higher latency. The parentheses show the weighted bounds
constructed from the minimum and maximum block median in each group.

| Candidate | Prism stored | Prism replay | P01 stored | P01 replay | P01 recheck 1 | P01 recheck 2 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| P01.1 original | -3.45% (0.949–1.004) | -1.82% (0.966–1.019) | +3.87% (1.022–1.079) | +2.00% (1.003–1.059) | -1.11% (0.973–1.027) | -2.15% (0.963–1.017) |
| P01.1 run 1 | -5.16% (0.942–0.960) | -3.55% (0.958–0.976) | +2.11% (1.014–1.033) | +0.26% (0.996–1.015) | -2.83% (0.965–0.983) | -3.70% (0.957–0.975) |
| P01.1 run 2 | -2.36% (0.967–0.998) | -0.74% (0.983–1.014) | +4.99% (1.040–1.073) | +3.11% (1.021–1.054) | -0.02% (0.990–1.022) | -1.13% (0.979–1.011) |
| P01.1 run 3 | -1.57% (0.959–1.001) | +0.06% (0.975–1.017) | +5.85% (1.032–1.076) | +3.95% (1.013–1.057) | +0.80% (0.982–1.025) | -0.30% (0.972–1.014) |

P01 remains the reference. The three repeat medians were 2.11–5.85% slower
than stored P01 and 0.26–3.95% slower than its replay. Across all four
P01.1 sessions the median of the session deltas was +4.43% versus stored
P01 and +2.56% versus its replay. Run 1 overlaps both P01 envelopes.
Run 2 is above both. Run 3 is above stored P01 and overlaps its replay.
Against stored Prism, all three repeat medians were faster by 1.57–5.16%.
Against replayed Prism, the repeat medians ranged from 3.55% faster to
0.06% slower.

- **30K decode** reproduced the gain in all three sessions. Session medians
  were 41.50–42.07 tok/s versus 39.14 for stored P01. The repeat block range
  was 41.39–42.21 tok/s, above the 39.27 tok/s maximum block median of stored
  P01. The lower prefill throughput outweighed this gain in 30K E2E in all
  three sessions against both P01 arms.
- **Short text** decoded at 49.75–50.46 tok/s across the three session
  medians, below 52.07 for stored P01 and 51.21 for the replay. The short
  text shapes stay below the 512-cell dispatch threshold. The archived
  P01 session had a higher sampled median SM clock during short decode
  (1,590 MHz versus 1,507–1,537 MHz in the repeats).
- **Vision** TTFT varied from 1.420 to 1.767 s with the same P01.1 image.
  Run 1 improved on both P01 session medians, while runs 2 and 3 were
  slower. The sampled median GPU temperature during Vision TTFT was 64 °C
  in run 1 and 75–76 °C in runs 2 and 3. Vision encoding runs on the CPU.
  This telemetry describes session conditions. The separate sessions
  leave the causes of the Vision and short-text differences unresolved.

### Two further P01 rechecks

The user requested two more P01 sessions to check whether the archived
comparison overstated the performance gap. Both sessions use the archived
P01 image `sha256:6e368e0761d7abd4c548d99707e4080ee75916b0291425dd4ba8f0bc5ff69efa`
from runtime commit `3fb2ef4397c824fc9b5537a7bd714cdc816cf692`. The two
P01 recheck columns use the same frozen plans, launch arguments and
excluded warmups as the P01.1 repeats. Each recheck starts nine separate
containers, three per track. The primary profile includes 45 timed text
requests and 18 timed Vision requests per session. The exact 8,192-token
supplement adds 18 timed requests per session. All 162 timed requests
passed. Each primary session also matched the archived P01's signatures
for all 116 scheduled requests, including warmups, cache primes and
retrievals. The supplemental checks matched timed completions, reasoning,
usage and MTP counters to the archived threshold control.

With the same P01 image, weighted E2E increased by 1.84% in the earlier
replay, 5.08% in recheck 1 and 6.25% in recheck 2 relative to the archived
session. The respective observed intervals on that scale were 1.007–1.039,
1.025–1.062 and 1.053–1.081 for the three later sessions. At 30K, prefill
fell from 626.02 input tok/s in the archived session to 600.31 and 599.83
in the two rechecks. Vision TTFT was 1.496 s in recheck 1 and 1.942 s in
recheck 2. Short text contributed 2.22 and 2.15 percentage points of the
weighted difference versus the archived session. The next largest
contribution came from uncached 4K in recheck 1 (2.05 points) and Vision
in recheck 2 (2.39 points). The sampled median one-minute host load
during Vision TTFT was 4.71 and 6.19, and median GPU temperature was
64 °C and 76 °C. Both rechecks passed the 11,600 MiB memory gate, with
9,876 MiB and 9,558 MiB peak global GPU use in the primary profile.

Using recheck 1 as the denominator, the P01.1 session medians range from
2.83% faster to 0.80% slower. Using recheck 2, all four are faster by
0.30–3.70%. The weighted intervals overlap in seven of the eight pairwise
comparisons. The exception is P01.1 run 1 versus P01 recheck 2. These
intervals describe the observed block medians, with each pair normalized
to the P01 session's group medians. The ranking depends on the P01
session used for comparison. Across all measured sessions, 30K decode
was 41.50–42.07 tok/s on P01.1 and 37.61–39.14 tok/s on P01. The tests
used separate sequential sessions, so the cause of the weighted timing
variation remains unresolved. The archived P01 remains the reference.

### Exact 8,192-token supplement

P01.1 processed the same two fixtures with the same 128-token completion cap
and two MTP proposals as the saved P01 threshold control. Each arm has three
blocks with four excluded warmups and six timed requests per block for this
shape. The original P01 blocks also ran a 128-token input shape before the
8,192-token warmups. All timed completions, reasoning, usage and MTP counters
matched. The original candidate session had higher decode throughput,
slower prefill and an E2E range that overlaps the saved control.

| Metric | P01 stored threshold control | P01 recheck 1 | P01 recheck 2 | P01.1 original | P01.1 run 1 | P01.1 run 2 | P01.1 run 3 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Prefill (input tok/s) | 706.16 [705.97–718.43] | 686.99 [684.81–689.11] | 699.67 [685.89–708.04] | 693.73 [685.30–703.33] | 693.06 [690.03–700.02] | 687.16 [684.48–691.55] | 686.80 [686.49–692.91] |
| Decode (output tok/s) | 47.04 [46.61–47.15] | 45.95 [45.77–46.51] | 46.89 [45.78–47.28] | 48.28 [47.93–49.61] | 48.59 [48.59–49.31] | 48.24 [48.10–48.34] | 48.16 [48.12–48.53] |
| TTFT (s) | 11.614 [11.414–11.617] | 11.937 [11.905–11.976] | 11.722 [11.590–11.956] | 11.822 [11.662–11.967] | 11.833 [11.715–11.887] | 11.934 [11.861–11.981] | 11.941 [11.839–11.951] |
| E2E (s) | 14.307 [14.131–14.366] | 14.714 [14.688–14.737] | 14.373 [14.288–14.775] | 14.383 [14.259–14.602] | 14.486 [14.289–14.544] | 14.592 [14.517–14.621] | 14.533 [14.472–14.543] |

All 54 timed requests in the three P01.1 repeats passed and matched the
stored threshold control's completions, reasoning, usage and MTP counters.
Against that control, every P01.1 repeat decoded faster and had a lower
prefill rate and a higher E2E median. In the two new P01 sessions, the E2E
medians were 14.714 s and 14.373 s. All four P01.1 medians were below the
first and above the second. Their observed block ranges were disjoint from
recheck 1 and overlapped recheck 2. P01.1 decoded faster than both rechecks
in every measured block. The 8,192-token supplement stays outside the
weighted profile.

### CUDA dispatch checks

In a separate GPU trace, the warmed 4K API request used the same 11-way KV
split on both engines. In the stored P01 trace, the main two-column launch
appeared 729 times with a 252.96 µs median. In P01.1, 672 of those launches
used the three-column kernel with a 205.20 µs median. The remaining 57 used
the two-column kernel. The summed duration of all traced q8_0 vector
attention launches was 198.65 ms on P01 and 162.66 ms on P01.1. These times
come from one warmed profiled request per arm. The unprofiled 4K workload in
the primary benchmark gained 1.17% in decode throughput against stored P01.

A boundary test reused a prefix of exactly 508 or 509 tokens, processed
three new text tokens and requested a single output token. All three repeats
per shape, including two excluded warmups, recorded the expected cache and
prefill counts. At 511 occupied cells the trace showed 17 two-column launches.
At 512 it showed 16 three-column launches and one two-column launch. Both
shapes used two KV splits. The one-output test exercises text prefill tails,
and the 4K trace verifies dispatch during the full MTP request.

### Vision stage diagnostic

With runtime logging enabled, one separate candidate block ran four excluded
warmups and six measured requests. Each image produced 144 image tokens.
Median preprocessing was 1.354 ms (1.178–1.931 ms). The CPU BF16 encoder and
projector took a median 1,288.048 ms (1,017.472–2,020.171 ms). The ranges are
over the six recorded requests. The regular timed run used default verbosity
and reports the full 1.647 s median image TTFT. The separate stage block
provides an estimate of the candidate's encoder cost.

### Primary evidence digests

| Artifact | SHA-256 |
| --- | --- |
| `build-receipt.json` | `9f74ab2f7b50b15ae0dacdeb89a7dfca01107c2283feabf405ee6af456cb2c74` |
| `text/evidence-index.json` | `f3c96687630f31466ea46f16ae1fa091bc99563a897c9e34657ca54cf9c35162` |
| `vision/evidence-index.json` | `63186bdf533b616722d7b5a5a17cdac56c5a3587c4593ef262c6b6f89ab4c4ea` |
| `audit.json` | `77e3e254ed14f91675f53c71f940850e9ab2afb80487388a34bbae1ce6ff3418` |
| `selection.json` | `b9d404f8625019dde6965b3a8fa12f41d99f54312c3ba557d7c14b589adbcdbb` |
| `exact-8192/evidence-index.json` | `b07b849802ebe27042aff67f1790bf9cdd9fcfaa19f269226a44c9fe7a7adfec` |
| `exact-8192/comparison.json` | `dae8c446b4ce606190f712900e7a8862038ff240d41bc695048e0c82c844f9a9` |
| `cupti-summary.json` | `fc39512bf11d31c966e6d3ce132f349032bfb01af12bf25ab149c189a99ce2e0` |
| `cupti-boundary-summary.json` | `ada2652bf1114baf4da2243e69a63d6c19baabd2ae52c8bf00c235a0e61f57a7` |
| `vision-stages/evidence-index.json` | `dcc33cf046b1e8f00869d02a92e7dc0040bb2a807c7e993c4ee30015abffe4c9` |
| `vision-stages/stages.json` | `b58c8bc8e92078b5f847c667f0dab6ab72ba454384ac83506588270e80473920` |

### Repeat evidence

The repeat evidence is under `results/p011-repeat-series-20261202T094210Z/`.
The original and all three repeats used the P01.1 variant commit above.
The repeat series ran from 09:42:12 to 11:25:02 UTC. Its 27 container
identities are distinct from each other and from the original run.
The benchmark invocation is captured in `run-series.sh`, run with the
evidence directory as its sole argument. The script runs Vision, text, the
reference audit and the exact 8,192-token supplement in that order for
each numbered repeat. The saved P01 and Prism arms were reused.
`series-summary.json` records the audit, supplement comparison and
evidence-index checksums for each session, along with per-block values and
the weighted ratios. `telemetry-summary.json` summarises telemetry aligned
to the streaming request markers.

| Artifact | SHA-256 |
| --- | --- |
| `run-series.sh` | `9b9089db7fa580c3cb539e15ec7abdf37d5cc5fb4e1d6a54be5874c3077aba32` |
| `series-summary.json` | `f233c2ed464ea496269c9dbb3b5878be60eeb7994362c571a799c680b5a5fa8a` |
| `telemetry-summary.json` | `e0b4a32c95482d5fd73f95a9aa3fb12e39e8cce3e93ab0f13c17ef4bd85bb1e0` |

### P01 recheck evidence

The recheck evidence is under `results/p01-recheck-series-20261202T113539Z/`.
Recheck 1 ran from 11:35:41 to 12:10:11 UTC and recheck 2 from 12:10:11 to
12:44:50 UTC on 2026-12-02. The 18 new container identities are distinct.
The benchmark invocation is captured in `run-series.sh`. Its sole argument
is a fresh output directory containing the captured runner and audit
helpers. Each numbered repeat contains raw requests and responses,
per-block identities, GPU telemetry, and evidence indexes under `text/`,
`vision/` and `exact-8192/`. The text and Vision reference audit is saved
as `audit.json`. `recheck-summary.json` binds the hashes of both audits,
supplement comparisons and evidence indexes to the session summaries.
`telemetry-summary.json` summarises telemetry aligned to request markers
in the primary profile.

| Artifact | SHA-256 |
| --- | --- |
| `run-series.sh` | `5592367ccfb3795ccf818b466ce72491c456b191f98fff4a2bbc82fcd3eddcf9` |
| `recheck-summary.json` | `925b213849eaa358fc9d51eec992051bb4b7da25867ffd5d53f998bd53c6070b` |
| `recheck-comparison.md` | `6ada6d6d9c12857eb9178d97a0101d3848f84cb7fc99080654c428a96229aec6` |
| `telemetry-summary.json` | `1e89ba974ab69c92df441fd94edcb5f930b75f936523ea2a89e7080298487f0d` |
