# Bounded-delimiter follow-up results

Six fixed configurations were measured on all 60 frozen development tasks:
20 easy, 20 medium and 20 hard, with at least six coding tasks in each tier.
The original fixtures, grading functions and isolated coding runner were retained.
The immediate goal was to beat bounded-delimiter128 in generated tokens and
task wall time with at least 57 correct and no newly failed reference tasks.

The three fallback variants meet that first-cohort development gate. The
interval 64 variant was selected by the fixed lowest-total-time rule for a
reverse-order repeat. Its first-cohort lead over dense margin 12 is only 0.88
seconds across 60 tasks and does not establish that it is intrinsically faster.
The continuation variant saves more tokens but introduces three coding errors.

## Complete first cohort

| Configuration | Correct | Generated tokens | Task seconds | Tokens saved vs bounded | Time saved vs bounded | New errors vs bounded |
|---|---:|---:|---:|---:|---:|---:|
| Original policy, fresh baseline | 56/60 | 48,925 | 877.01 | -28.60% | -33.28% | — |
| Bounded-delimiter128, fresh reference | 57/60 | 38,043 | 658.04 | +0.00% | +0.00% | 0 |
| Fallback margin 12, every valid boundary | 57/60 | 35,557 | 616.08 | +6.53% | +6.38% | 0 |
| Fallback margin 12, interval 64 | 57/60 | 35,733 | 615.21 | +6.07% | +6.51% | 0 |
| Fallback margin 12, interval 128 | 57/60 | 35,358 | 633.27 | +7.06% | +3.76% | 0 |
| Same-live-request continuation | 54/60 | 25,202 | 480.32 | +33.75% | +27.01% | 3 |

Generated tokens are actual all-attempt API completion usage, including
reasoning, visible answers and discarded first attempts, counted exactly once.
Prompt/cache tokens remain separate. Task seconds include all HTTP attempts
and controller/retry work; grading, retokenization diagnostics and excluded
warmup time are not included. Every complete
configuration, including its retained warmups, stayed within the 20-minute limit.
The original policy has one known 8,192-token capped response; all other
configurations finish all 60 answers normally. Its fully costed failure remains
in the baseline rather than being removed.

## Historical versus fresh references

| Cohort | Original policy | Bounded-delimiter128 |
|---|---|---|
| Historical single-slot image | 56/60; 48,925 tokens; 941.22 s | 57/60; 38,043 tokens; 654.81 s |
| Fresh single-slot image | 56/60; 48,925 tokens; 877.01 s | 57/60; 38,043 tokens; 658.04 s |

Both references reproduce historical quality and generated counts. Historical
timings are descriptive cross-runtime measurements: the image, cache setting
and warmup protocol differ. Optimization speedups use the fresh matched cohort.

## Reverse-order confirmation

The selected interval 64 candidate was repeated first, then the bounded reference,
each with its own excluded warmups and full 60-task measurement.

| Repeated configuration | Correct | Generated tokens | Task seconds |
|---|---:|---:|---:|
| bounded-fallback-margin12-64 | 57/60 | 35,733 | 614.56 |
| bounded-delimiter | 57/60 | 38,043 | 651.69 |

Repeated reduction: 6.07% generated tokens and 5.70% task time; 0 paired losses.
The fixed development success gate repeats.
Repetition does not supply new quality tasks, remove selection bias or establish
a population-level quality guarantee. Two timing runs do not support a robust
repeated-runtime confidence interval.

## What changed

All fallback arms preserve the bounded first request exactly: native reasoning
budget 128 and a 512-token completion cap. Only an existing public risk/witness
rejection or cap return invokes the original 8,192-token task again, now with
native reasoning-end margin 12 and minimum 64 reasoning tokens. Sparse intervals
64/128 wait for the next valid sentence boundary after that many newly accepted
generated reasoning tokens; prefill does not consume the interval. No benchmark
label or reference answer is available to the policy. MTP 2 remains unchanged.

The continuation arm is one uninterrupted native request, with an observational
soft checkpoint at 512 and a total cap 8192. This preserves model, recurrent, KV,
sampler and parser state. It is mechanically a longer first attempt, not an
external pause/resume implementation or text-prefix reconstruction. A normally
returned public-risk rejection can replay the original task; a capped full
first request is retained as failure. Its theoretical all-call ceiling is 16,384
tokens, versus 8,704 for bounded fallback. Every emitted token is charged.

Continuation introduces failures on HumanEval/130, HumanEval/136 and HumanEval/59.
Its lower cost cannot satisfy the quality gate. Retaining a longer short-reasoning
answer is not sufficient to replace the original-reasoning fallback.

## Measurements and uncertainty

