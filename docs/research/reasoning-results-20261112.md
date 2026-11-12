# Bonsai reasoning optimization: 12 November 2026

A later [complete fallback follow-up](reasoning-followup-20261112.md) beats the
bounded reference in two full60 development rounds: interval64 repeats 57/60,
35,733 tokens and 614.563 seconds versus bounded 651.688 seconds. The historical
cohorts below remain unchanged; the original joint target is still unmet.

Status: the frozen development series and its final deployment-shape
confirmation are complete. The joint target has not been achieved.

On the restored original single slot with 32,000 context tokens, the best
reproduced candidate scores 57/60 versus 56/60 baseline, with 38,043 versus 48,925
actual generated tokens: 22.24% fewer. Task time is 654.809 versus 941.222 seconds,
a 30.43% reduction in this matched cohort. Zero paired losses and one gain.
The separate earlier two-slot repeat reports 22.87% less time with the same
token/quality totals. Neither result establishes the requested half-point
population quality tolerance. No production policy is promoted.

## Goal and evaluation

The clarified primary objective is minimum end-to-end processing time with at
most0.5 percentage points of accuracy loss, without retraining Bonsai weights.
All newly generated tokens (thinking plus visible output, including every
discarded path and judge) are completion_tokens, counted once. Input tokens
and actual cache hits explain runtime; they are not the generation objective.
Earlier50% P+C gates remain historical experimental decisions. The latest
50% generated-token target was the final search objective and remains unmet.
The fixed development suite contains 60 public tasks: 20 per relative difficulty
stratum and six coding tasks per stratum. It covers HumanEval, GSM8K, MATH500,
BBH and ARC. Pinned task selection, answer extraction and task-specific grading
adapters remain unchanged. HumanEval retains its original test assertions; MATH500 uses
the previously frozen integer-answer subset and adapter.

Each configuration has retained, excluded warmups and a twenty-minute invocation
limit. Medium reasoning and the original request's 8192-token completion
cap remain fixed. The bounded policy first permits512 tokens and can replay
the original8192-token request, so its theoretical per-task generation ceiling
is8704; the measured two-slot maximum is6475. The three-path controller instead
enforces8192 across all its calls together. Every measured attempt, prompt
replay, probe and fallback is charged. Request
time is the sum of harness intervals around each policy invocation, including
its API calls and controller checks; benchmark grading and excluded warmups
are outside those intervals. Unknown transport costs exclude a run from
full-suite ranking. The independent holdout
and original full benchmarks have not been used to select these policies.

Sixty development tasks cannot establish the requested half-point population
quality tolerance. One task is 1.67 percentage points; repeated development
selection also introduces selection bias. Paired losses are reported separately
from aggregate score gains. A capped selected answer remains a failed completion
even if the full sixty-task run has known costs.

## Final original deployment-shape confirmation

Both arms use the restored original single GPU slot and exactly32,000 context
tokens, the same image, MTP2, medium effort, frozen task plan and original
graders. Each arm retains 15 excluded warmups and all 60 measured tasks; both
finish within twenty minutes. All generated costs are known and recorded
sources are unchanged. Times belong only to this matched pair.

| Policy | Correct | Normal | Generated tokens | Generated saving | Task seconds | Time saving | Paired loss / win |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 56/60 | 59/60 | 48,925 | — | 941.222 | — | — |
| bounded-delimiter /128 | 57/60 | 60/60 | 38,043 | 22.24% | 654.809 | 30.43% | 0 / 1 |

The index/accounting audit checks 722 baseline and 774 candidate files, runtime
identity, raw all-call usage, selected answers and unchanged original grading
sources. Exact saved host-controller replay additionally matches all 75 rows
and 85 calls in each bounded cohort, including warmups. It performs no new
inference or regrading. These are descriptive sequential warmed timings,
not randomized repeated timing estimates. See deployment-latency-summary.json,
deployment-evidence-audit.json and bounded-policy-replay-audit.json under
`data/research/strategic-20261112/`.

