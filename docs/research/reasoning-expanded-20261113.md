# Expanded 120-task reasoning evaluation

Six unchanged configurations were evaluated on 40 easy, 40 medium and 40 hard
original benchmark tasks. Every earlier development task remains included.
The additional tasks are the previously frozen holdout60, now consumed as
development data. No prompts, answers, grading rules or difficulty labels changed.
Each tier contains 12 HumanEval, 12 MATH-500, four GSM8K, eight BBH and four ARC tasks.
MATH uses published levels; other difficulty labels use the original structural rubrics.

## Full suite comparison

Generated tokens include reasoning and visible answers across every attempt, counted once.
Time is the sum of measured task generation wall times, including controller overhead and
all attempts; excluded warmups, grading and diagnostic retokenization are outside it.
The 60-task figures are the entire previous matched first cohort. Larger totals
should be compared within suite size; per-task means and nested subsets follow.

| Configuration | Correct /60 | Generated /60 | Seconds /60 | Correct /120 | Generated /120 | Seconds /120 |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 56/60 | 48,925 | 877.01 | 114/120 | 96,443 | 1832.08 |
| bounded-delimiter | 57/60 | 38,043 | 658.04 | 115/120 | 83,706 | 1538.83 |
| bounded-fallback-margin12 | 57/60 | 35,557 | 616.08 | 113/120 | 83,745 | 1624.22 |
| bounded-fallback-margin12-64 | 57/60 | 35,733 | 615.21 | 114/120 | 84,548 | 1626.90 |
| bounded-fallback-margin12-128 | 57/60 | 35,358 | 633.27 | 115/120 | 80,386 | 1538.91 |
| bounded-live-continuation | 54/60 | 25,202 | 480.32 | 108/120 | 55,169 | 1090.38 |

## Nested task cohorts

The repeated60 and added60 are subsets of the single 120-task run, not separately timed runs.

| Configuration | Repeated60 correct | Added60 correct | Tokens/task 60 → 120 | Seconds/task 60 → 120 | Normal /120 |
|---|---:|---:|---:|---:|---:|
| baseline | 56/60 | 58/60 | 815.42 → 803.69 | 14.617 → 15.267 | 118/120 |
| bounded-delimiter | 57/60 | 58/60 | 634.05 → 697.55 | 10.967 → 12.824 | 119/120 |
| bounded-fallback-margin12 | 57/60 | 56/60 | 592.62 → 697.88 | 10.268 → 13.535 | 119/120 |
| bounded-fallback-margin12-64 | 57/60 | 57/60 | 595.55 → 704.57 | 10.253 → 13.558 | 119/120 |
| bounded-fallback-margin12-128 | 57/60 | 58/60 | 589.30 → 669.88 | 10.554 → 12.824 | 119/120 |
| bounded-live-continuation | 54/60 | 54/60 | 420.03 → 459.74 | 8.005 → 9.087 | 120/120 |

## Paired comparison against bounded-delimiter

| Configuration | Generated saved | Time saved | Paired losses | Paired wins |
|---|---:|---:|---:|---:|
| bounded-fallback-margin12 | -0.05% | -5.55% | 2 | 0 |
| bounded-fallback-margin12-64 | -1.01% | -5.72% | 1 | 0 |
| bounded-fallback-margin12-128 | 3.97% | -0.01% | 0 | 0 |
| bounded-live-continuation | 34.09% | 29.14% | 8 | 1 |

## Interpretation

Interval128 matches bounded-delimiter at 115/120 with no paired losses or wins,
using 80,386 rather than 83,706 generated tokens (3.97% fewer). Its measured
1538.912 task seconds are effectively identical to bounded at 1538.833 seconds.
This is a token reduction without an observed total-latency improvement.
Exploratory paired 95% bootstrap intervals are 0.25–8.56% for token saving
and -4.29–4.50% for time saving. Reused development data and selection prevent
confirmatory interpretation; the latency interval includes zero.
Against the original baseline, interval128 saves 16.65% generated tokens and
16.00% measured task time, with one gained answer and no paired losses.
The 50% generation target remains unmet; population quality tolerance is unproven.

Dense margin12 loses two bounded-correct mathematical answers; interval64 loses
one. Their earlier 60-task quality result did not transfer to the additional tasks.
For intermediate_algebra/362, dense/64 use 7966 tokens and are wrong, while
interval128 uses 3642 and is correct. A premature reasoning transition can
spill work into a much longer visible answer; shorter reasoning alone is insufficient.

Live continuation scores 108/120 despite 120 normal completions. Relative to
bounded it has eight paired losses and one win, fixing HumanEval/132 while
introducing other errors. Eliminating cap failures is not quality preservation.

Both bounded and interval128 use 37,673 first-attempt tokens in 120 calls.
Those HTTP windows take 715.124 and 749.561 seconds respectively. Their 21
retry windows take 823.574 and 789.237 seconds. The slower shared first phase
offsets the faster retry phase in this sequential sample. This decomposition
does not identify a cause or establish a counterfactual runtime improvement.

Length-capped tasks remain in scores and costs. Full declared-task coverage
and raw-cost replay are checked separately from the stricter normally-completed
run audit, which rejects arms containing capped responses. All strict-audit
outcomes are retained in `final-audits.json`; no capped task is discarded.

The separate [synthetic suite](synthetic-reasoning-60.md) provides 60 authored
in-sample probes for further stopping/cap-recovery development. It is not
included in these original-benchmark scores.

## Protocol and limits

The same image, container, model, CUDA0, MTP-2 and 32,000-token slot were used.
Every arm ran its own 15 excluded family/difficulty warmups; controllers also
retained the existing excluded priming request. Runs were sequential, with no
concurrent benchmark inference. Medium thinking, seed 4711, temperature zero,
prefix caching, controller budget 128 and completion cap 8192 were retained.
The shared request deadline is 240 seconds per task. The doubled suite has a
2380-second client deadline and 2390-second outer timeout; the old 60-task
wrapper is unchanged. All capped or wrong answers remain charged and scored.

An infrastructure restart killed the initial queue supervisor during baseline
warmups. The owned worker continued; a persistent supervisor reattached without
restarting or dropping any measured task.

These are nested, reused development data and exploratory multiple comparisons.
120 tasks cannot establish a population quality tolerance of 0.5 percentage points.
Sequential timing does not isolate order, thermal or host load effects.
Prompt/cache usage, all raw generated costs, per-task and per-attempt timings,
native stop/checkpoint counters, paired bootstrap intervals, exact McNemar tests
and GPU telemetry remain in the checksum-bound metadata. Nonstreaming TTFT is unknown.

Full statistics: `data/research/strategic-20261113-120/statistics.json`.
Nested comparison: `data/research/strategic-20261113-120/comparison-60-120.json`.
Raw evidence: `results/strategic-20261113-120/` (local, ignored).