| Configuration | Fallback tasks | p95 task seconds | Measured GPU energy, kJ | Power coverage |
|---|---:|---:|---:|---:|
| Original policy, fresh baseline | 0 | 50.03 | 51.51 | 99.97% |
| Bounded-delimiter128, fresh reference | 9 | 40.55 | 37.65 | 99.82% |
| Fallback margin 12, every valid boundary | 9 | 41.25 | 35.37 | 99.97% |
| Fallback margin 12, interval 64 | 9 | 40.09 | 35.58 | 99.93% |
| Fallback margin 12, interval 128 | 9 | 41.14 | 36.00 | 99.93% |
| Same-live-request continuation | 0 | 14.69 | 27.47 | 99.76% |

GPU energy is an estimate integrating GPU0 board-power samples in covered
measured HTTP windows. It excludes CPU energy and unobserved gaps, does not
subtract idle power and is not whole-system energy. Full telemetry includes
warmups, explicitly excluded from energy windows and primary task totals.

The machine-readable statistics retain per-task outcomes and costs, family and
difficulty aggregates, per-attempt request durations and actual usage, first
versus fallback costs, prompt/cache ratios, server prefill/decode/draft counters,
weighted decode speed and draft acceptance, native diagnostics, checkpoint
partitions, GPU memory/utilization/power/temperature and host load. Nonstreaming
TTFT is unobserved and remains null. Reasoning retokenization is explicitly an
estimate; actual completion usage is authoritative. Native boundary positions
count accepted boundaries, including prefill, not executed sparse checks.

Ten thousand deterministic paired-task bootstrap replicates, stratified by
fixed difficulty, describe exploratory effect uncertainty. Dense and 64 intervals
include zero token/time benefit in their 95% intervals; 128 includes zero token
benefit and both slower/faster task-time effects. Savings are concentrated in
a few long tasks. These intervals resample tasks, not independent runtime
repetitions. Exact McNemar comparisons and paired wins/losses are also retained.
A bootstrap quality interval [0,0] reflects observed concordance, not population
equivalence. Zero observed paired losses is encouraging; a hypothetical IID
95% upper bound at 60 is about 4.87%, and adaptive reuse invalidates confirmatory
coverage. It is not proof of the requested 0.5-percentage-point quality tolerance.

The original 50% generated-token goal remains unmet at the preserved quality.
Development reuse, selecting among variants and sequential configuration order
prevent population or deployment acceptance claims. Independent full benchmarks
and a quality holdout remain necessary before accepting the original target.

## Audit and implementation checks

The image uses one native slot with exactly 32,000 context tokens, medium
reasoning, greedy seed 4711, CUDA 0 state/weights, Flash Attention and q8_0 main/draft
caches. All builds and broad CPU regressions ended before timing collection.
Each configuration was warmed independently; no concurrent inference was run.

The native equivalence probe passed 26 actual API calls, with 6,286 known generated
tokens and zero unknown-cost calls. It checks exact generated token-ID equality
for inert controls and observational checkpoints, Unicode and checkpoint usage
partitions; active probes establish API/phase behavior, not answer quality.
Native tests cover cadence, accepted tokens versus prefill, UTF-8 boundaries,
sampler clone/copy/rollback, repeated apply and unsuccessful checks.

An excluded preliminary diagnostic timed out under an 180-second request limit
with CPU compilation active; one response cost is unknown. It is neither ranked
nor used as a baseline. The final cohort shares a 240-second deadline across all
API attempts for each task. Cache is consistently enabled.

The initial runner acceptance audit mistakenly expected cache=False. After the
cohort ended, the audit was corrected to require the recorded Boolean setting
and reject mismatches; all five completed runs then passed on unchanged indexed
evidence. The failed-screen comparer additionally validates original task prompts
and controls. Baseline remains a fully costed failed-inference screen, not a
completed acceptance pass. Original logs and statuses were retained.

Astra reviewed both the measurement plan and result interpretation. Original
grading code and coding execution isolation were not relaxed. The broad offline
gate passed 303 tests before collection; cache-audit, request-contract and
statistical regressions also passed after their final changes.

## Evidence

- [Frozen protocol](../../data/research/strategic-20261112-followup/plan.json)
- [Build identity](../../data/research/strategic-20261112-followup/build.json)
- [Native API gate](../../data/research/strategic-20261112-followup/native-probe.json)
- [Full exploratory statistics](../../data/research/strategic-20261112-followup/statistics.json)
- [Corrected evidence audits](../../data/research/strategic-20261112-followup/final-audits.json)
- [Confirmation statistics](../../data/research/strategic-20261112-followup/confirmation-statistics.json)
- [Final validation](../../data/research/strategic-20261112-followup/validation.json)
- [Final conclusion](../../data/research/strategic-20261112-followup/conclusion.json)
- [Fixed repeat selection](../../data/research/strategic-20261112-followup/confirmation-selection.json)
- [Research journal](../../RESEARCH.md)

Raw checksum-bound evidence is retained locally under
`results/strategic-20261112-followup/final-*` and `confirm-*`; raw requests,
responses, source snapshots, grades and indices were not rewritten by analysis.