## Fresh cache-separated runtime repeat

All rows below use the same pinned image and MTP2 settings, with GPU slot0 for
main reasoning and slot1 for judges. Requested global context remains32000;
the backend reports32256 aligned global tokens and16128 per slot. No CPU KV
cache, live KV forks or assumed95% cache-hit rate. Each arm retains15excluded
warmups and the same original60tasks. Task time includes all controller API
calls and interpreter work, excluding benchmark grading and warmups.

| Policy | Correct | Normal | Generated tokens | Generated saving | Task seconds | Time saving | Paired loss / win |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 56/60 | 59/60 | 48,925 | — | 935.880 | — | — |
| bounded-delimiter | 57/60 | 60/60 | 38,043 | 22.24% | 721.804 | 22.87% | 0 / 1 |
| Python terminal | 53/60 | 58/60 | 46,992 | 3.95% | 903.460 | 3.46% | 4 / 1 |
| Native margin12 | 56/60 | 59/60 | 45,387 | 7.23% | 1,035.659 | -10.66% | 0 / 0 |

All four runs have full known usage and unchanged source hashes. The Python
terminal fails quality despite its positive independent20-case pilot. Actual
weighted input cache hits are0%,17.75%,39.21% and0%, respectively; they are
measured diagnostics, not part of the generated-token objective. Baseline
server decode consumes914.272 of935.880measured seconds (97.69%).
Native margin12 saves fewer tokens and takes longer in this measurement.
The three-path judge arm is incomplete
and stays outside this table. No MTP/DFlash search follows the user's instruction
that MTP2 is already optimal.

The three-prefix screen retains 29 completed measured tasks, 28 correct and
33,487 generated tokens, before a timeout with one unknown in-flight cost.
Those same baseline tasks used 36,939 generated tokens. Completed task time is
936.603 versus 713.422 seconds. Neither comparison describes the full sixty.
Direct attempt 1 produced two Yes decisions and two correct final answers out
of 29 reached; attempt 2 produced none out of 27; attempt 3 produced one Yes
and one correct final out of 27. All 156 measured returned judges had thinking
disabled and together generated only 312 tokens. Initial branches cost 10,586,
continuations 15,219 and final answers 7,370. The branch work, rather than long
judge completions, dominates generated usage. The partial run already exceeds
the full baseline's half-budget, so it cannot reach the 50% goal.

A separately authored 16-draft rendering-readiness diagnostic gives both the
original question and its single preregistered alternative five true Yes,
three false No, eight true No and zero false Yes. The alternative fails its
seven-of-eight true-Yes prerequisite. All 36 calls including warmups cost
72 generated tokens, with known usage and unchanged sources. This is a semantic
diagnostic, not a correctness benchmark; its proposed single-prefix follow-up
is not run. No threshold or wording is changed after these results.

A preregistered offline composition keeps bounded-delimiter's exact first
attempt and public fallback decisions, replacing only nine original fallback
requests with native margin12. Its projected35,557 completion tokens save27.32%;
this fails the necessary 50% gate and no combined run follows. No synthetic
time is reported. An additional code-reuse bound finds13 baseline tasks with
a qualifying Python block in reasoning. Even deleting all generation of those
entire tasks for free would save only12,282/48,925 tokens (25.10%). This
generous bound closes that detector-triggered candidate without treating
syntactic code as correct. Both analyses use saved traces and remain distinct
from measured interventions.

## Where the reproduced savings occur

Descriptive accounting of the complete two-slot pair gives 22.84%, 18.71% and
23.40% fewer generated tokens in the frozen easy/medium/hard strata, with zero
paired losses in each. HumanEval accounts for 9,932 of the 10,882 saved tokens;
MATH500 instead grows 225 tokens. These small development subgroups do not
establish a general family-specific routing rule.

