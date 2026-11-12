# Bonsai reasoning optimization: 12 November 2026

Status: frozen development series concluded on 12 November, before the 18:00
Europe/Berlin reporting cutoff. The joint target was not achieved.

The best reproduced candidate without a lost baseline-correct task saves
16.78% of actual total tokens (57/60 correct versus 56/60). Larger measured
savings come with paired losses. No production policy is promoted, and the
0.5-percentage-point population quality margin remains unestablished.

## Goal and evaluation

Reduce actual prompt plus completion tokens by 50%, reduce request latency, and
lose at most 0.5 percentage points of accuracy without retraining Bonsai weights.
The fixed development suite contains 60 public tasks: 20 per relative difficulty
stratum and six coding tasks per stratum. It covers HumanEval, GSM8K, MATH500,
BBH and ARC. Pinned task selection, answer extraction and task-specific grading
adapters remain unchanged. HumanEval retains its original test assertions; MATH500 uses
the previously frozen integer-answer subset and adapter.

Each configuration has retained, excluded warmups and a twenty-minute invocation
limit. Medium reasoning and an outer 8192-token completion cap remain fixed.
Every measured attempt, prompt replay, probe and fallback is charged. Request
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

## Earlier runtime: baseline and top ten

These results share the earlier image and baseline. Timing comparisons belong
only to that cohort. Both cohorts use descriptive sequential measurements,
not randomized repeated timing estimates. Ranking prioritizes fewer paired
losses, then actual tokens,
then measured request time. Rejected configurations remain visible to show the
tradeoffs; rank is not production acceptance.

Fully costed 60-task screens: 20 easy, 20 medium, 20 hard relative strata and 18 coding tasks.
Actual tokens include every measured prompt/completion attempt. Warmups are excluded.
Ranking: paired losses, then tokens, then API/controller seconds. Baseline is separate.

| Rank | Policy / reasoning budget | Correct | Normal | Paired loss / win | Total tokens | Saving | API/controller seconds | Time saving |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| — | Baseline /8192 cap | 56/60 | 59/60 | — | 55,781 | — | 911.46 | — |
| 1 | bounded-delimiter /128 | 57/60 | 60/60 | 0 / 1 | 46,422 | 16.78% | 728.25 | 20.10% |
| 2 | bounded-format /128 | 57/60 | 60/60 | 0 / 1 | 47,766 | 14.37% | 706.82 | 22.45% |
| 3 | bounded-continuation /128 | 56/60 | 59/60 | 1 / 1 | 40,671 | 27.09% | 507.68 | 44.30% |
| 4 | official-sampling /none | 57/60 | 59/60 | 1 / 2 | 51,365 | 7.92% | 864.49 | 5.15% |
| 5 | marker-penalty /none | 55/60 | 59/60 | 1 / 0 | 54,933 | 1.52% | 912.11 | -0.07% |
| 6 | routed-delimiter /128 | 54/60 | 60/60 | 3 / 1 | 32,058 | 42.53% | 449.65 | 50.67% |
| 7 | routed-short /128 | 54/60 | 59/60 | 3 / 1 | 33,120 | 40.62% | 470.55 | 48.37% |
| 8 | routed-short /256 | 54/60 | 59/60 | 3 / 1 | 37,190 | 33.33% | 535.75 | 41.22% |
| 9 | routed-short /32 | 52/60 | 59/60 | 5 / 1 | 29,858 | 46.47% | 417.01 | 54.25% |
| 10 | compact-delimiter /128 | 51/60 | 59/60 | 7 / 2 | 34,833 | 37.55% | 506.45 | 44.44% |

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

| Rank | Policy / reasoning budget | Correct | Normal | Paired loss / win | Total tokens | Saving | API/controller seconds | Time saving |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| — | Baseline /8192 cap | 56/60 | 59/60 | — | 55,781 | — | 999.51 | — |
| 1 | bounded-delimiter /128 | 57/60 | 60/60 | 0 / 1 | 46,422 | 16.78% | 697.87 | 30.18% |
| 2 | algorithm-only /none | 56/60 | 59/60 | 0 / 0 | 59,647 | -6.93% | 1046.97 | -4.75% |
| 3 | native-markers /none | 55/60 | 59/60 | 1 / 0 | 54,933 | 1.52% | 947.57 | 5.20% |
| 4 | bounded-room1024 /128 | 54/60 | 60/60 | 3 / 1 | 33,708 | 39.57% | 486.71 | 51.30% |
| 5 | bounded-algorithm /128 | 54/60 | 60/60 | 3 / 1 | 40,249 | 27.84% | 592.41 | 40.73% |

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