The 51 one-call tasks save 52.45% (14,044 versus29,534 generated tokens), but
the nine two-call tasks cost 23.76% more (23,999 versus19,391). All sixty remain
in the headline result. Call count is known after executing the policy, so
these favorable 51 cannot be selected for a deployment claim. Attempts to
avoid fallback have already produced paired quality losses; the unchanged
native fallback composition also fails the necessary 50% generation gate.
See descriptive-subgroup-accounting.json for checksum-bound input reports.

## Earlier runtime: baseline and top ten

These results share the earlier image and baseline. Timing comparisons belong
only to that cohort. Both cohorts use descriptive sequential measurements,
not randomized repeated timing estimates. The historical ranking prioritized fewer paired
losses, then prompt-plus-completion tokens, then measured request time. Rejected configurations remain visible to show the
tradeoffs; rank is not production acceptance.

Fully costed 60-task screens: 20 easy, 20 medium, 20 hard relative strata and 18 coding tasks.
Generated tokens include every measured completion attempt, including discarded
paths and judges; thinking is already included and never added again. Warmups
are excluded. Historical selection order is retained; the displayed generation
counts are derived from each saved report row, replacing the earlier P+C column.
The historical JSON rankings and experimental gates remain unchanged.

| Rank | Policy / reasoning budget | Correct | Normal | Paired loss / win | Generated tokens | Generated saving | API/controller seconds | Time saving |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| — | Baseline /8192 cap | 56/60 | 59/60 | — | 48,925 | — | 911.46 | — |
| 1 | bounded-delimiter /128 | 57/60 | 60/60 | 0 / 1 | 38,043 | 22.24% | 728.25 | 20.10% |
| 2 | bounded-format /128 | 57/60 | 60/60 | 0 / 1 | 39,124 | 20.03% | 706.82 | 22.45% |
| 3 | bounded-continuation /128 | 56/60 | 59/60 | 1 / 1 | 28,187 | 42.39% | 507.68 | 44.30% |
| 4 | official-sampling /none | 57/60 | 59/60 | 1 / 2 | 44,509 | 9.03% | 864.49 | 5.15% |
| 5 | marker-penalty /none | 55/60 | 59/60 | 1 / 0 | 48,077 | 1.73% | 912.11 | -0.07% |
| 6 | routed-delimiter /128 | 54/60 | 60/60 | 3 / 1 | 25,202 | 48.49% | 449.65 | 50.67% |
| 7 | routed-short /128 | 54/60 | 59/60 | 3 / 1 | 26,264 | 46.32% | 470.55 | 48.37% |
| 8 | routed-short /256 | 54/60 | 59/60 | 3 / 1 | 30,334 | 38.00% | 535.75 | 41.22% |
| 9 | routed-short /32 | 52/60 | 59/60 | 5 / 1 | 23,002 | 52.99% | 417.01 | 54.25% |
| 10 | compact-delimiter /128 | 51/60 | 59/60 | 7 / 2 | 24,812 | 49.29% | 506.45 | 44.44% |

Sixty shared development tasks cannot establish the 0.5-percentage-point quality margin.
A failed normal-completion contract remains incomplete acceptance even when all costs are known.
The Pareto flag in JSON uses aggregate correctness, tokens and time; the ranking uses paired losses.
No production policy is promoted by this ranking.

Unranked runs:

- `stratified60-dry-greedy8192-dev`: 22 measured responses before HTTP 500
  (parser failure); next-attempt usage unknown. Audit exclusion: required
  comparison input was not indexed.
- `stratified60-caveman8192-dev`: 23 measured responses before a transport
  timeout; next-attempt usage unknown. Audit exclusion: server was not confirmed idle.
- `stratified60-draft-8192-dev`: 29 known responses before the next request
  timed out; its usage is unknown. Audit exclusion: server was not confirmed idle.

## New runtime cohort

The instrumented native-controls image requires its own warmed baseline. It
reproduces the earlier baseline aggregate quality and token counts, but its
timing is measured separately. Its baseline has 56 correct, 59 normal responses,
55781 tokens and 999.506 measured request seconds.

The repeated bounded-delimiter reference has 57 correct, 60 normal responses,
46422 tokens and 697.875 seconds: 16.78% fewer total tokens and 30.18% less
measured request time. No paired losses; one paired coding gain. Nine fully
charged fallback calls account for 20914 tokens, making fallback avoidance a
hypothesis tested by the room ablation below. The completion-room ablation has
54 correct, 60 normal responses,
33708 tokens and 486.712 seconds: 39.57% fewer tokens and 51.30% less measured
time, but three paired coding losses. Reject it. The predeclared combination
with planning is consequently ineligible. Its first reasoning texts are identical
to N3 on all sixty tasks; eight capped first answers become normal completions
and skip the original fallback. Three of those transitions lose correctness.
This diagnosis does not alter the original grades or justify a new case router.
The isolated algorithm-planning instruction retains 56 correct and 59 normal
responses, but uses 59647 tokens (+6.93%) and 1046.971 seconds (+4.75%). Its
reasoning contains fewer complete code blocks (20 to 9), yet grows from 85930
to 113715 characters. Actual completion usage rises by 3118 tokens, in addition
to 748 extra prompt tokens. This is a behavioral change without an efficiency
gain. The bounded-planning combination has 54 correct, 60 normal responses, 40249
tokens (-27.84%) and 592.411 seconds (-40.73%). It loses three baseline-correct
coding tasks and gains one: reject it. Five fallbacks cost 14585 tokens; first
calls cost 25664. Its zero complete reasoning code blocks are not evidence of
quality or overall efficiency success. Compared with N3, it uses 6173 fewer
tokens but loses three correct answers. Aggregate observations do not isolate
which interaction among instruction, budget and fallback causes the errors.

Native margin 0.1 reaches only 58 tasks before the twenty-minute invocation
guard and is unranked. All 58 outputs and token counts match their paired baseline; actual internal stop
interventions are unknown. Native marker penalty completes all sixty measured
tasks but loses one final-answer-format contract for only 1.52% token savings.
Both date answers name the same date; the original grade remains a failure.
No penalty or threshold sweep follows these negative results.

Only five full, known-cost candidates qualify in this separate cohort.
The partial margin arm does not fill another rank.

| Rank | Policy / reasoning budget | Correct | Normal | Paired loss / win | Generated tokens | Generated saving | API/controller seconds | Time saving |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| — | Baseline /8192 cap | 56/60 | 59/60 | — | 48,925 | — | 999.51 | — |
| 1 | bounded-delimiter /128 | 57/60 | 60/60 | 0 / 1 | 38,043 | 22.24% | 697.87 | 30.18% |
| 2 | algorithm-only /none | 56/60 | 59/60 | 0 / 0 | 52,043 | -6.37% | 1046.97 | -4.75% |
| 3 | native-markers /none | 55/60 | 59/60 | 1 / 0 | 48,077 | 1.73% | 947.57 | 5.20% |
| 4 | bounded-room1024 /128 | 54/60 | 60/60 | 3 / 1 | 26,710 | 45.41% | 486.71 | 51.30% |
| 5 | bounded-algorithm /128 | 54/60 | 60/60 | 3 / 1 | 31,935 | 34.73% | 592.41 | 40.73% |

## Independent follow-up feasibility screens

**The 8-, 12-, 16-, 20- and 24-case results below are independently authored
mechanism or functional screens, not runs or subsets of the agreed 60-task
benchmark. They do not enter its Top 10.**

These small authored screens are separate from the sixty-task benchmark ranking.
The following historical feasibility table explicitly retains prompt+completion
costs and its original gates; its percentages are not generated-token savings.
Each completed row has its own paired baseline and known actual P+C costs.
Retain excluded warmups; the retrieved-skill timing defect is explicitly diagnostic. No row establishes population noninferiority or
qualifies for production. Reused feasibility tasks can screen a mechanism but
are not independent confirmations across all these experiments.

| Mechanism | Cases | Baseline / candidate correct | Baseline / candidate tokens | Token saving | Decision |
| --- | ---: | --- | --- | ---: | --- |
| Constant end-token bias +8 | 8 | 6 / 7 | 5,883 / 5,654 | 3.89% | Below feasibility saving gate |
| Chinese reasoning | 12 | 11 / 12 | 6,308 / 4,606 | 26.98% | Advanced, then failed sixty-task run |
| Fixed reasoning prefix `To` | 12 | 11 / 11 | 6,308 / 6,828 | -8.24% | Reject |
| Native end margin 12 | 12 | 11 / 11 | 6,308 / 5,440 | 13.76% | Below feasibility saving gate |
| Native end margin 16 | 12 | 11 / 10 | 6,308 / 3,913 | 37.97% | One paired loss; reject |
| One exact calculator tool | 16 | 16 / 16 | 6,360 / 13,849 | -117.75% | Reject |
| Terminal Python interpreter | 20 | 16 / 20 | 13,815 / 10,990 | 20.45% | Below fixed 50% token gate; no paired loss |
| Plan-style activation vector 0.25 | 12 | 11 / 11 | 6,308 / 5,981 | 5.18% | Below feasibility saving gate |
| Chinese plus bounded first attempt | 16 fresh | 15 / 13 | 8,218 / 3,511 | 57.28% | Three paired losses; reject |
| Short endpoint for independent router training | 24 fresh | 16 / 21 | 31,553 / 21,388 | 32.22% | Three paired losses; oracle bound below 50%; no training |
| One Python computation round | 16 fresh | 13 / 15 | 27,924 / 14,590 | 47.75% | One paired loss; reject |
| Native rank/entropy, lambda 0.8 | 12 fresh | 12 / 10 | 5,748 / 2,491 | 56.66% | Two paired losses; reject |
| Retrieved procedural skill | 16 fresh | 13 / 16 | 14,366 / 15,743 | -9.59% | Token gate fails; augmented path lacked warmup, times diagnostic |
| Text-channel compute envelope | 0 measured | — | — | Unknown | Warmup prerequisite fails; no measured comparison |
| Protected compact notation | 16 fresh | 15 / 15 | 15,803 / 15,571 | 1.47% | One paired loss; slower; reject |
| Private-JSON compute contract | 5 functional | — | 2,145 issued | Not measured | Final answers correct; required phase 4/5; reject |

The calculator schema enlarged every prompt; only two tool calls occurred in
the complete experiment including warmups. Its measured request time increased
from 99.816 to 124.427 seconds. A hidden calculator result or tool round is never
free. The activation direction came from 32 independent unfinished plan pairs,
without training Bonsai weights. Disabled/zero-vector equivalence and MTP
functional checks passed. Scale 0.5 exceeded the predeclared perturbation norm
limit and was removed before generated results; no replacement strength or
layer search followed. Scale 0.25 took 95.056 versus 99.520 measured seconds.

The Chinese sixty-task attempt is **incomplete and unranked**: 23 returned
responses have known costs, 19 correct/normal, and 50,360 measured tokens. The
next request timed out with unknown usage. Four returned completions hit the
8192 cap. No whole-suite score, saving or total is asserted. The successful
twelve-case result therefore did not transfer. The fresh sixteen-case interaction test completed: Chinese plus bounded
reasoning uses 3,511 versus 8,218 tokens and 50.083 versus 134.186 request
seconds, but loses three baseline-correct arithmetic tasks and gains one code
task. Its 57.28% savings fail quality. The bounded-only control has 16/16
correct but 8,257 tokens; Chinese alone has 16/16 and 9,645 tokens. These
controls prevent mistaking an interaction for a reliable general language
benefit. All 88 issued plans, including warmups and actual replay calls, cost
31,859 tokens. An independent routing feasibility study is recorded in the
journal. Its hindsight no-loss endpoint selector could save only 37.19%, so
fitting a router cannot meet the fixed feasibility bound on that screen.
The eight coding wins concern the original one-code-block output contract;
they do not demonstrate improved algorithms. Baseline-correct modular losses
remain losses despite the higher aggregate score.

Python delegation reduced measured request time from 437.209 to 99.317 seconds.
The baseline has one capped response, charged and graded as a failure. The
candidate's graph-walk loss came from importing unavailable numpy and then
emitting a second tool call as visible text after the error. All API calls and
isolated interpreter startup/cleanup costs count; 45,404 issued tokens include
excluded warmups. No second unplanned tool execution or grader repair follows.

A grade-free analysis of the older 4096-cap observer cohort finds that removing
every post-reasoning output token, even required correct answers, could save
at most 18.51% (9,223/49,818). This impossible deletion ceiling is not an achieved
saving or an estimate for the newer 8192-cap cohort. It rules out output-only
trimming as a sole 50% solution in the measured older cohort.

One native rank/entropy policy inspired by
[SyncThink](https://arxiv.org/html/2601.03649v1) uses fixed lambda 0.8.
Its API controls pass exact disabled cross-image text/usage equivalence and
MTP on/off equality on four functional controls. The independent warmed pilot
saves 56.66% total tokens and 59.45% request time, but loses two previously
correct answers (subset counting and modular exponentiation). Reject it with
no strength sweep or sixty-task promotion. All 9,095 issued pilot tokens are
known and original server ownership is restored. Full recurrent checkpoint
correctness and the joint quality/saving goal are not established.

The terminal-interpreter controller delivers six canonical integer stdout answers
with explicit controller provenance. It retains 20/20 correct versus 16/20,
using 10,990 versus 13,815 tokens and 78.237 versus 228.446 measured seconds.
The 20.45% token saving fails its fixed 50% gate; no guard or schema tuning
follows. All 27,695 issued tokens are known.

Retrieved procedural cards improve aggregate correctness to 16/16 from 13/16,
but increase actual tokens by 9.59%. Their augmented path lacks the required
excluded warmup, so timing figures cannot support a warmed comparison. Reject
on token cost without rerunning or adapting the frozen library.

The separate text-marker architecture stops after excluded warmups: both arms
cap twice on the fraction shape, and the candidate never executes that shape.
Its twenty measured cases are never issued. Retain all 37,444 actual tokens
as experimental cost; no zero-cost comparison, token saving or quality score
is inferred. The failed marker policy remains unchanged.

Protected compact notation saves only 1.47% actual total tokens and increases
summed request time by 8.81%. One baseline-correct answer is lost despite equal
aggregate scores. Post-run retokenization estimates show reasoning shrinking
4.79% and final answers 75.27%; actual prompt overhead adds 2,096 tokens.
This distinction prevents calling shorter visible answers efficient thinking.
No abbreviation pair survives the frozen actual-tokenizer cost filter.
The descriptive trace logger never reads grades and never selects a policy.

Each experiment's aggregate record, evidence-index checksum, all-issued cost
and decision is retained in `data/research/strategic-20261112/`. The joint goal
and the benchmark graders remain unchanged.

## Mechanisms and limitations

The best retained strategy first tries a short reasoning budget, checks only
publicly observable output risks and limited exact public witnesses, and permits
one original-request fallback. It is a cascade, not live retained-state beam
search. Replay costs count in full. Estimated reasoning tokens describe a subset
of completion usage; these retokenization estimates are never added to actual
totals.

The optional native sampler controls are default-off research controls. The real
API gate covers disabled equivalence, semantic probes and a forced end-tag
transition. Its strict full recurrent checkpoint-restore criterion did not pass;
a separate checksum-bound supplement supports development exploration only.
Do not claim complete recurrent rollback coverage or production readiness.

Earlier confidence windows, numeric self-estimates and binary error judges were
weak or expensive on this model. Caveman and direct-draft runs exceeded useful
cost/time limits; their partial results remain unranked. A continuation prototype
failed an independent Unicode gate and incurred new-prefix processing; it is
not live KV resume. No controller was trained on benchmark data.

## Independent confirmation plan

Freeze one candidate before running untouched evaluation tasks. Compare the same
requests and unchanged task-specific grading adapters against the matched
warmed baseline,
retain caps as failures and charge every attempt. Report paired wins and losses,
aggregate accuracy, normal completions, P/C/total usage and latency separately
for every original benchmark; do not replace the original population with only
tasks where the policy works. No original full benchmark run has been performed
in this development series.

As an illustrative conservative calculation, zero losses in 60 independent pairs
has a one-sided 95% binomial upper loss-probability bound of about 4.87%. About
598 independent pairs with zero losses would be needed to put that particular
bound below 0.5%. This concerns loss probability, not the net accuracy difference,
and assumes independent sampling; it is not an acceptance calculation for this
adaptively reused, stratified development set. Prespecify the actual paired
quality analysis and evaluation scope before the future full run.

## Research interpretation

[DeepConf](https://github.com/facebookresearch/deepconf) primarily prunes parallel
reasoning traces; its reported savings are relative to parallel thinking, not a
free reduction of a single greedy Bonsai path. [The early-stopping audit](https://arxiv.org/html/2611.00166v1)
reinforces measuring verifier costs, reasoning in the final-answer channel and
nonmonotonic correctness. Those observations motivate diagnostics, not a
transferred Bonsai result. [ESTAR-LITE](https://arxiv.org/html/2602.10004v1) trains
a separate tabular controller; its base-model FT/RL variants are outside scope.
Independent controller data and calibration would still be required.

See [RESEARCH.md](../../RESEARCH.md) for the chronological experiment journal,
[RECHERCHE.md](../../RECHERCHE.md) for the model/backend context and
[data/research/strategic-20261112/](../../data/research/strategic-20261112/) for retained plans,
source URLs, checksum identities and aggregate measurements. Raw responses,
requests, warmups and server evidence remain under ignored results/.

The private-JSON functional gate retains all seven calls and 2,145 actual tokens.
Although all five delivered answers are correct and normal, the model executes
a requested JSON literal as a private Python action before correcting its final
answer. This violates the frozen phase contract; no efficacy pilot follows.
Functional timings are diagnostic, with no comparative speed or savings claim.


## Final literature integration checks

[ReBalance](https://github.com/yu-lin-li/ReBalance) needs dynamically calibrated
hidden-state intervention; [CATS](https://github.com/Zmfei/CATS) needs category
vectors. These differ from the unsuccessful local constant-vector and geometry
screens and remain unimplemented native integrations.
[DoubtLess](https://github.com/leoluolol/DoubtLess) requires two helper contexts
and compatible token IDs for logit contrast during thinking. A static check
rejects direct Qwen3-0.6B pairing: Bonsai thinking boundaries are248068/248069,
versus151667/151668. Pinned Qwen3.5-0.8B shares all248,070 defined IDs and all
247,587 BPE merges, but Bonsai defines250 additional audio/padding entries.
Full tokenizer, native hybrid-state/MTP verification compatibility, GPU memory
and end-to-end performance remain untested. Neither check generates model
tokens or downloads helper weights; neither is an optimization result.

A separate Astra review also distinguishes answer-prefix entropy from ordinary
reasoning confidence. Without independent calibration, full-distribution
coverage and paid prefix restoration, a low-entropy prefix such as a code fence
would not certify a correct solution. No improvised active stopping rule is
introduced before the cutoff. These remain future research contracts.


The final metadata-only continuation tests31 freshly authored strings, with
no completion calls or helper weights. Qwen3.5-0.8B matches21/22 ordinary
strings and6/6 common special-marker strings;3 extra audio-marker strings
all differ. In the ordinary mismatch, the helper's NFC normalizer composes
a combining accent, while Bonsai preserves the original decomposed bytes.
Exact shared vocabulary and merges therefore do not imply interchangeable
text encoding. Directly feeding accepted main token IDs remains a possible
native integration, with untested helper-state/prediction effects; inputs
and benchmark fixtures are unchanged. See helper-text-tokenization.json and
helper-token-decoding.json. This is compatibility evidence, not a measured
speed or quality improvement.
