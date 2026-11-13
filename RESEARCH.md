# Reasoning efficiency experiment log

Updated: 2026-11-13. The earlier original60 and expanded original120 comparisons
are complete. Current work uses a separate synthetic60 development fixture
(30 easy, 30 hard) and prepares an isolated SM89 runtime for the second actual
deployment target. Both this WSL host and the Linux VM require their own measured
comparisons; other deployment machines remain untested. The original 50%
generation-saving target remains unmet. Historical snapshots below retain their
original cohorts and accounting boundaries; current experiments are appended.
This file records hypotheses, changes, evidence and decisions after each experiment,
in English following repository policy.

Current13November snapshot: original120 interval128 remains115/120 at80386
generated tokens versus original baseline114/120 at96443 (16.65% fewer).
The separate synthetic60 boundary-grace candidate fails on both platforms:
WSL40/60 versus44/60 baseline and SM89 41/60 versus45/60, with higher costs.
The new sixteen-task final-concision component also fails its SM89 screen:
68720 versus32866 generated tokens, with two paired quality losses despite
a net10/16 versus9/16 full passes. Its local counterpart times out incomplete,
with38942 known returned tokens before the unreturned call, already above the
full16 baseline35783. See the
dated final entries and the [synthetic report](docs/research/synthetic-reasoning-60.md).
Historical sections below are not the current leaderboard.

## Latest completed matched repeat

The final confirmation on the restored original single slot with exactly
32,000 context tokens is complete and audited: baseline 56/60 correct,
48,925 generated tokens, 941.222 task seconds; bounded-delimiter 57/60,
38,043 generated tokens, 654.809 seconds. This is 22.24% less generation and
30.43% less measured time, zero paired losses and one gain. Fifteen excluded
warmups precede each full60 arm. No costs are unknown; original graders and
fixtures are unchanged. Exact controller replay also passes.

The separate earlier two-slot cohort measured the same quality/token totals
with 22.87% less time. Native margin12 saves only7.23% generation and is10.66%
slower there; Python terminal loses quality; three-path judgment is incomplete
and unranked. Never mix times between cohorts. The50% goal remains unmet.
All generated thinking, answers, branches and judges count once in completion
usage. Historical P+C figures below retain their original meaning and gates.

## Completed first-series decision on November 12

The first frozen series is concluded; subsequent measurements are recorded
above and in the final entries. Best reproduced zero-paired-loss candidate:
`bounded-delimiter128`, 57/60 correct, 60 normal, 46422 actual total tokens
(-16.78%). New-image timing is 697.875s versus its matched 999.506s baseline;
the earlier image has a separate timing comparison. Room1024 and bounded
planning lose three paired tasks each; planning alone increases costs. The
50%/0.5-point target remains unmet. See the [baseline and Top10 report](docs/research/reasoning-results-20261112.md)
and final entries below. No production promotion or full-benchmark claim.

## Earlier 8192-cap series snapshot

No tested policy meets the joint target; production defaults remain unchanged.
All rows below cover the same60 Dev tasks and charge actual prompt+completion
usage, including fallbacks. Warmups are retained and excluded from these totals.
A capped answer remains a failed task; it keeps acceptance incomplete despite
full task coverage. Sequential warmed request time is descriptive.

| Policy | Correct | Normal completions | Actual total tokens | Token reduction | Request seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Baseline8192 | 56/60 | 59/60 | 55,781 | Reference | 911.464 |
| Routed32 | 52/60 | 59/60 | 29,858 | 46.47% | 417.013 |
| Routed128 | 54/60 | 59/60 | 33,120 | 40.62% | 470.551 |
| Delimiter128 | 54/60 | 60/60 | 32,058 | 42.53% | 449.654 |
| Routed256 | 54/60 | 59/60 | 37,190 | 33.33% | 535.747 |
| Compact+delimiter128 | 51/60 | 59/60 | 34,833 | 37.55% | 506.452 |

November12 followup: a frozen Caveman-inspired reasoning-only instruction
failed its screen. Only23 measured answers returned before the24th request
hit the remaining deadline;36 were unissued. On those same23 tasks, baseline
scored22 with31496 tokens, candidate20 with52394. Candidate total usage is
unknown because of the timeout;52394 is a lower bound, already above the
50%-saving target. No whole-suite accuracy or saving is claimed. See
[C1 measurements](data/research/strategic-20261112/caveman-measurements.json)
and the chronological C1 entry below.

The draft policy did not finish all60 and has unknown transport cost; it cannot
support a whole-suite saving or accuracy claim. In the separate repair screen,
specific appended error notes improved10/15 to13/15, but cost1,741 to6,707 tokens;
these are six matched synthetic pairs plus three tentative cases, not a
benchmark quality result. Numeric success prediction did not justify routing.

Checksum-bound aggregates:
[8192 screens](data/research/strategic-20261111/cap8192-measurements.json),
[feedback diagnostics](data/research/strategic-20261111/feedback-measurements.json).
The chronological entries below preserve every prior decision and failure.

## Objective and measurement contract

Current clarified objective: minimize end-to-end task time and reduce mean
**actual generated tokens** by at least50%, with at most0.5percentage points of
quality loss and unchanged Bonsai weights. Count actual completion_tokens once,
including thinking, visible answers, every rejected path, judge and fallback.
Prompt tokens and actual cache counters remain timing diagnostics. Earlier
experiments below used a prompt-plus-completion gate; preserve those historical
decisions, but do not present their P+C percentages as generated-token savings.

The current development suite contains 60 tasks: 20 easy, 20 medium, 20 hard,
with six HumanEval coding tasks per tier. Its families are HumanEval, MATH500,
GSM8K, BBH and ARC. An independent 60-task holdout remains unseen. Only MATH
uses published difficulty levels; the other tiers are structural heuristics.
Every configuration receives excluded warmups. Each invocation retains its
20-minute process ceiling. A 60-task screen cannot establish a population
noninferiority margin as narrow as 0.5 percentage points.

### Benchmark integrity requirement, reaffirmed by the user

The user explicitly forbids optimizing results by weakening or manipulating
checks. Reference answers, hidden tests, task membership and scoring stay fixed.
No task IDs, hidden tests or gold labels enter inference decisions. Public
prompt examples can only be separately measured rejection signals; passing
them never replaces the original benchmark grade. All failed/discarded work
remains charged and the holdout remains untouched until a policy is frozen.

Audit of the existing controller found no task-ID or gold-label routing. It
does contain development-calibrated input heuristics: date-option prompts use
the baseline and one earlier variant doubles budgets for function definitions.
These are explicitly exploratory development heuristics, not independently
validated general improvements. Any reported result must identify the policy;
future generic-policy ablations should avoid adding new task-family exceptions.
The ongoing budget32 run stays frozen; its grader and task list are unchanged.

The user plans later comparisons on the complete original benchmarks. The
60-task suite is a development screen, not a substitute for that evaluation.
Final comparison must freeze the policy first, preserve original scoring and
charge every attempt; the Bonsai weights remain unchanged.

Scope amendment: the user permits training a separate tiny auxiliary model
(approximately0.1B), strictly without benchmark training data. The Bonsai
weights remain fixed. Any auxiliary router/stopper requires separately sourced
training/calibration data, benchmark exclusion and contamination checks, plus
measured inference, memory and all-token costs. This is authorization, not an
experiment already performed; simpler inference-only ablations come first.

Keep medium effort, MTP draft length two, CUDA0-only LLM/MTP/KV/recurrent state,
Flash Attention, q8_0 caches and a 32,000-token context. The CPU BF16 vision
projector remains unchanged; image generation is disabled during these runs.

## Prior experiments: retained findings

The complete provenance and raw-artifact checksums are in
[data/research/strategic-20261111/measurements.json](data/research/strategic-20261111/measurements.json).
The historical 20-task suite differs from the current 60-task suite.

| Historical 20-task experiment | Total tokens | Correct | Request-time change | Decision |
| --- | ---: | ---: | ---: | --- |
| Baseline | 9,750 | 20/20 | Reference | Comparison only |
| Compact prompt | 8,797 | 20/20 | -13.6% | Modest saving; not the target |
| Conservative verified cascade, warmed | 9,876 | 20/20 | +2.2% | No aggregate benefit |
| Experimental budget32 | 4,643 | 19/20 | -61.2% | Quality loss rejects candidate |
| Experimental budget16 | 4,185 | 17/20 | -66.5% | Quality loss rejects candidate |
| Routed16 | 4,664 | 18/20 | -61.4% | Quality loss rejects candidate |
| Routed-short32 | 5,432 | 20/20 | -53.4% | 44.3% total-token saving; expand screen |

Other timeout/interrupted trials are retained in the detailed measurement
record; they supply no complete-suite savings claim.

### Expanded 4096-cap development screens

- Routed-short32 stopped before completing all 60 tasks. Among 23 fully
  retained pairs: baseline22 correct, candidate19, four losses and one win.
  The next MATH attempt capped its visible answer. Unknown outer aggregate
  costs remained null. No whole-suite saving was claimed.
- A separately declared exploratory routed-short128 run also stopped at that
  MATH task. Among the same23 complete pairs: baseline22, candidate21, two
  coding losses and one win. The failed raw attempt cost4238 total tokens
  (142 prompt plus4096 completion); outer aggregation remained unknown.
  Both variants were rejected for promotion.

### Native MTP probability instrumentation

The ordinary API originally returned only one populated top20 row among118
completion tokens. An opt-in pinned native patch records accepted target
prediction rows; v2 also preserves raw UTF-8 fragments and suppressed stop
bytes. Complete v2 measured coverage was60/60. Probability streams are
explicitly unsupported; ordinary streaming is preserved.

The v2 baseline retained all60 measured responses in830.52seconds including
15 excluded warmups:55/60 correct,49818 actual total tokens and740.010 summed
measured request seconds. Two capped answers keep acceptance incomplete.
The passive observer retained identical outputs, usage and grades, taking
919.46seconds including warmups and810.218 measured request seconds (+9.49%
sequential descriptive time). It saves no tokens. The fixed first32 reasoning
window score had AUROC0.569697 on58 eligible tasks (55correct,3wrong); the two
capped errors lacked a closed reasoning boundary. This weak and selectively
missing signal does not justify pruning.

On106 diagnostic running predictions, MTP token/probability alignment matched
ordinary decoding exactly. A stricter full-prefix reference check failed in
both modes and remains failed. Raw Unicode/stop/cancellation tests passed;
a strict ordinary-stream truncated-UTF8 discrepancy was reproduced on the old
image. Multislot/replay and universal alignment are not established.

## New series: matched 8192 completion cap

User authorization: repeat the60-task runs and double the former4096 limit.
The completion cap includes reasoning and visible answer; early candidate
budgets32/128 are separate. All compared arms use8192, medium effort,
temperature0,seed4711,no prompt cache and the same v2 image. Request timeout
is240seconds; the process ceiling remains under20minutes per invocation.

The benchmark now records a fully returned length-capped **first controller
attempt** as failed and continues only after saving all known attempt costs
and confirming the server idle. Transport errors/unknown costs stop the run.
Any nonnormal answer still prevents successful acceptance. This is not a
fallback after truncation. Actual raw usage must be nonnegative and reconcile
prompt+completion=total during the separate evidence review.

### Experiment8192-0: startup preflight

The first client invocation arrived while the restarted container was still
loading its model. No measured or warmup inference completed. The failed
preflight is retained at
`results/strategic-20261111/stratified60-baseline8192-dev/` and excluded from
all inference comparisons. The ready-service retry is a new run directory.

### Experiment8192-1: baseline — finished, all 60 tasks retained

Hypothesis: a larger matched cap allows previously truncated tasks to finish,
providing a complete reference for candidates. Raw evidence:
`results/strategic-20261111/stratified60-baseline8192-ready-dev/`.
The run retained all 75 requests (15 excluded warmups and 60 measured tasks)
in 1,006.974 seconds, below the per-invocation limit. It scored **56/60** with
**55,781 actual total tokens** (6,856 prompt plus 48,925 completion) and
**911.464 summed measured request seconds**. Reasoning retokenization estimates
38,772 tokens within completion usage, never added again. The server was idle
afterward; all indexed files and all raw-attempt costs were verified by passive
diagnostics, with no unassigned requests.

MATH345 now passes at 5,963 completion tokens, whereas HumanEval39 still reaches
the 8,192 cap without a normal answer. Three normally completed answers are
wrong (MATH algebra892, BBH date148, ARC Mercury_SC_415006). The capped response
keeps acceptance status **incomplete**, despite complete task/cost coverage.
Compared descriptively with the previous 4096-cap baseline, one task was
rescued and total tokens increased by 5,963. This is a cap experiment, not an
optimization win. Timing differences between sequential runs include order,
thermal and clock effects. Index SHA256:
`823c11367d17b27b28fb62552545c7b3a78dade28fc532a4d958cae60e46fc07`.

### Experiment8192-2: routed-short128 — finished, all 60 tasks retained

Same frozen benchmark, controller, fixture, image and 8192 cap as the new
baseline, with the existing routed-short policy and 128-token reasoning budget.
No passive probability recording. Raw evidence is retained at
`results/strategic-20261111/stratified60-routed-short128-8192-dev/`.

The checksum-bound comparison retained **54/60 correct**, 59 normally completed
answers, **33,120 total tokens** and **470.551 measured request seconds**.
Against the matched baseline this saves **40.625% total tokens** and **48.374%
summed request time**, with the sequential timing limitations above. HumanEval39
is rescued; HumanEval130, HumanEval59 and MATH345 are regressions. MATH345 still
exhausts the 8,192 completion cap. The quality loss is 3.333 percentage points,
exceeding the allowed margin; token saving also falls short of 50%. **Rejected
for promotion.** All raw costs reconcile, but acceptance remains incomplete.
Candidate index SHA256:
`9ebc66264aec9316e04d3f9e65668cd0fdec1f5a22d19b1cb58b531da055544b`.
Derived comparison: `results/strategic-20261111/comparison-routed128-8192.json`.

### Experiment8192-3: routed-short32 — finished, all 60 tasks retained

The previously requested matched budget32 arm uses the same frozen code,
fixture, image, medium effort, 8,192 cap and 240-second request ceiling.
Raw evidence: `results/strategic-20261111/stratified60-routed-short32-8192-dev/`.
No policy changes or new code execution checks run concurrently.

All76 requests were retained in480.859seconds, including16 excluded warmups.
The candidate scores **52/60**, with59 normal completions, **29,858 total
tokens** and **417.013 measured request seconds**. Against the matched baseline,
that is **46.473% fewer total tokens** and **54.248% less summed request time**.
Five baseline successes regress (HumanEval101,32,75 and MATH345,number_theory612);
HumanEval39 is rescued. The6.667-point quality loss rejects the candidate.
MATH345 still reaches the cap; all issued raw costs reconcile and server idle
is confirmed. Complete coverage does not make the incomplete acceptance pass.
Candidate index SHA256:
`84dd2ed442121582e48e58e40853159b960cd6cdd25275632c56145b6dcba789`.
Comparison: `results/strategic-20261111/comparison-routed32-8192.json`.

After this frozen series, the runner's recoverable-failure ledger is hardened
to reject negative, boolean or inconsistent usage, and its audit rejects invalid
recorded caps. This tightens evidence checks; no grading function, reference
answer, task or expected score changes. Original controller source is preserved.

### Astra review: next isolated interventions

Miraculix recommends testing an explicitly empty transition message before
increasing the budget to256. The pinned backend inserts the configured prose
before its native reasoning-end delimiter; an empty string retains only the
delimiter. This isolates the transition wording while preserving the128-token
budget and routing. Budget256 follows as a separate experiment: more reasoning
may avoid expensive visible continuation, so total cost need not be monotone.
No claim of success precedes measurement.

The public-example checker must report Python literal value equality rather
than full doctest equivalence, distinguish attempt0 from selected fallback
grades, and bound captured sandbox output. Its real execution is deferred
until an independent bounded runner is ready, without changing frozen imports.

### Experiment P1: bounded subprocess capture — offline unit checks

Four real local subprocess checks pass: normal stdout/stderr, nonzero exit,
timeout and an unbounded writer stopped at the combined 1,024-byte test limit.
The checker uses a 65,536-byte production limit and the existing restricted
Podman command shape. No model calls or generated-code containers were run.
Astra found that successful `--rm` execution requires idempotent final cleanup;
the new runner now uses `podman rm --force --ignore`. A real successful sandbox
warmup remains required before the offline example experiment.

### Experiment P2: public examples on archived 8192-cap answers

Finished without model calls in11.732seconds including one excluded sandbox
warmup. The output-bounded restricted runner completed successfully; its
idempotent cleanup passed real execution. Raw and derived evidence:
`results/strategic-20261111/public-example-offline-8192/`, with source snapshots,
exact source-example positions, code, assertions, results and a checksum index.

Across each run's18 coding tasks, seven prompts supply supported literal
examples. Six baseline answers and seven answers per candidate are executable
under the conservative complete-code-block rule. Baseline:0rejections,
3.289sandboxseconds; budget128:1rejection,3.775seconds; budget32:0rejections,
3.920seconds. The sole rejection is an actual AssertionError on budget128's
HumanEval59 **selected first attempt**, which the original benchmark also
grades wrong. HumanEval130 remains unsupported; no parser was tailored to it.
No known-correct checked first attempt is rejected in this small sample.

This suggests a public-example fallback might rescue one128-budget coding
error, but it does not fix the other coding error or the capped mathematics
answer. Passing Python-`==` examples is never a replacement grade. Active costs,
false rejections on independent data and quality effects remain unmeasured.
The original benchmark grades and raw runs are untouched.

### Experiment8192-4: routed-delimiter128 — declared before inference

Change only the eligible first request's transition message from
`\\nAnswer as requested.\\n` to an explicitly empty string. Preserve the existing
routing,128 reasoning tokens,8,192 completion cap, medium effort, temperature0,
seed4711, no prompt cache and all excluded warmups. No new code check, score
threshold or fallback is enabled. Same image/container and unchanged graders.
The independent variant module preserves the original controller implementation
for old transcript replay. Raw directory:
`results/strategic-20261111/stratified60-routed-delimiter128-8192-dev/`.

Next, separately evaluate original routed-short256. The uniform-delimiter
variant removes the date bypass as an explicitly distinct ablation; do not
describe that two-variable change as the isolated delimiter experiment.

### Experiment D1: passive analysis of retained 4096-cap traces

No inference was issued. The new `tools/reasoning_diagnostics.py` verified every
indexed artifact checksum and reconciled nonnegative actual usage for every
returned attempt. Derived files are outside the immutable run directories:
`results/strategic-20261111/diagnostics-baseline-4096.json` and
`results/strategic-20261111/diagnostics-routed128-4096.json`.
All 60 baseline tasks have known costs totaling 49,818 tokens. The interrupted
128-budget run has 24 retained measured tasks totaling 15,566 known raw tokens;
this is not a full-suite comparison or a repaired controller aggregate.

The capped MATH345 baseline contained 6,879 reasoning characters and zero
visible-answer characters. Its budget128 attempt instead contained 410
reasoning and 6,962 visible characters, reached the same completion cap, and
ended the reasoning field with the configured transition text. Neither trace
has a duplicate paragraph of at least 40 normalized characters in its visible
answer. This supports investigating phase transitions and nonrepetitive long
continuations; literal repetition alone would miss this failure. Character
counts are not token counts, and suffix matching does not prove the native
forcing event or distinguish useful explanation from continued reasoning.
The offline analysis consumed zero model tokens. Four targeted unit tests now
cover usage validity, descriptive features, immutable inputs, indexed-file
tampering, unindexed responses, unknown costs and requests without report rows.
Miraculix's review found the latter coverage gap; it is now explicit, and an
unassigned request suppresses complete cost totals. Existing derived files
retain their original analysis-source hashes. Sequential configuration timing
comparisons explicitly retain order/temperature/clock limitations.

Miraculix recommends delimiter-only as the first isolated followup. Inspection
of pinned Prism revision `f13265492743209a0fbedc2a2781af3f5f0eab13`,
`tools/server/server-schema.cpp` lines 415–426, confirms that nonempty message
tokens precede the first reasoning end-tag sequence; an explicitly empty
message leaves just that native sequence. Source URLs and SHA256 hashes are
retained in `data/research/strategic-20261111/followup-sources.json`. This is
source evidence of support, not yet a measured improvement.

### Experiment P0: static public-code-example coverage

Following Miraculix's review, a separate parser accepts only Python docstring
doctests consisting of direct calls to the declared function with bounded
literal arguments and expected literal results. It executes no prompt code.
Float comparisons, setup code, attribute calls, nested calls, exceptions,
expansions and free-form prose examples remain unsupported. Four unit tests
passed, including hostile expression rejection and resource bounds.

On all 18 development coding prompts, **7 tasks expose 20 supported examples**.
The evidence is `results/strategic-20261111/public-example-parser-coverage.json`.
This static screen consumed zero model tokens and performed no code execution.
It covers HumanEval59's public examples but not HumanEval130's prose example;
the latter is deliberately not special-cased. Limited coverage means this
witness alone cannot guarantee coding quality. Next: execute the supported
checks against archived answers in the existing restricted Python container,
between GPU benchmark invocations, before considering any active fallback.

### Experiment D2: existing final-response MTP counters

A retrospective, fixed-direction check on the new 8192 baseline used the
already returned `draft_n_accepted / draft_n` counters, with no probability
requests or new inference. All 60 tasks have this feature; larger acceptance
predicting correctness gives AUROC **0.772321** on 56 correct and four incorrect
tasks. The failed coding cap has acceptance 0.565500 and the ARC error 0.528986,
but two other errors have high acceptance (0.861991 and 0.818898).
Evidence: `results/strategic-20261111/mtp-final-counter-analysis-8192.json`,
bound to the verified diagnostic and raw index hashes, including all 60 rows.
This consumes zero model tokens and fits no threshold. These are **end-of-
response** counters, not prefix measurements; they cannot currently stop a
request early. MTP proposal agreement is not correctness. The tiny error count
and different missingness make this unsuitable as a claim of superiority to
the earlier first-window confidence score. It is a possible cheap native
prefix-logging lead if simpler transition tests fail.

## Research and next declared investigations

Miraculix (Astra medium) recommends first exposing the reasoning-to-answer
transition. Cheap existing-trace diagnostics should record phase lengths,
repeated paragraphs/code blocks, closure/format markers, actual attempt costs,
route/fallback decisions and MTP timings. Textual repetition or uncertainty
markers are descriptive features, not safe stop or correctness criteria.
Unknown native transition positions/times stay null.

The recent [early-stopping audit](https://arxiv.org/abs/2611.00166) explicitly
examines post-stop reasoning continuation and decision overhead. Its findings
support investigating our observed visible-answer continuation; they are not
Bonsai measurements. [Mid-Think](https://aclanthology.org/2026.findings-acl.299/)
reports sensitivity to token triggers and newline patterns. This motivates
checking the pinned template and exact injected delimiter before a small
transition-only ablation, without assuming transfer to Bonsai.

[Answer convergence](https://aclanthology.org/2025.emnlp-main.904/) motivates
stability diagnostics, but its supervised stop predictor is outside our
no-training scope. Probe cost must count. [Decide Early and Explain Later](https://arxiv.org/abs/2604.22266)
reports a2% accuracy loss for a simple stopping heuristic, exceeding our margin.
[Chain of Draft](https://arxiv.org/abs/2502.18600) motivates concise prompting;
its headline reductions are relative to other models/workloads, while our
compact-prompt measurement saved9.8% total tokens. [DoubtLess](https://arxiv.org/abs/2610.18862)
requires extra small-model decoding and logits integration; it is not the
simplest next test on this constrained GPU.

Two possible later single-variable ablations, to be frozen before inference:
(1) native delimiter without additional transition prose, if supported by the
pinned backend; (2) a short generic instruction to obey the requested output
format and avoid repeating the answer, leaving requested explanations intact.
No new confidence threshold, coding repetition penalty or benchmark-ID routing
is justified by current evidence.

Additional primary-source leads: [DART](https://arxiv.org/abs/2606.23181v4)
uses two cheap direct-answer drafts and routes disagreements to thinking.
Agreement is useful only if it predicts correctness on our tasks; correlated
wrong answers, execution-equivalence costs and both prompt/decode charges must
count. Its thinking-token savings are not total-token savings. This requires
an explicit separate protocol because current suite requests enable medium
thinking. [BOSS](https://arxiv.org/abs/2610.26383) allocates a shared total-token
ledger between new candidates and judging; that accounting principle fits the
planned strategic search, but its selection results on other models do not
validate our weak confidence score. [Conformal Thinking](https://machinelearning.apple.com/research/conformal-thinking-risk-control)
calibrates stopping risk on a validation set. It reinforces the need for an
independent calibration set and adequate sample size, rather than claiming a
0.5-point guarantee from the 60-task development screen.

[TALE](https://aclanthology.org/2025.findings-acl.1274/) motivates explicit,
problem-sensitive prompt budgets; its separate post-training variant is outside
the unchanged-Bonsai scope. [Plan-and-Budget](https://arxiv.org/html/2505.16122v3)
uses a planner and per-step schedules. Its completion ledger includes planning,
whereas our comparison also charges every prompt token; an extra planner is
not free or already resident on this GPU.

[CGR](https://arxiv.org/html/2509.07820v2) probes probabilities of proposed
**answer tokens**, a different signal from our weak reasoning-window score.
Its standardized evaluations use post-hoc simulation; frequent probes add
decoding work. Neither its token figures nor our offline analyses demonstrate
an actual Bonsai latency reduction. [DEER](https://arxiv.org/html/2504.15895v3)
also induces trial answers at reasoning transitions. Its branch-parallel
acceleration relies on shared prefixes; it cannot be represented honestly by
independent API replays without charging their extra work. These leads favor
answer-quality diagnostics over blindly pruning low-confidence reasoning.

### Experiment V0: isolated variant contract checks

Four unit checks pass for a new independent variant module. Routed-delimiter
changes only the eligible first request's message to an explicit empty string;
uniform-delimiter removes the pre-existing date bypass as a separate variant.
Tests verify unchanged generation controls, original-policy exact delegation,
wire-field preservation, fallback accounting and transcript replay/tampering.
No model calls were made. The original controller file is preserved so earlier
raw transcripts remain replayable. Registration with the benchmark runner is
deferred until the frozen budget32 run finishes; original graders stay fixed.

### Astra brainstorm: optional independently trained router

Miraculix recommends a classifier predicting the **additional error and total
cost of a short policy**, rather than a generative tiny model asked whether a
solution is correct. Start with transparent prompt features and a linear head;
consider a frozen encoder only after demonstrating added value. A prefix
stopper needs counterfactual stop-versus-continue labels, which a successful
full trace alone does not supply. No training or download has occurred.

New procedural tasks from independently designed generators are preferable to
reused reasoning corpora. The [DeepMind mathematics generator](https://github.com/google-deepmind/mathematics_dataset)
is one possible starting point with new instances and separate generator-family
validation. [OpenMathInstruct-1](https://arxiv.org/abs/2402.10176) derives from
GSM8K/MATH and is excluded. Benchmark prompts, answers, traces, scores and
derived budget labels must not enter router training or threshold calibration.
An overlap filter may only exclude matches, never train from them.

[MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) and
[SmolLM2-135M](https://huggingface.co/HuggingFaceTB/SmolLM2-135M) are possible
architectural options, not benchmark-clean pretrained weights by assumption.
A from-scratch feature classifier avoids that extra provenance ambiguity.
GPU training would follow unloading Bonsai, with no automatic CPU offload;
memory and routing latency require real measurement. [RouteLLM](https://github.com/lm-sys/RouteLLM)
is an architecture reference, not a calibrated Bonsai budget selector.

### User/Astra brainstorm: cheap Bonsai judges and repair hints

The user proposes using Bonsai itself without reasoning to emit a0–10 estimate
of task difficulty or path success, and separately a binary flag for an obvious
error. These are distinct targets. A probability question must name the exact
continuation policy and normal/correct completion event. A binary flag asks
only whether an already asserted statement is demonstrably wrong; incomplete
work, missing justification and tentative hypotheses are not errors.

The user also notes that reasoning can repair its own mistakes. Consequently,
an error flag must not automatically prune a path. Its decision value requires
counterfactual comparison: continue unchanged, continue with a short critique,
or restart/use another path. The proposed critique is appended as an unverified
reviewer note; original traces remain intact. Judge tokens, replayed context,
repair and all discarded work count. Passing a public check never changes the
benchmark grade. No active pruning or repair policy is enabled yet.

Astra recommends separate score and binary prompts first, rather than hiding
their different meanings in a combined response. On archived traces, eventual
incorrectness does not prove an error in an earlier prefix; a correct final
answer may have repaired an actual error. Labels of a selected fallback do not
label attempt0. Without original token boundaries, use an explicitly labelled
character prefix rather than pretending retokenization recovers native steps.

### Experiment J0: independent judge-fixture and parser checks

Three unit checks pass for a from-scratch synthetic diagnostic:30 matched
correct/locally-wrong pairs (arithmetic, propositional conjunction and explicit
integer constraints), plus six tentative hypotheses. Correct examples are
deliberately unfinished. Deterministic generation, exact independent local
verifiers and shuffled presentation are fixed before inference. No benchmark
task, trace or label is used to generate this set. Tests recompute every local
label, ensure labels/IDs/pair metadata cannot enter requests, and reject
nonbinary, reasoning-bearing or truncated judge replies. No model calls yet.
The binary diagnostic measures local error detection, not benefit from pruning
or repair, and artificial prevalence cannot establish deployment precision.

### Astra review and J1 preregistration: binary local-error diagnostic

Before inference, Astra identified duplicate logical forms in J0. The fixture
now uses five independently verified Boolean operators across ten distinct
symbol assignments, alongside arithmetic/constraint pairs and tentative
hypotheses. All three fixture/parser checks pass again. These remain narrow,
related synthetic cases; no independent-sample confidence claim is made.
Finalization now preserves indexed partial evidence if slot/log collection
fails and explicitly lists issued requests whose actual costs are unknown.

J1 will send four excluded shape warmups followed by the fixed shuffled66
cases, no-thinking explicitly requested, temperature0, seed4711,8-token cap,
no retries or coercion. It uses the same idle identified Bonsai container;
no benchmark data enters its requests or fixture generation. An external
19m50s supervisor supplements the internal deadline. Report every actual
prompt/completion token, elapsed/request time, invalid output, false alarm,
detection and matched-pair result. No pruning/repair is enabled. Planned raw
output: `results/strategic-20261111/judge-binary-synthetic-v1/`.

For subsequent repair research, Astra recommends three replay arms from the
same fixed prefix: unchanged continuation, a generic checking instruction,
and a judge-generated brief specific critique. Include correct and tentative
prefixes to observe damage; do not inject verifier/gold corrections. Specific
critique is an unverified reviewer note appended after the original trace.
This is request replay, not validated live KV resume. All judge, critique,
replayed context and continuation costs must be charged. A local error alone
does not justify abandoning a path because it may be self-corrected.

### Experiment8192-4 result: delimiter128 completed

All60 measured tasks and16 excluded warmups are retained, source hashes/raw
usage reconcile, and the server is idle. Strict comparison:
`results/strategic-20261111/comparison-delimiter128-8192.json`; raw index SHA256
`61acf40e271e5e34e838dadc51f13533019aacb9202b566b43fa179899a0c915`.
The delimiter-only change yields54/60 correct and60/60 normally completed,
32,058 actual total tokens versus55,781 baseline (**42.529% saved**), and
449.654 measured request seconds versus911.464 (**50.667% lower** in sequential
warmed runs, with order/thermal confounds). Baseline is56/60 and59normal.
Regressions: HumanEval130,136,59; win: HumanEval39. Unlike128 with a textual
transition, MATH345 completes correctly; HumanEval136 newly regresses. This
isolated ablation supports further transition research, but the2/60 net loss
(3.333percentage points) and saving below50% reject promotion. No grader or
benchmark task changed and no capped response was silently discarded.

### Experiment J1 result: valid digits, weak discrimination

Completed70 requests (4 excluded warmups +66 measured),47.267wallseconds,
37.679measured request seconds. All66 measured outputs are valid exact digits
with no visible reasoning; actual completion usage is132tokens (2per answer,
including API accounting, despite one visible digit). Measured prompt11,018,
total11,150tokens; including warmups11,769tokens. The server is idle, no issued
request has unknown cost, and raw index SHA256 is
`60eb2b4a440b87a124db6acd4cefd793ff6a1333362a63f788d47523e20bebdb`.

The judge emits64 zeros and2 ones. It detects only2/30 definite errors, with
0/36 false alarms,38/66 local classifications correct, and2/30 matched pairs
both correct. This is near-constant acceptance, not a useful pruning gate.
One visible digit still costs the full167-token average prompt+completion;
cheap output alone does not establish cheap useful control. No active path
was rejected/repaired and this diagnostic changes no benchmark scores.

Astra proposes a fixed J2 diagnostic with a shorter binary prompt, reversed
0/1 semantics, and a four-example synthetic few-shot prompt. Freeze all three
before inference, balance ordering, warm each shape, report semantic outcomes
and every token. Reversed coding diagnoses digit preference and must not be
reinterpreted after observing results. The long prompt causing J1 failure is
only a hypothesis. Specific critique/repair remains deferred until a detector
has useful discrimination; direct self-check would be a separate strategy.

### Experiment8192-5: original routed-short256 — start

Execute the previously declared256-token budget ablation with the original
textual transition and unchanged routing/fallbacks. Same60 fixtures,8,192
cap, medium thinking,240s per-request ceiling, same identified image/container,
16 excluded warmups and20minute hard supervisor. Frozen source and request
snapshots, original grader, all first attempts/fallback costs retained. Output:
`results/strategic-20261111/stratified60-routed-short256-8192-dev/`.

### Further primary-source review: recoverability and correction precision

[Self-Step Rejection](https://arxiv.org/abs/2610.05976) distinguishes a prefix's
recoverability from merely detecting a local error. Its results rely on a
trained LoRA acceptance gate and counterfactual completion supervision, so it
is not a training-free Bonsai solution. The distinction supports measuring
continue-versus-repair outcomes instead of declaring an erroneous prefix dead.

[DISC](https://arxiv.org/abs/2606.21724) separates verification, judgment and
correction and reports both repairs and damage to correct solutions. It also
finds correlated same-model errors and a capability floor for useful correction.
This motivates the three-arm replay control and explicit harm measurement,
not assuming that Bonsai can reliably judge itself without thinking.

[Self-Verification Dilemma](https://arxiv.org/abs/2602.03485) suppresses likely
redundant rechecks using a historical experience pool. Its reported token
reduction reaches20.3%; it does not alone establish our50% total-cost target.
Any experience pool here would need independently generated cases, not the
benchmark traces or their outcomes.

[Memory-Augmented Compression](https://arxiv.org/abs/2608.21265) adds reusable
reasoning scaffolds to compressed reasoning. This is a plausible later prompt
ablation after plain Chain-of-Draft. Retrieved memories must come from an
independent corpus, and their prefill tokens/retrieval cost count; benchmark
solutions must not become scaffolds. Published gains are not host measurements.

### Experiment J2 implementation check and fixed protocol

Four fixture/parser checks pass, including reversed-label semantics, identical
generation controls, fixed demonstration count and separation of numeric cases
from J1. The panel uses generator seed7491303; family templates are reused and
some logical forms can recur, so this is synthetic prompt development, not
independent population validation. Four excluded warmups per variant precede
66 measured cases per variant. A cyclic Latin ordering balances each variant
across the three request positions22times. Short/reversed/fewshot prompts and
four demonstration examples are fixed in source before any J2 inference. The
fewshot examples are newly authored, not chosen from J1 errors or benchmarks.
No retries, threshold fitting, pruning or repair. Retain raw digits separately
from fixed semantic error scores, strict invalid outputs and all actual costs.
Planned output: `results/strategic-20261111/judge-binary-panel-v1/` after the
current256 full-suite run, with the same external20minute ceiling.

### Experiment D3: visible phase-marker and code-block diagnostics

Added passive literal `<think>`/`</think>` counts; four diagnostic checks pass.
No inference or answer rewriting. Checksum-verified derived files, outside raw
runs: `diagnostics-baseline8192-tags.json`, `diagnostics-routed128-tags.json`,
`diagnostics-delimiter128-tags.json` under the study result directory.
Analyzer SHA256 `d6d722b37b81e43a5d1e42cf9af0f2b7b6340df0cf591c8826f27366e6efa574`.

Baseline and original128 have zero measured visible closing-think markers and
no multi-block coding answers. Delimiter128 has two measured visible closing
markers, both with two Python code blocks: HumanEval136 and59. Inspection of
unaltered raw responses shows continuation of the analysis in visible content,
followed by a literal closing tag and a second code block. Their original
grades are NameErrors because the unchanged grader accepts exactly one code
block and supplies empty code for ambiguous multi-block output. HumanEval130
instead raises IndexError in generated code. No response was re-extracted,
regraded, relabelled, or removed from totals.

This is evidence of a visible-output/phase-control problem in this ablation,
not proof of a native sampler defect. The pinned forcing sampler constrains
logits and the schema prepends its message to the ending tag; current saved
artifacts do not expose exact native forced-token positions. A reasoning-field
budget can coexist with substantial analysis-like visible output, so reasoning
field counts alone must not be advertised as computation savings. A future
generic malformed-output fallback could reject literal internal phase tags,
but all replay costs and original grades would still count. Not enabled yet.

### Experiment S0: probability-probe implementation checks

Three checks pass for strict0..10 parsing, fixed AUROC direction/tie handling,
Brier arithmetic and metadata/label exclusion. Task and task+prefix requests
use identical generation controls and resolved first-attempt configuration.
Prefixes are the first256 Unicode code points, with original length and
whether they cover the entire field recorded separately. The frozen archived
delimiter128 screen has60 selected initial attempts,54correct+normal and6
negative outcomes; original raw ledger/hash validation passes. No model calls.

S1 will compare task-only versus task+prefix with fixed no-thinking probability
prompts reviewed by Astra; all labels are joined after predictions are saved.
Five excluded warmup families per arm and balanced task/arm ordering, no retry,
no threshold fitting. Brier's constant-prevalence reference is explicitly
retrospective and does not constitute a deployable score. Six negatives and
known Dev selection limit calibration claims. All probe costs are additional;
no active saving is established. Planned raw output:
`results/strategic-20261111/success-task-prefix-v1/` after J2/draft runs.

### Experiment8192-5 result: original short256 completed all60

Retained60 measured tasks and16 warmups, all indexed hashes/raw costs reconcile,
server idle. Raw index SHA256
`c92126593934f4b7ab7b20eeda6c555bc6b41a95091ef44d710ea07a0ccafe57`;
strict derived comparison: `comparison-routed256-8192.json`.
54/60correct,59normally completed,37,190actual total tokens (**33.329% saved**),
535.747summed measured request seconds (**41.221% lower**, sequential warmed
runs). The same three baseline successes regress as with128 textual transition:
HumanEval130,59 and capped MATH345; HumanEval39 improves. Increasing the budget
from128 to256 does not recover these failures and increases cost. Reject this
candidate:3.333percentage-point quality loss, saving below50%, one cap. No
additional budget sweep is justified by this result alone. Next test the
already implemented concise-draft prompt rather than another arbitrary budget.

### S1 review fixes before inference

Astra found and the implementation closed two evidence-reader gaps: every
additionally read response/grade/fixture/plan requires index membership, and
all60 unique measured IDs must match the frozen Dev fixture and exact plan.
Completion status and stored grades are cross-checked against raw attempt0.
The score comparison additionally reports the intersection of valid A/B tasks,
so differential invalid outputs cannot masquerade as prefix benefit. Existing
three probability checks still pass; offline archived validation passes. No
inference yet. Few-shot J2 changes context length and message structure as a
package; any benefit is not isolated evidence of in-context learning alone.

### Strategic-path design update from the measured costs

Do not start three paths for every request. At three256-token prefixes,768
completion tokens have already been spent before judging or finishing; the
8192baseline averages929.68total tokens per task. Three independent API
requests additionally repeat prompts. A universal three-path starter therefore
cannot plausibly deliver a50% mean saving on this workload. Any branch width
must start at one, expand only when independent calibration predicts enough
quality benefit per *remaining total cost*, and count every abandoned prefix.

Separate signals/events: local error, probability of eventual correct normal
completion, and agreement between MTP draft and target. A local error is not
irrecoverability. Native live checkpoints/forks remain unvalidated; prefix
replay must be called replay and charged accordingly. Do not use repeated
same-model opinions as independent evidence.

Astra recommends a future passive native telemetry epoch before strategic
branching: primary draft-source fraction among exactly the first64 emitted
tokens,32/128secondary; do not fill short traces with a shorter surrogate.
Distinguish accepted draft, target correction after rejection, and bonus after
full acceptance. Accepted/proposed, accepted/actually-tested and draft-source/
emitted have different denominators. Exclude discarded verification replays,
post-stop nonemitted tokens and later tokens beyond the frozen window from
logical output counters; charge their actual compute separately. Forced
budget/transition tokens require their own category. Emit only small aggregate
counters and transition events at request end, without logit copies or GPU
synchronization. Overhead/invariance still requires a fresh identified build
and matched measurements; final-acceptance AUROC cannot set an early threshold.
No new native patch or speed claim is made yet.

The cheapest malformed-output guard is also limited: reject literal internal
phase tags or multiple code blocks only under an explicit single-code-block
output contract, excluding requests that ask to discuss such tags. Do not
silently select a convenient code block. Its charged baseline fallback can
improve format compliance, but cannot turn the current42.5% saving into50%
by itself, so it is deferred pending the draft-prompt result.

### Experiment J2 result: demonstrations improve the narrow detector

Completed210 requests (12warmups +198measured),155.593wallseconds, all outputs
valid, idle afterward, all issued costs known. Short prompt:49/66correct,
29/30errors detected but16/36false alarms;6,334total measured tokens,
34.197requestseconds. Reversed coding:always raw0, semantically predicts error
on every case,30/66correct,36/36false alarms;6,334tokens,33.990seconds. This
supports an instruction/coding sensitivity, not a calibrated binary confidence.

Fixed four-example prompt:64/66correct,29/30errors detected,1/36false alarms,
28/30pairs both correct;18,940actual measured tokens,71.821requestseconds.
All three arms including warmups cost33,530tokens. The fewshot package improves
this synthetic development diagnostic, but costs roughly287tokens/request
versus96 for short. Repeated family templates, artificial error prevalence and
prompt development prevent deployment-precision claims. No benchmark labels
entered this experiment, no paths were pruned, and no benchmark grade changed.
Raw evidence: `results/strategic-20261111/judge-binary-panel-v1/`.

This justifies a small subsequent independent synthetic replay-repair ablation
using the fixed fewshot detector, with correct/tentative prefixes and both
unchanged/generic-check controls. It does not yet justify deploying a pruning
gate or assuming these detector gains save tokens on real tasks.

### Experiment8192-6: concise-draft prompt — preregistered start

Test the already implemented `draft` request policy alone, without a native
reasoning budget or changed output parsing. Original task unchanged; append
the fixed instruction for concise notes (about five words/step when practical,
necessary calculation/checks retained). Same60 Dev tasks,15 excluded warmups,
medium thinking,8,192 cap, temperature0,seed4711,cachefalse,240s ceiling and
20minute supervisor. Same identified image/container, frozen original graders.
All raw requests and actual usage retained. Planned output:
`results/strategic-20261111/stratified60-draft-8192-dev/`.

### Repair-R0: append-only repair implementation and preregistration

Implemented `tools/reasoning_repair.py` and the identified diagnostic driver
`tests/probe-reasoning-repair.py`. No inference has run for this experiment.
Fresh deterministic synthetic seed7491305 supplies six matched correct/wrong
prefix pairs (two per arithmetic/logic/constraint family) plus three explicitly
unchecked hypotheses:15 cases, not15 independent problems. Four separately
seeded family warmups are excluded. All15 cases receive all three continuations:
unchanged replay, generic check, and specific critique. Cyclic arm ordering
balances positions. All arms share the same verification-oriented system prompt;
generic/specific notes have the same unverified/may-be-mistaken wrapper.

One fixed J2 fewshot binary detector runs per case. Only a valid error flag
triggers one no-thinking critique (48-token cap, at most15 words). Invalid
judge/critique or NONE produces no specific note and no retry, while retaining
all actual costs. The original prefix is never rewritten. Only the generated
critique, never a fixture explanation or gold, may be appended. Each medium
thinking continuation has512 completion tokens. Strict independently authored
synthetic answer contracts retain truncation/format failures. The driver saves
fixtures, conditional plan, sources, runtime identity and requests before
responses and joins labels afterward. All policy and experimental costs are
reported; Specific includes its judge and conditional critic. Paired gains and
damage are split by wrong/correct/tentative prefix state. External1190s timeout
plus internal1180s deadline preserves the20minute diagnostic bound.

Miraculix/Astra-medium reviewed the module and tests: no blocking error; adopted
matched note wrappers, explicit replay limitation, prefix-state harm reporting
and leakage tests for continuation requests too. Three unit tests pass. This
is replay of manually authored prefixes, not native KV continuation, and lacks
prefix-generation cost; even a successful result cannot establish production
speedup, recoverability of real Bonsai traces, or net token savings.

### Additional repair literature review (2026-11-11)

Primary sources inspected directly:

- [Tyen et al., error locations](https://arxiv.org/abs/2311.08516): separates
  mistake finding from correction; reported improvements with supplied locations
  do not establish an unaided detector. An out-of-domain trained classifier is
  conceptually compatible with the optional independent SLM, but overlapping
  BIG-Bench Mistake data would violate our benchmark separation policy.
- [Huang et al., intrinsic self-correction](https://arxiv.org/abs/2310.01798):
  documents degradation without external feedback. Supports measuring damage
  on originally correct prefixes, not only recovery on injected errors.
- [Liu/Meng, feedback control](https://arxiv.org/abs/2604.22273): models error
  introduction and correction rates separately. In its simplified two-state
  setting intervention benefits require `(1-accuracy)*ECR > accuracy*EIR`.
  This is a conceptual diagnostic, not an identified Bonsai guarantee; our
  paired damage/recovery counts are the immediately useful measurements.
- [Yang et al., confidence vs critique](https://arxiv.org/abs/2412.19513):
  emphasizes retaining correct answers as a distinct capability from correcting
  errors. Its training intervention is outside the frozen-main-weight scope.

No external result above is reported as a measurement on this host. Current
repair remains append-only, generated feedback may be rejected/ignored, and
local error detection never automatically discards a potentially recoverable
path. A future real-prefix diagnostic must first establish recoverability
against unchanged continuation, rather than label prefixes using final errors.

Repair-R0 warmup clarification before inference: each of the four excluded
family warmups unconditionally exercises the critic as well as detector and
all three continuation arms. This avoids an unwarmed first critic if all
warmup detector outputs are0. Measured cases retain exactly the conditional
rule above. Warmup-only work is excluded from policy timing and retained in
total experimental usage.

Repair-R0 driver review by Astra: critique warmup is now unconditional only
for excluded warmups; measured calls remain gated. Renamed reported notes to
`format_valid_nonempty_notes`: format validity does not prove semantic
correctness. Review found costs, unknown-issued-request handling and paired
controls consistent. No inference or benchmark grading was performed by Astra.

### Trace-T0: pinned reasoning-prefill inspection and adapter (offline)

Inspected pinned `common/chat.cpp` directly at revision
`f13265492743209a0fbedc2a2781af3f5f0eab13`. It parses the literal request value
`continue_final_message: "reasoning_content"` and the Qwen-compatible path
constructs an open `<think>` generation prompt from the supplied assistant
reasoning. The server task parser excludes prefilled assistant text from newly
emitted deltas. Source inspection is not proof of runtime/template compatibility.

Implemented experimental `tools/reasoning_trace.py`: append a maximum15-word
unverified note to the unmodified prefix and add an assistant reasoning-prefill
message, preserving the task and generation controls. Reject already closed
reasoning spans/structural delimiters rather than silently editing them. No
weights, cache ownership or production configuration changes. Three unit tests
pass (append-only/control preservation, closed-span rejection, protocol limits).
This is a new API request; it does not promise KV reuse, exact native-token-prefix
replay, state snapshots or branch resumption. All actual usage must be charged.

Before any Repair-R0 inference, added the explicit `--native-prefill` diagnostic
mode. We will test the three fixed synthetic arms using this more faithful
assistant-prefill protocol; the user-JSON variant remains a separately selectable
control design, not an interchangeable result. Same seeds/15cases/512 caps and
conditional critique rules. Any parser/truncation failure remains a failure;
there will be no automatic switch of protocol after seeing answers. Driver
captures this choice and the adapter checksum before calls. This preregistration
amendment makes no measured improvement claim.

Native-prefill diagnostic detail fixed before inference: retain the strict
synthetic `passed` rule (stop, nonempty newly returned reasoning and correct
visible final format), and additionally report `answer_contract_met` separately.
A prefixed derivation may finish without new reasoning, so that second count
helps interpret parser behavior; it does not turn strict failures into passes,
change any benchmark grader, or support production acceptance.

Trace-T0 review caught an actual protocol omission before any API call:
`server-common.cpp` rejects continuation together with its default
`add_generation_prompt=true`. The adapter now explicitly sets
`add_generation_prompt=false`; the unit test asserts it. Three tests pass again.
This was a development defect caught by Astra/source review, not a measured
model failure or a reason to exclude any benchmark result.

Trace-T0 followup review fixes before inference: reject an embedded opening
`<think>` too, and classify structural tags in critique output as invalid at
parse time. Specific then runs without the invalid note, charging the failed
critique, instead of aborting the experiment. Both modules' three-test suites
pass. Nonempty-new-reasoning remains a separately visible strict diagnostic
requirement, with answer-format correctness reported independently as already
preregistered; no original benchmark grader is changed.

### Compact-C0: one-factor combined policy implementation (offline)

After the draft screen exceeded the entire50%-target ledger before finishing,
Astra recommended one additional uncomplicated ablation: the existing fixed
COMPACT instruction on delimiter128's first eligible request. No extra judge,
new budget sweep, output extraction change or benchmark-specific rule. It would
need about13% further token reduction relative to delimiter128 and must also
remove its quality losses; there is no expectation guarantee. Full compact alone
has a weaker~10% small-screen saving signal and is lower priority.

Implemented `tools/reasoning_experiments.py` separately, preserving the exact
archived `reasoning_variants.py` and original controller sources. The only
changed factor is `apply_policy(first, 'compact')` when the delimiter route is
eligible. Date bypass,128 budget, empty transition, output checks and charged
baseline fallback remain identical. Three unit tests pass: exact one-factor
request change/bypass, real recorded attempt ledger/replay, and unchanged legacy
transcripts. The first ledger test failed because its synthetic task omitted
the boolean witness's required colon; corrected the test input, not the checker.
No inference has run. Main benchmark integration waits for the current source
freeze to end. This remains an exploratory Dev ablation; no holdout is opened.

### Experiment8192-6: draft result — incomplete, target already impossible

The fixed draft invocation ended with a transport timeout after1155.2343s
(2026-11-11T18:54:10Z), within its20minute supervisor. Only29 measured responses
are fully retained:27 correct, two coding caps (HumanEval/32 and/39). Those
returned responses alone consumed52,785 actual total tokens. The30th measured
request, MATH algebra/892, timed out with unknown usage;30 further planned tasks
were never issued. No full-suite saving or60-task accuracy is computed. Even
the retained cost lower bound already exceeds the27,890.5-token50% target for
all60 tasks. The completed subset is not a fair replacement benchmark.

The finalizer observed a busy server, so the raw report correctly remains
incomplete and its accounting unknown. A separate subsequent `/slots` capture
confirmed idle before any further inference; do not rewrite the original report
or invent the timed-out request's usage. The stricter full-run comparer should
reject this run rather than conceal unknown work. Raw directory:
`results/strategic-20261111/stratified60-draft-8192-dev/`, index SHA256
`4fa1279ded031c32bccdab3b4a0acd05a6dea5fc2393c35002724a2f18f10b8a`.
Separate idle evidence `post-draft-slots.json`, SHA256
`07232d4b0d27a597272905ab30b9243f26ae36ce9e1bc11d2580b1ad61ba3085`,
verified2026-11-11T18:55:14Z. No production change or holdout promotion.

After this run's source freeze ended, integrated Compact-C0 through the new
experiment module, adding its source to benchmark/probe snapshots and exact
replay checks. Original variant/controller files remain unchanged. Benchmark12,
comparison4 and new experiment3 unit tests pass. No compact-delimiter inference
yet. Sources for the following S1 and R0 runs will be frozen again individually.

Compact-C0 exact screen plan saved before inference at
`data/research/strategic-20261111/compact-delimiter-plan.json`: all60 Dev tasks,
16 excluded warmups,128 native budget,8192 completion cap, medium/temp0/seed4711,
cachefalse and1190s supervisor. Compare against both the matched full baseline
and delimiter128 one-factor reference. Necessary Dev screen gate:56+ correct,
all60 normal completions, known total ledger<=27,890 tokens. Even passing cannot
prove population noninferiority<=0.5pp. No individual-failure prompt revisions
within this ablation and no holdout/full-original-benchmark evaluation yet.

Draft validation: the strict comparison command rejected the incomplete draft
run with `Server was not confirmed idle`, as intended. The separate later idle
observation does not retroactively repair the original evidence or unknown cost.
Retained aggregate records, including unknown costs, now live in
`data/research/strategic-20261111/cap8192-measurements.json`.

### S1 result: task-only vs prefix0..10 prediction — weak, costly signal

Completed all120 measured predictions plus10 excluded family/variant warmups in
120.8619s; all60 tasks valid in both arms, all issued costs known and server idle.
These predict the observed delimiter128 first attempt, not an unseen fallback.
Task-only emitted only0(9cases) or10(51): AUROC0.601852 and Brier0.183333.
Prefix emitted only0(2) or10(58): AUROC0.574074 and Brier0.100000. The retrospective
54/60 prevalence Brier is0.09, not an available deployable calibrated prediction.
Task score0 included two failed and seven successful attempts; prefix score0
included one failed and one successful attempt. No threshold is fitted or used.

Actual measured task-only cost:16,913 prompt+171 completion=17,084 tokens and
47.6028 request seconds. Prefix:25,000+178=25,178 tokens and60.0223 seconds.
Including excluded warmups, the complete diagnostic consumed45,548 tokens.
Thus an ostensibly one-number judgement is not a one-token total-cost decision;
prompt replay dominates and universal per-task probing alone consumes much of
the27,890-token target before answering. Prefix context did not improve ranking
in this screen. There are only six negative outcomes, so neither AUROC nor
calibration establishes population behavior. No real-path pruning or benchmark
grading changed. Do not promote this as a calibrated routing gate.

Raw evidence: `results/strategic-20261111/success-task-prefix-v1/`; index SHA256
`5e254c1ab4b7e5d932e65add5ce1c5e0ecd880aa170cd0c9a12c795931f5880f`.
The preregistered synthetic append-only repair test remains useful as an
integration/recoverability diagnostic, but these judge costs strengthen the
case against universal per-chunk self-evaluation. Selective or cheap native
signals would need separate validation.

### Repair-R0 result: specific notes help recovery, universal checking is costly

Completed the preregistered assistant-reasoning-prefill experiment in77.4590s,
with all15 measured cases in all three arms and excluded shape/family warmups.
All45 measured continuations finished normally with nonempty newly returned
reasoning; therefore strict passes equal visible-answer-contract correctness.
Unchanged:10/15 correct,1,741 total tokens (1,446 prompt+295 completion),12.7971
request seconds. Generic:8/15,1,882 tokens,10.2109s. Specific:13/15,6,707 tokens
(6,372 prompt+335 completion),32.6045s including all detector and critic work.
All experimental calls including controls and warmups consumed13,438 tokens.
All costs are known, no issued requests are unaccounted, and server was idle.

Specific gained three cases over unchanged and damaged none in this tiny
screen; all three gains were originally erroneous prefixes. Generic gained
none and damaged two originally correct arithmetic prefixes. All three tentative
hypotheses remained correct. The detector flagged4/6 erroneous prefixes with
no false alarms among6 correct+3tentative; all four generated critiques met the
format contract. The two missed arithmetic errors remained wrong in Specific.
One other erroneous prefix self-corrected without intervention, confirming
that a local error need not imply a doomed path. No inference was pruned.

This validates the pinned assistant-prefill protocol and demonstrates useful
append-only notes on controlled synthetic errors. It is not evidence for a
net token saving (Specific costs3.85x the unchanged replay), real-prefix error
recognition, preserved native tokenization/KV state or population quality.
Six matched pairs are not15 independent problems; zero observed damage is not
a small-error-rate guarantee. Original benchmark graders remain unchanged and
no benchmark data entered the detector demonstrations or synthetic generator.

Raw evidence: `results/strategic-20261111/repair-native-prefill-v1/`; index SHA256
`a8a1592da45904a65af7a19dcbc71a27c85b862c555bc90e2e6aecf0943842ed`.
Keep specific repair as an optional, selective intervention candidate; reject
universal per-chunk judgement and generic repeated self-checks as currently
costly or harmful. Next fixed full60 ablation is Compact-C0, after offline checks.

### Followup regression validation and final research triage

The complete offline regression script initially stopped at the mock image
HTTP server because the workspace sandbox forbids socket creation. Repeating
`bash tests/run-regressions.sh` with local socket access completed with exit0;
retained log: `results/strategic-20261111/regressions-followup-unrestricted.log`.
This covers the new controller, cost/replay audit, detector, repair and trace
contracts as well as the existing offline repository fixtures. These fixtures
are not fresh GPU/image acceptance tests. The initial failed log is retained.
The repeat overlapped the beginning of Compact-C0; concurrent host fixture work
is an additional timing confound, so its latency remains descriptive.

A further primary-source search reviewed
[Answer Convergence as a Signal for Early Stopping in Reasoning](https://aclanthology.org/2025.emnlp-main.904/)
and [When Is Thinking Enough?](https://aclanthology.org/2026.acl-long.1080/).
The former includes training-free answer consistency and a closing-think logit
boost based on maximum minus mean vocabulary logit. Its own Table1 shows large
quality losses for several harder-task/model combinations. An arbitrary static
API logit bias would be a different method; neither is evidence for this
Bonsai quality margin. The latter checks thought sufficiency at reflection
signals instead of after every chunk. This is a candidate mechanism, but still
requires model calls and validation; S1 gives no reason to assume a reliable,
cheap Bonsai sufficiency detector. No external result is a host measurement.
No additional parameter sweep is justified by these papers alone.

Miraculix (Astra medium) reviewed R0/S1 and the planned next steps. Specific
repair is useful as a selective capability, not a token-saving result;
near-binary S1 scores do not justify path pruning. Public prompt examples can
provide objective coding counterexamples, but their observed coverage is low
and baseline replay makes the saving target harder. Early native MTP/phase
counters remain passive infrastructure until a concrete, leakage-free decision
hypothesis is specified. If the fixed Compact-C0 ablation also fails the joint
gate, close this simple-policy search with defaults unchanged rather than
promote an unqualified candidate. Preserve all negative results and reserve a
separate research phase for any materially new, testable hypothesis.

The read-only Astra review of the final experimental controller, trace adapter
and repair driver found no new critical leakage or cost issue. It reiterated
the supplied-prefill distinction: an immediate correct closing of the span
could fail the strict nonempty-new-reasoning requirement. All45 measured R0
continuations actually returned new reasoning, so this did not change R0.
Failure while hashing missing source files in finalization remains a robustness
limit; no sources were missing or changed in these completed runs.

After adding the isolated experiment dispatcher, all four existing8192
comparisons were rerun without inference. Their hashes,60-task totals, paired
wins/losses and accounting reproduced exactly. Outputs end
`comparison-{routed128,routed32,delimiter128,routed256}-8192-rechecked.json`;
current comparer SHA256
`4481be5803bd5d22fa676ca775f896dd1557b785264920b0bff2d9029a955276`.
Original comparison artifacts and raw evidence were not overwritten.

### Compact-C0 result: compact instruction worsens the delimiter tradeoff

The fixed full60 ablation completed all planned76 requests (60 measured and16
excluded warmups) in581.0444 seconds. All measured attempt costs are known,
sources stayed unchanged and the server was idle. The run correctly exits1
with acceptance status incomplete because one returned answer hit8192 tokens;
the capped case remains a failure with all8,329 prompt-plus-completion tokens.
The strict checksum/replay comparer retained all60 pairs and the original
unchanged graders. No failed task was removed or regraded.

Measured result:51/60 correct,59 normal completions,10,021 prompt+24,812
completion=34,833 actual total tokens;506.4517 summed request seconds. Against
baseline56/60 and55,781 tokens this saves37.5540% tokens and44.4354% request
time, but loses8.3333 percentage points. There are seven paired losses and two
wins. Warmed timings are descriptive; host regression fixtures overlapped the
beginning of this run, and run order/thermal conditions are not randomized.

The one-factor reference delimiter128 scored54/60,60 normal with32,058 tokens
and449.6542 request seconds. Adding only the existing COMPACT instruction
therefore increases tokens8.6562%, increases time12.6314%, and loses three net
answers (five losses, two wins). Reject the combination; do not tune its prompt
on the individual failures. The preregistered joint gate fails both cost and
quality. No full original benchmark or independent holdout is opened.

The capped answer reveals a concrete failure mechanism: reasoning_content had
443 characters, but visible content had29,433 characters,125 lines and67 unique
lines. It emitted no literal closing-think tag. Thus short hidden reasoning can
be followed by runaway visible output; controlling reasoning alone is
insufficient. This does not validate an online repetition stop or an alternate
extraction rule. The full output stays failed under the original grader.

Raw evidence: `results/strategic-20261111/stratified60-compact-delimiter128-8192-dev/`;
index SHA256
`0965d1a102ae247b1d5cade73e8935fbd7b13014a5a5ee4503b09b1381b01c34`.
Strict analysis: `comparison-compact-delimiter128-8192.json`; the separately
retained `comparison-compact-one-factor.json` joins the two audited comparisons
through their identical baseline index. Passive analysis is retained as
`diagnostics-compact-delimiter128.json`. Aggregate measurements, without task
answers or routing training data, are in
`data/research/strategic-20261111/cap8192-measurements.json` and
`feedback-measurements.json`.

### Decision after the expanded search

No tested policy meets the joint50% actual-total-token reduction and at most
0.5-percentage-point quality-loss objective. The strongest full60 total saving
is46.4728% for routed32, with52/60 instead of56/60. Delimiter128 gives a more
moderate42.5288% saving and54/60, still a clear quality failure. Increasing the
budget to256 did not recover those losses, and draft prompting did not finish
the full suite. No policy is promoted and production defaults remain unchanged.

The native append-only repair capability is implemented and API-validated on
controlled prefixes, but costs3.85x unchanged replay in that screen. Universal
self-judgement and numerical prefix success estimation are rejected as current
routing mechanisms. Errors can recover without intervention, so no binary
error label is used to prune a real path. A future phase needs a materially new
hypothesis, such as validated cheap early signals or safe detection of runaway
visible output, plus fresh matched evidence. Native KV branching, an auxiliary
SLM and active DeepConf pruning are not implemented production capabilities.
The60-task results remain exploratory and cannot demonstrate a0.5pp population
margin; original benchmark evaluation is deferred until a candidate is frozen.


## 2026-11-12 — C1 preregistration: Caveman-inspired internal reasoning

User requested web research into Caveman and a "Think like a Caveman" trial.
The local skill and upstream SKILL.md shorten prose while preserving payload;
the upstream [benchmark documentation](https://docs.caveman.so/caveman/benchmarks)
explicitly does not demonstrate thinking-token savings. Its response-only
figures cannot be treated as total-token savings on Bonsai. The primary
[CAVEWOMAN study](https://arxiv.org/abs/2606.24083) reports output compression
benefits but input compression regressions on its tested models. These are
external measurements, not evidence for this host or this reasoning policy.

Astra medium reviewed one proposed instruction and recommended explicitly
restricting its style to internal reasoning, preserving final explanations and
necessary uncertainty. That wording is frozen before inference in
[data/research/strategic-20261112/caveman-plan.json](data/research/strategic-20261112/caveman-plan.json).
The experimental policy adds only that system instruction. All60 Dev tasks,
15 excluded warmups, medium effort, completion cap8192, temperature0, seed4711,
and cache disabled remain fixed. No routing, judges, native reasoning budget,
repair, or fallback. No hidden labels or tests reach inference. Original
grading and code execution remain unchanged. Count actual prompt+completion,
including instruction overhead; reasoning retokenization is supplementary.

Compare against the checksum-bound historical 56/60,55781-token baseline on
the same runtime. Require all60 normal completions, no paired losses, at least
56 correct, at most27890 measured tokens and shorter measured request time for
a promising screen. This does not establish the population quality margin.
Timing across dates is descriptive, subject to host conditions. No prompt
variants will be selected using these results. A returned cap is a failure;
unknown transport usage precludes whole-suite claims.

Additional source audit before interpreting C1: CAVEWOMAN changes decoder
caps across its compression levels (400/300/200/150/20), leaves optional
Qwen3.5 thinking off, and describes hidden-reasoning accounting limitations.
Its percentage savings therefore do not isolate reasoning-style effects under
our equal8192-cap contract. Its pricing-weighted cost is also distinct from our
unweighted actual prompt+completion token objective. C1 changes none of these
controls and uses the original graders and answer-extraction rules.

### C1 result — negative and incomplete within the 20-minute ceiling

Raw immutable evidence: `results/strategic-20261112/stratified60-caveman8192-dev/`. Elapsed 1155.501s,
15 excluded warmups,23 measured answers returned,24th request timed out,
36 tasks unissued. The23 returned answers contain20 correct normal answers
and three8192-token caps (HumanEval32,39,64). Actual returned measured usage
is **52394 tokens**, only a lower bound: the timed-out MATH345 request has
unknown usage. No whole-suite accuracy, total cost or saving is reported.
The overall clock reduced that last request to about41.733s; this was a
remaining-deadline timeout, not a demonstrated240-second per-task failure.

On the identical23 returned task IDs, historical baseline scored
22/23 with
31496 actual tokens; candidate20/23
with52394. Two known paired losses: HumanEval32 and64; no known wins.
This subset is descriptive and biased by frozen request order, not a whole
benchmark comparison. HumanEval39 was capped in both arms. MATH345 remains
unresolved; its missing result is not imputed or silently assigned a known
cost. Summed measured request seconds on the23 returned pairs were
537.377 baseline and
1007.957 candidate;
sequential timing across dates is descriptive.

The fixed50% target allows at most27890 measured tokens; the known lower
bound already exceeds it. Thus the negative cost decision does not depend on
the missing responses. The strict comparer refused acceptance because the
server was still busy at finalization; unknown request usage also prevents
a complete comparison. No audit rule was relaxed, raw evidence rewritten,
failed task dropped, or grader changed. No fallback was issued after timeout.
A later idle observation is recorded separately from the original finalizer.

Passive inspection of capped HumanEval32 found294 nonempty reasoning lines,
227 unique, median5 words per line,67 repeated-line occurrences, and no visible
answer. Short fragments did not ensure a short reasoning chain. This does not
prove that repeated lines are invalid or provide a safe pruning signal.
The candidate preserves correction and necessary checks but fails the joint
objective. Reject this particular frozen instruction; do not generalize to
every possible Caveman prompt or select a new wording using these scores.
Production settings and the independent holdout remain unchanged.

Checksum-bound aggregate: [caveman-measurements.json](data/research/strategic-20261112/caveman-measurements.json).

C1 post-run verification: image, container, launch arguments, executable, model
identities, fixture hash, grader AST and coding-runner hash all match baseline.
Every captured source hash still matches the working source. Later read-only
slot observation at 2026-11-12T06:40:59.464367+00:00 confirms
server_idle=true; this does not recover the missing API usage
or change the immutable report's busy finalizer state.

C1 implementation validation: `tests/run-regressions.sh` passed in full with
local mock-socket access outside the sandbox. Retained log
`results/strategic-20261112/regressions-caveman.log` SHA256
`6a129b229729813716fe9911299c61fcac841e2cb65f89e7daa245d8b448e74c`. Changed Python files parse
without bytecode output; all new research JSON parses. Documentation website
regenerated through `node tools/build-docs.mjs`. No runtime image rebuild was
needed because only an opt-in host request instruction changed. No production
configuration, original grader, hidden tests, benchmark fixtures, or holdout
was modified. The failed inference screen remains failed independently of
the passing offline implementation checks.

## Prospective sampler and bounded-first series (2026-11-12)

Delivery is fixed at 18:00 Europe/Berlin (17:00 UTC). Before any new inference,
[the prospective plan](data/research/strategic-20261112/prospective-profiles-plan.json)
freezes N1 official Thinking sampling, N2 DRY with greedy sampling, N3 bounded
first attempt, N4 bounded first attempt with explicit public code-format guard,
and N5 official sampling with the existing routed delimiter. Every reasoning
budget is explicitly 128; the outer baseline cap remains 8192 and effort medium.
All use the unchanged sixty development tasks and original graders, excluded
warmups, fixed seed4711 and actual all-attempt prompt+completion accounting.
No success-dependent replacement or hidden-test feedback enters a policy.

The current official model card recommends Thinking temperature1/top_p.95/
top_k20/min_p.05/presence0/repeat1. Its published benchmark profile instead uses
min_p0. The historical host baseline is greedy; N1 deliberately tests the
recommended sampler as a policy intervention, not a silently changed baseline.
One seed gives one stochastic realization. [Official model card](https://huggingface.co/prism-ml/Ternary-Bonsai-2-27B-gguf/blob/main/README.md).

DRY targets continued exact sequence repetition rather than every recurrence
of a token. The paper is motivation, not evidence for this model or coding.
The pinned server schema supports its fields, and the pinned sampler creates
DRY before the temperature sampler; accepted-token history and sampler cloning
are implemented. Defaults and observed API settings are retained in raw run
artifacts. N2 freezes multiplier.8, base1.75, allowed length4, window1024 and
breakers newline/colon/double quote/asterisk. [Primary paper](https://arxiv.org/abs/2608.22761).

N3/N4 cap only eligible first attempts at512 total completion tokens. Existing
date routing bypasses this cap; it is not calibrated difficulty. A fully returned
cap with consistent actual usage may trigger exactly one original baseline
request, after an indexed server-idle observation. Transport failures never
retry. A cap in the selected last attempt remains a failed task with all costs.
N4 checks only an explicitly requested single Python code block; it neither
changes extraction nor treats format compliance as correctness. Active execution
of public examples is deferred in this ablation. N5 applies official sampling
also to date-routed first attempts, while bypassing their reasoning budget;
its fallback remains the unchanged original greedy request.

Miraculix (Astra medium) supplied the research brainstorm and a separate design
review. The review required a real retained idle gate, explicit128 budget,
precise date/sampling semantics and retained selected-cap failures. The harness
and strict comparer now enforce indexed idle evidence for new-profile retries;
older controllers retain their archived implementation and replay semantics.
Five new controller tests pass, alongside twelve benchmark and four comparison
contract tests. No runtime rebuild, production default, grader or fixture changes.

Additional research: REFRAIN combines redundancy discrimination and adaptive
thresholds; its judge/transition costs would need host measurement. DoubtLess
uses two small-model logit distributions per reasoning step and requires native
integration plus a memory/runtime budget, so it is deferred. A recent early-stop
audit reinforces measuring decision costs and reasoning that continues after
forced termination. These are research alternatives, not implemented or measured
claims. [REFRAIN](https://aclanthology.org/2026.acl-long.1256/),
[DoubtLess](https://arxiv.org/abs/2610.18862),
[early-stop audit](https://arxiv.org/abs/2611.00166).

The report will rank only fully costed sixty-task candidates by paired losses,
then actual total tokens, then measured API seconds; baseline is separate.
Incomplete arms remain visible without a full-suite rank. None of these small
shared development screens can establish the requested0.5-percentage-point
population margin. A further matched baseline repeat is planned if time permits.

The source review also considered [Answer Convergence](https://aclanthology.org/2025.emnlp-main.904/):
its direct end-of-reasoning logit adjustment is an adaptive distribution-based
intervention, not equivalent to a constant API logit bias. Its published tables
include substantial math accuracy regressions for unsupervised consistency and
logit adjustment, so token reduction alone cannot justify deploying either.
[Termination steering after pruning](https://arxiv.org/abs/2610.19934) motivates
separating failure to stop from failure to solve. It studies weight pruning;
this is not direct evidence about Bonsai's ternary quantization. Residual-stream
steering would require native hooks and separately obtained calibration data.
Neither method is represented as a completed host experiment.

The REFRAIN full text uses output likelihood as its online reward proxy and a
small sentence encoder for semantic redundancy; segmented generation still
incurs re-entry overhead. This is more specific than an additional full LLM
judge per checkpoint. It remains a possible future CPU-scoring controller,
subject to measured prefix continuation cost and correction-preserving gates.

Further source review during N1 (not additional host measurements):
[DART](https://arxiv.org/html/2606.23181v1) compares two short direct drafts,
then spends reasoning on disagreement. Its coding equivalence uses a 50/50
split of each problem's tests. That protocol is incompatible with this project's
untouched hidden-test contract; no benchmark tests may enter routing. A possible
adaptation would need public prompt examples or a stricter text/AST agreement
rule, with every draft charged. The paper also warns that multiple-choice
agreement is weaker and that false agreement remains a failure mode. No DART
controller has been tested here.

[Mid-Think](https://arxiv.org/html/2601.07036v1) combines structural template
triggers rather than another natural-language brevity instruction. Its Qwen3-14B
MATH500 table reports 92.1% at2589 average output tokens versus94.4% at4904
for Think. That published tradeoff exceeds our allowed quality loss and does
not establish transfer to Bonsai's template. Any prefill experiment must retain
visible reasoning costs and the unchanged answer grader.

[LearnStop v2](https://arxiv.org/html/2606.30852v2) makes probe overhead central:
a reported policy saves32% under KV forking but costs121% extra with repeated
black-box prefilling. Its matched lost-correct risk target is15%, far looser
than our requested0.5-percentage-point accuracy margin. This reinforces trying
native in-flight stopping before expensive repeated-prefix judge calls. The
pinned server exposes reasoning_control and reasoning_end; functional streaming,
control delivery, UTF-8 fidelity and final usage must pass independent synthetic
preflight before any benchmark use. Availability of a hook is not a measured
optimization or evidence of correctness.

Version correction after Miraculix checked the current [DART v4](https://arxiv.org/html/2606.23181v4)
(October3): unlike v1's split description, v4 explicitly states that coding
routing reads the same reference tests used for scoring, making accepted-code
correctness true by construction. It also reports overlap between entropy-map
probe tasks and math evaluation. These results cannot support our clean-test
claim. We retain the draft-agreement idea only as a hypothesis with independent
public-input checks. Miraculix also noted that the native control ACK does not
check the force function's Boolean return; a successful HTTP response alone
cannot establish that reasoning actually ended.

### N1 completed: official recommended sampling (2026-11-12)

Sixty measured tasks,16 excluded warmups; all measured attempt costs known.
Result:57/60 correct versus56/60 historical baseline;59/60 normal finishes,
with MATH345 reaching8192 and remaining a failed task. Actual prompt+completion
usage51365 versus55781 (-7.92%); measured API/controller time864.49s versus
911.46s (-5.15%). Paired losses: MATH345; paired wins: HumanEval39 and
MATH algebra892. All18 coding tasks pass. This single seeded stochastic run
improves the aggregate score but does not meet50% savings and does not establish
quality noninferiority. One cap keeps acceptance status incomplete; it does not
hide its cost. Strict checksum/replay comparison passed; run index SHA256
`9fdcf23e8abb54f813e96e8709fbab31c1598d7ad4a166a359d0dfd476a3a192`.
Raw: `results/strategic-20261112/stratified60-official-sampling8192-dev`;
comparison and committed metadata preserve the full paired result.

### N2 completed unsuccessfully: DRY greedy (2026-11-12)

The frozen DRY .8/base1.75/allowed4/window1024 arm ended after1095.06s
with HTTP500 on its23rd measured request (MATH intermediate_algebra1422).
Sixteen warmups were excluded. The22 fully returned measured tasks score
13/22 and consume45266 actual prompt+completion tokens in820.55s.
These tokens are a lower bound: the failed request has unknown usage, and
37 tasks were never issued. Full-suite accuracy and total usage remain unknown.
The final slot snapshot confirms idle. Strict comparison rejects the missing
response evidence, so this arm is unranked rather than extrapolated into a
sixty-task result. Raw evidence and committed metadata retain the failure.

Further primary-source review: [Dynamic Early Exit in Reasoning Models](https://proceedings.iclr.cc/paper_files/paper/2026/hash/8df90a1440ce782d1f5607b7a38f2531-Abstract-Conference.html)
uses confidence in trial answers at transition points. Its external reductions
do not establish that our Bonsai confidence estimates can select safe exits.
[Terminator](https://terminator-llm.github.io/) trains a separate hidden-state
probe, with threshold/window voting. This meets the unchanged-base-weight idea
but needs new nonbenchmark training data and native activation access. Existing
Qwen3 probes cannot be assumed calibrated for ternary Bonsai2. Neither method
is a measured host optimization in this work.

N2 server-log detail: the pinned parser rejected generated text with
"The model produced output that does not match the expected peg-native format."
Visible generated text exists in the checksum-bound log, but it is not an API
response with actual usage. It is not reconstructed into a scored answer or
used to invent missing token counters.

Candidate mechanism review, not an inference experiment: answer-only GBNF
constraints might prevent visible analysis or multiple Python blocks after
a reasoning cutoff. Source inspection of the pinned Prism chat.cpp
(revision f13265492743209a0fbedc2a2781af3f5f0eab13, SHA256
`aff2acfff3ac8ca8a931c25626cf7461e07f8ace6fb112c94a30d4d8751199d6`)
shows that the live template selects the specialized Qwen3-Coder path. That
path creates grammar for tools/response-format and does not forward arbitrary
`inputs.grammar`; server-common also overwrites body lazy-grammar settings
with template-derived values. A custom chat-body grammar therefore cannot be
assumed active. No native patch or grammar benchmark was performed. A future
implementation requires positive synthetic constraint tests and a matched
runtime baseline; silently adding a grammar field would not be evidence.

### Prospective native event-exit mechanism (not yet measured)

Miraculix reviewed the independent preflight and proposed an exact-loop-only
first policy. Parameters are frozen in native-event-exit-plan.json before any
benchmark use:1024 received reasoning characters minimum,4096-character window,
three identical complete paragraphs of at least128 characters, CRLF-only
normalization, no trigger after visible answer text, one control and no replay.
Four synthetic unit tests pass across SSE chunk shapes, partial/two/short
repetitions, legitimate corrections, old-window exclusion and visible-answer
exclusion. These tests establish detector semantics only. They do not measure
model quality, token savings, native transition or latency. Full live integration
and the independent positive/negative control preflight remain required.

### E0 offline opportunity check: zero exact-loop triggers

Applied the already-frozen detector to all60 checksum-audited historical
baseline reasoning traces, examining every complete-paragraph boundary after
1024 characters. It triggers on0/60 traces. Parameters remain unchanged.
This is a negative opportunity finding, not a model intervention or token/time
measurement: original responses were nonstreamed and any live buffering differs.
The conservative exact-loop mechanism is therefore unlikely to contribute
material savings on this baseline. Native control preflight still has value
as infrastructure, but the detector must not be loosened post hoc to manufacture
a result. Committed native-trigger-opportunity.json binds the derived report.

### N3 completed: bounded delimiter with baseline replay

Full60-task screen and16 excluded warmups completed normally. Result57/60
correct,60/60 normal, all18 coding tasks pass. Actual all-attempt prompt+
completion tokens46422 versus55781 (-16.78%); API/controller time728.25s
versus911.46s (-20.10%). No paired baseline-correct task is lost; HumanEval39
is gained. This is the strongest observed development-quality preservation
so far in this series, but the fallback expense leaves savings far below50%.
Strict checksum/replay comparison passes; candidate index SHA256
`bc194e891b9e1a0fd359ad04738ce9cb9736b378b23efd75dbd9fd77ea60d544`.
The shared60-task development set does not establish0.5-point noninferiority.
Raw: results/strategic-20261112/stratified60-bounded-delimiter128-8192-dev.

### Prospective continuation ablation and independent contract test

N3's nine known-cap fallbacks cost20914 actual total tokens in baseline
replays. Every one already contains visible answer text. This motivates
continuing a returned capped prefix instead of discarding it. Miraculix is
reviewing the implementation. The independent synthetic preflight is frozen
in continuation-preflight-plan.json before execution: four independent number,
Python indentation/string and Unicode prefixes, full-prefix-return contract,
actual usage, normal completion and idle checks. Three helper tests pass.
No live continuation or savings measurement has occurred yet. Synthetic prefix
usage is explicitly unmeasured fixture data and excluded from actual usage.

The proposed first ablation keeps N3's first attempt and replaces only its
known-cap replay when both reasoning and visible content exist unambiguously.
The second allowance is8192 minus actual first completion tokens. All new
prefill and generated tokens count; this reconstructs a text prefix and is not
a KV checkpoint resume. Other risk checks and graders remain unchanged.

### Additional primary-source review: intrinsic termination signals

[ThinkBrake](https://aclanthology.org/2026.findings-acl.1095/) compares the best
continuation logit with the end-thinking logit at sentence boundaries. Its
reported Qwen3 default margin is0.1. The logit difference avoids a separate
softmax or auxiliary judge; this is a promising native-sampler mechanism, not
a measured Bonsai result. Its oracle-stop analysis and optional DPO extension
are separate from the training-free method and cannot be presented as our
clean achievable quality. A sampler implementation must preserve speculative
verification order, cloned state and checkpoint rollback, and needs a new
matched image baseline and positive functional tests.

[SyncThink](https://arxiv.org/html/2601.03649v1) instead compares the end-token
rank with a time- and entropy-dependent threshold. It needs full-distribution
rank/entropy, which has a less attractive instrumentation cost here. Its
aggregate improvements on other models do not establish our0.5-point margin.
[Budget Guidance](https://aclanthology.org/2026.findings-acl.1866/) leaves main
LLM weights fixed but adds a learned remaining-length predictor; a Bonsai
predictor and independent training corpus would still be required. None of
these external results are measurements from this host.

Miraculix review before continuation execution: require an actual returned cap
followed by an independently idle continuation, exact synthetic arithmetic/copy
outputs, and detection of nonadjacent duplicate prefixes. The preflight plan
was amended before any API execution, retaining previous source hashes.
Source-integrity and final-idle checks are now independent. A continued wrong
prefix may still cause later repair blocks and grader failure; no repair or
extraction change is permitted to conceal that outcome.

### N4 completed: bounded delimiter plus explicit format guard

Full60-task screen and16 excluded warmups:57/60 correct,60/60 normal,
all18 coding tasks pass, no paired baseline loss, HumanEval39 gained. Actual
all-attempt tokens47766 (-14.37% against55781 baseline); API/controller
time706.82s (-22.45% against911.46s). Compared with N3, the format guard
costs1344 extra tokens without a quality gain. Sequential time is lower but
clock/order variation is not isolated; no speed benefit from the guard is
proved. Strict checksum/replay comparison passes. Candidate index SHA256
`93bf6c8e0c1b05474d1bb9638ba1e03361959c04c220112346fea66e95dd0450`.
Raw: results/strategic-20261112/stratified60-bounded-format128-8192-dev.

### Additional primary-source review: quantization-specific marker penalties

[Lotfi et al.](https://arxiv.org/html/2606.00206v1) connect aggressive PTQ
with unnecessary reasoning branches and test fixed negative logits for a
published set of hesitation markers. They report12–23% thinking-token
reductions on other model/quantizer combinations. This is training-free and
requires no judge calls; it is particularly relevant to our low-bit model,
but their result is not a Bonsai measurement or a total-token guarantee.
Their best-accuracy sweep table is not a fixed, independently confirmed
operating point. We must predeclare our own strengths and retain all outcomes.

The cheap API prototype would affect final text too. Suppressing broad words
can damage code, literal strings, or necessary correction of an early mistake.
A preferable native version applies only inside reasoning, with exact
tokenizer-bound marker IDs and no penalty to constituent subtokens of a
multi-token word. Compare a conservative external marker subset with the
published set explicitly; neither may be selected using benchmark answers.
Miraculix is reviewing this alternative alongside ThinkBrake. No live marker
penalty experiment has run yet.

[ASAG](https://arxiv.org/html/2606.15070) combines attention-state signals,
confidence probes and trap interventions. Attention extraction is not a cheap
drop-in for our Flash-Attention/recurrent hybrid runtime; probe and cache
reconstruction costs must count. [ACS](https://arxiv.org/html/2609.34590)
tests answer stability during chunked long-input reading. Its results do not
directly establish early stopping of generated reasoning, and repeated answer
probes would add prefill cost here. Both remain secondary research leads.

### N5 completed: official sampling plus routed delimiter

Full60-task screen and16 excluded warmups:49/60 correct,59/60 normal,
38910 actual total tokens (-30.25%),616.79s API/controller time (-32.33%).
Eight paired baseline losses and one gain (HumanEval39): seven fewer correct
answers overall. This combination fails the quality requirement decisively.
The intermediate-algebra345 answer reaches the8192 cap. All returned costs
remain included; strict checksum/replay comparison passes. This completes the
frozen five-profile series without adjusting policies during execution.
Candidate index SHA256
`8b7647c48a5325de1d0743d4d1d18c67229f7240e06c859cb9e7def79359d020`.
Raw: results/strategic-20261112/stratified60-official-delimiter128-8192-dev.

### Native control preflight completed

Independent synthetic preflight passes,2168 actual total tokens across all
generations. Plain, ordinary SSE, and armed-but-untriggered outputs/usage
match on Unicode copy and arithmetic. A distinct forced-only sentinel is
absent without control and appears after a successful manual transition;
the controlled stream finishes normally with known usage and DONE. Repeated,
late, unknown-ID and invalid-action checks are retained. Source hashes and
final idle state pass, with checksum-bound raw SSE and server logs.
This proves the tested transition, not exact token-position control or
benchmark quality/savings. The conservative exact-paragraph loop detector
still has0/60 opportunities on the archived baseline, so no full no-op
benchmark is justified. Raw: results/strategic-20261112/native-control-preflight.

### Continuation preflight failed; no60-task authorization from this gate

The four synthetic calls cost218 actual total tokens. All returned the exact
visible prefix once, and arithmetic passed. Newly generated Unicode suffixes
were wrong in the Python string and copy cases. The copy assertion stopped
the preflight before the real-cap test. This remains a failed semantic gate;
no output repair, benchmark routing exception, or relaxed grading is added.
Raw: results/strategic-20261112/continuation-preflight.

Miraculix recommends independent Unicode baseline attribution and the real
returned-cap contract test, each predeclared once. Exact-prefix success would
not erase semantic failure. Even if those contracts pass, any later60-task
arm must explicitly be exploratory with this known quality risk. N6 is
currently blocked, not silently admitted because prefix transport worked.

### Continuation attribution and real returned-cap diagnosis

The separate predeclared diagnosis completes with465 actual total tokens.
A real64-token capped alphabet response continues normally, retains its exact
prefix once, and satisfies the public26-letter requirement. Both Unicode
baselines are correct while the prior continuations were wrong. This is a
concrete prefix-conditioning quality risk, not just a failed Unicode baseline.
The original semantic gate remains failed. A later60-task continuation arm
may quantify the tradeoff only as an explicitly exploratory candidate; it
cannot be advertised as a generally safe optimization from this diagnosis.
No Unicode bypass, repair, fixture change, or grader change is introduced.

The diagnostic log writer mistakenly captured stdout alone; Podman sent these
logs to stderr. Original checksum-bound evidence is preserved unchanged. A
separate log supplement binds the original index and captures both streams
from the recorded identity time. The script was corrected after completion
for future runs; this correction is not part of the measured source snapshot.
Raw: results/strategic-20261112/continuation-diagnostic and its-log-supplement.

### N6 prospectively declared exploratory continuation screen

After the separate actual-cap contract passed, freeze bounded-continuation
on all60 development tasks with the original graders. The Unicode semantic
gate remains failed and its concrete regression is a known limitation of
this experiment. N3's first attempt and other checks stay unchanged; only
unambiguous returned-cap baseline replays become one content continuation.
All prefill/generation costs count. No task-ID selection or Unicode exception.
The new controller/helper versions are archived and strictly replayed; retry
idle evidence is required. Controller3, benchmark12, comparer4 and leaderboard2
unit tests pass before the run. Plan: continuation-screen-plan.json.

### N6 completed: exploratory bounded content continuation

All60 tasks have known all-attempt costs:56correct,59 normal,40671 actual
tokens (P12484+C28187),507.682 API/controller seconds. Against the original
baseline this saves27.09% tokens and44.30% sequential warmed request time.
One paired loss (MATH intermediate_algebra/345) and one win (HumanEval/39)
cancel in the aggregate; equal correctness does not imply preserved answers.
Against N3, continuation saves5751tokens but loses the previously solved
MATH345 case, which now exhausts the completion cap. All18 coding cases pass.
The prior independent Unicode semantic gate remains failed. This arm is
exploratory, does not meet the50% target, and is not promoted.
Strict checksum/replay comparison passes on all60 pairs; a separate join
of the independently strict N3 and N6 comparisons preserves the original
baseline-only comparer contract. Original graders/extraction are unchanged.
Index SHA256 `95bc94b66d2a4733e81dbb5a6b2bd468a56f3bdf4309d104e5b6bbdea4949893`.
Raw: results/strategic-20261112/stratified60-bounded-continuation128-8192-dev.

### N7 frozen independent marker preflight

Miraculix supports a single conservative API marker-penalty experiment with
independent literal, code identifier/string and necessary/unnecessary
correction controls. Freeze eight lexical forms, bare/leading-space variants,
exact single-token inclusion only, penalty-0.5, seed4711 and six paired cases
before execution. No benchmark traces/golds select markers. All twelve
synthetic outputs must pass before a60-task arm; no pilot-based retuning.
Actual generation usage is retained, and code runs only in the existing
restricted container. This is a functional gate, not an efficiency claim.
Plan: marker-preflight-plan.json.

### Marker preflight passes; N7 frozen

The six paired synthetic cases all pass, including literal hesitation words,
Python identifier/string preservation and both necessary and unnecessary
correction checks. All12 calls complete normally with1572 actual total tokens,
known usage, unchanged source snapshots and independently confirmed idle.
Outputs use identical token counts within each pair; this pilot therefore
shows the tested functional compatibility, not evidence of token savings.
Fourteen exact single-token variants qualify; excluded multi-token forms
and every token piece are retained. No marker list or penalty is retuned.
Freeze one60-task N7 arm at-0.5, original greedy sampling and8192 cap,
single call with no fallback. Module3, benchmark12, comparer4 and leaderboard2
tests pass. Plan: marker-screen-plan.json.

### N7 startup failure and native control prototype

The first N7 invocation failed at the initial slots query because sandbox
network access was denied. It issued zero generation requests and returned
zero measured rows. Preserve that failed directory unchanged; after confirming
idle independently, restart in a separate `marker-penalty8192-ready-dev`
directory with the required network access. No unknown generation is retried.

The optional native `reasoning-controls` source patch now combines the existing
MTP probability/UTF-8 instrumentation with two default-disabled controls:
phase-only lexical penalties and a raw target-logit end-margin decision at
accepted punctuation/whitespace positions. Min-length and diagnostics count
accepted reasoning-prefix prefill as well as generated reasoning; they are
explicitly not decode-token counts. Margin comparison precedes marker penalty.
No benchmark output or grader chooses a boundary or penalty. The sentence
heuristic can mistake code/abbreviations for prose and requires independent
functional checks before any quality experiment.

A preliminary host C++ test linked against the pinned runtime passes the
legacy budget/UTF-8 tests plus real Qwen-vocabulary phase, margin, decimal,
manual-force priority, clone/copy/checkpoint and rearm cases. The vocabulary
fixture has chat boundary tokens rather than `<think>` tags; abstract unit
boundaries use its real single-token chat tags. Actual Bonsai tags must still
be checked in the server. An initial fixture assertion exposed that difference
and was corrected in the new unit cases, without changing any benchmark.
Syntax checks pass for all modified C++ translation units. This preliminary
link/test does not validate a newly compiled server, GPU behavior or quality.

The combined patch applies cleanly to the exact SHA256-verified pinned archive;
all ten before/after source hashes match. Native build helpers require the
vocabulary test to execute, retain its log and pinned vocabulary hash in the
runtime receipt, and reject missing test evidence. Existing unpatched and MTP
instrumentation modes remain separate immutable build modes. Build/package/
Blackwell fixture tests pass (4/3/6). A pinned compiler build and real API gates
are still pending; no native token-saving claim is made.

### Additional early-stop research and independent review

Review DART (arXiv2606.23181v1), CoDE-Stop (2604.04930v1) and TGAS
(2610.19934v1); primary URLs and applicability limits are retained in
`additional-stopping-sources.json`. Draft agreement needs charged drafts and
an independent equivalence rule. Intermediate-answer confidence needs charged
probes and calibration; probability observation alone supplies neither.
Termination steering on pruned models motivates a hypothesis about compressed
models, not evidence that pruning and ternary quantization have the same failure.
These methods are not silently counted as implemented or measured candidates.

Miraculix's second concrete native review finds no new blocker in the current
patch. Apply the suggested extra binding of the actually executed unit-test
binary to its SHA256 receipt and runtime inventory. Expanded provenance tests
reject missing diagnostics, altered binary/log/vocabulary receipt hashes, and
an altered test binary even after refreshing the outer inventory. Seven
Blackwell tests pass; shared Ada/snapshot/config/evidence/comparison checks also
pass. Real server gates and matched baseline are still pending.

### N7 marker screen completed: reject

All60 measured costs are retained:55 correct,59 normal,18 coding correct,
P6856+C48077=54933 actual tokens and912.114278277033 summed API/controller
seconds. Baseline has56 correct,59 normal,T55781 and911.4641264969832s.
Total saving is1.5202309%; observed time increases0.0713305%. One paired
loss (BBH date169), no paired wins. This conservative lexical bias has no
useful measured efficiency/quality tradeoff on this screen. Do not retune the
word list against the failed question. The returned HE39 length cap remains
a charged failure, not an excluded observation. Strict sixty-pair replay and
checksum audit pass. Index SHA256
`d42210bdfd4ec421949398a394cc488006c0cc924092348d7cc86eaed82c2749`.
Raw: `results/strategic-20261112/stratified60-marker-penalty8192-ready-dev`.

After generation ends, launch the optional pinned native compiler build with
8jobs. No benchmark timings are collected concurrently with compilation.
A new immutable API-policy wrapper defines separate single-call native margin,
phase-marker and combined arms; no request retries, hidden-test access, prompt
rewriting or outer-cap changes. Missing native diagnostics is a failed gate,
not permission to silently use an unsupported backend. Three wrapper tests,
12 harness tests,4 strict-comparer tests and2 leaderboard tests pass.

### Native pinned build completed; real API gates pending

The optional reasoning-controls compiler build completes at09:04:55UTC.
The pinned vocabulary tests pass, including clone/copy/replay, legacy12cases
and UTF-8 handling. Verified runtime identity is
`e4609968407cd6788ec2d0ffbd1054c2f5930bc1978fb93001ca2d837d1fbdba`.
This is build evidence, not an inference or efficiency result. The image build
fails while spooling a layer into RAM-backed /tmp; no benchmark is run and
no inference tokens are consumed. Retry with the supported TMPDIR override
on the spacious project disk. Preserve the failed build log separately.

Freeze native-screen-plan.json before new inference. Strengthen the real API
preflight: exact disabled/no-fire token IDs, first actual end tag bound to
reasoning bytes and accepted punctuation, and a forcing/accept/rollback/replay
sequence confined to the forced request. A generic restore elsewhere does
not prove forced-end replay. Inconclusive evidence prevents promotion.

### Native real API preflight: semantic pass, checkpoint gate inconclusive

Retain25returned calls, all usage known,3251total tokens. All24synthetic
baseline/disabled/no-fire/phase-marker semantic checks pass. Disabled and
no-fire exact token IDs, messages and usage equal the baseline. The forced
margin20/min0 arm emits its first end token at index15, exactly after the
reasoning bytes and an accepted punctuation boundary. Original target logits
favor continuation by16.643872693181038: the end is demonstrably non-greedy.
The normal answer correctly computes99303. This is functional evidence only.

Overall preflight remains FAILED: the deliberately strict real checkpoint
restore/replay gate is inconclusive. No such restore occurs. Its isolated log
instead shows candidate block16, end accept,0/2draft acceptance and subsequent
answer generation. Pinned server source selects checkpoint fallback only for
FULL sequence removal or RS rollback beyond the available recurrent snapshots.
Native partial rollback may make that demanded branch inapplicable here.
Preserve the failed index and investigate a separately bound supplementary
source/runtime audit; do not relabel the original run as passing. Miraculix
is reviewing this distinction. New baseline has not yet started.

The complete offline regression suite passes outside the network sandbox.
The earlier sandbox attempt failed when a fixture could not bind loopback,
before those fixtures were rerun with local socket access.

### Supplementary native partial-rollback audit

Miraculix approves a narrow supplementary interpretation after reviewing the
actual source/control flow. Preserve the original failed preflight unchanged.
A separate checksum-bound audit verifies all prior indexed files, final idle,
the exact first-end raw-margin proof and the immediate isolated log sequence:
margin candidate block16, natural end accept,0/2draft acceptance, then continued
2/2draft acceptance and the correct normal answer. Startup logs actually report
n_rs_seq=2; active MTP draft maximum is2. The context-removal enum was not logged:
partial rollback is a control-flow inference, not a directly measured enum.
Checkpoint restore/replay remains covered only by the pinned sampler unit tests.
No additional inference was needed. This permits exploratory dev comparisons;
it is not a general backend or production acceptance. Raw supplementary index
`results/strategic-20261112/native-partial-rollback-supplement/evidence-index.json`.
Start a clean trace-off container for the fresh matched baseline and separately
measured margin and marker arms. Do not combine them before those results.

### Passive native-margin opportunities and further primary-source review

Checksum-audit the archived4096-cap top20observer cohort and inspect only raw
reasoning tokens, without grader results or task IDs. At the frozen punctuation
plus-whitespace boundary and a conservative64generated-token minimum,320
positions qualify; the end token is absent from top20at287positions (unknown
exact margin). None of the33known margins at pre-end positions is within
0.1,1,3or5. No counterfactual token savings or post-intervention quality is
computed. This predicts sparse opportunities for the conservative native rule
on those archived traces; the prospectively frozen0.1arm remains unchanged.
Actual new8192-cohort behavior may differ. Retain script, report and index in
results/strategic-20261112/native-margin-opportunities.

Review additional primary papers REFRAIN2510.10103v1, Answer Convergence
2506.02536v1 and DEER2504.15895v3; URLs and transfer limits are recorded in
additional-stopping-sources.json. Reflection plus semantic redundancy differs
from banning reflection words. Adaptive end-token boosting differs from our
raw-margin rule. Trial-answer branching must account for every probe and fresh
prefix; self-confidence is not a correctness oracle. These are research leads,
not additional measured Bonsai candidates.

### Complete-code event-exit hypothesis: limited potential; skip standalone60

Develop a syntax-only complete-Python-candidate detector with4synthetic tests.
It never executes generated text or calls syntax a correctness proof. Miraculix
flags helpers, abandoned candidates and later corrections; add the independently
recommended public Python instruction and unique requested-function contract.
Preserve the original weaker diagnostic14/60opportunities separately. The
refined detector finds13/60in both the archived8192baseline and the4096raw-
probability observer cohort. No grader answers or task IDs enter these analyses.

In the latter cohort, raw token bytes identify an optimistic upper bound of
3844remaining reasoning tokens across all triggers, out of49818actual total
tokens(7.7161%). This assumes every such token disappears, ignores control costs
and assumes no answer-length increase; it is not a realized saving. Complete
code could still need checking. Skip a standalone60screen because this signal
alone cannot approach50%. Retain the detector, tests and all diagnostics; do
not silently replace syntax with a semantic checker or change the grader.
The alternative hypothesis is preventing duplicate candidate-code drafting via
a short planning-only instruction, optionally paired with the already-tested
bounded fallback policy; this has not yet been implemented or measured.

### New baseline first attempt: transport timeout, unranked

The native-image baseline returns five measured tasks with known costs, then
HumanEval39 times out at150.10s. Its cost is unknown;54measured tasks remain
unissued. Preserve the incomplete run and lower-bound costs. Final slots were
still busy, so no immediate retry is allowed. Confirm independently idle, then
start a fresh warmed baseline with240s request timeout while preserving the
1200s total invocation deadline. This is transport recovery, not an optimization
or an exclusion of the long task.

### Planning-only code intervention: implemented and reviewed, not measured

Implement algorithm-only and bounded-algorithm wrappers with three synthetic
tests. Miraculix reviews the cost/replay path and recommends preserving plan
revision and small expression checks; adopt that wording before any inference.
Only a public unique-function Python implementation contract activates the
instruction. The bounded arm still applies N3 outside coding, so it is N3 plus
a code instruction, not a code-only policy. Diagnostics distinguish instruction
activation from bounded-policy eligibility. Freeze planning-screen-plan.json;
wait for the running baseline before integrating snapshot dependencies.

Review Mid-Think2601.07036v1 and ThinkLess2505.15684v1. Assistant-prefill cues
need model-template validation. Retrospective full-trace budget curves and
oracle Top-k accuracy cannot stand in for charged online Top-1 savings. Keep
all costs and the original grader; neither paper is implemented or measured here.

### Planning scope upper bound: component only

Audit the complete archived baseline index and inspect requests/actual usage,
without reading grades, IDs or outcomes. The public code contract activates on
17/60requests costing25036of55781total tokens(44.8827%). Even making every
activated call entirely free cannot reach50%overall. This is an optimistic
scope bound, not an achievable saving: prompts and final implementations still
cost tokens. Therefore algorithm-only is explicitly a component experiment;
N3 plus that instruction may act on the remaining tasks. Retain checksum-bound
planning-cost-share-measurement.json and the analysis script locally.

### Bounded-first completion room: diagnostic hypothesis

Audit N3 evidence and inspect all nine known returned first-call caps, without
reading grades or case IDs. Reasoning is276–480characters; visible answers are
666–1325characters and still truncated at512total completion tokens. Thus
short reasoning alone does not reserve enough final-answer room. Their original
replays cost20914actual total tokens. Prospectively test first cap1024with the
same reasoning128and identical original-request fallback rules. This may avoid
replays, but longer capped attempts can also add cost or return wrong answers
that the public checker misses. No counterfactual savings or quality claimed.

Implement bounded-room1024 as a separate wrapper; two synthetic tests confirm
the sole first-request change from N3, immutable original fallback, all-attempt
cost, strict replay and stopping after unknown usage. Miraculix recommends
prioritizing it before a combined prompt change. Freeze completion-room-screen-
plan.json before inference. Integration waits for the baseline to finish.

### Native margin top20 bounds: no archived opportunities through5

Following Miraculix's suggestion, refine the passive observer analysis using
best-minus-top20 as a lower bound when End-Think is absent. All287previously
unknown exact margins have lower bounds greater than5. The33exact observed
margins also exceed5. Thus all320eligible archived positions are excluded for
thresholds through5, without inventing absent logits. This resolves opportunity
absence in that archived cohort only; it is not a result for the new8192run or
post-intervention quality. A further full60arm at5has little prospective value
on this evidence; do not automatically escalate10/15or claim savings. Retain
native-margin-bounds with script/report/index and metadata.

Add a reproducible passive mechanism report in tools/reasoning_mechanisms.py.
Its audited old N3 decomposition reconciles firstP6856+C18652=T25508and
fallbackP1523+C19391=T20914(nine calls, all costs known). Character/code-block
metrics remain labeled as mechanism observations, not token savings or semantic
quality. Derived output stays outside immutable raw evidence.

### Fresh native-image baseline: fully costed, acceptance incomplete

The240s-timeout retry completes all60measured tasks and15excluded warmups
within1098.253s. ActualP6856+C48925=T55781;56/60correct,59/60normal;
measured request time999.506s. Token totals and aggregate quality match the old
image baseline; timing differs and remains cohort-specific. HumanEval39returns
its8192cap and remains a charged failure. The strict acceptance audit rejects
this incomplete normal-completion contract, as designed. The independent
checksum/replay/load_screen review validates full60coverage and all known
costs for descriptive comparison only. Keep the earlier transport-timeout run
unranked. Native MTP checkpoint coverage remains limited by the preserved
preflight failure; no production promotion.

After this run ends, integrate planning/room wrappers and snapshot/replay
dependencies. Frozen grader AST and coding runner hashes are unchanged. The
benchmark12, comparison4, leaderboard2, native3, planning3, room2and
code-detector4synthetic tests pass.

### Further review: compressed sketches, answer equivalence, reusable skills

Review primary Sketch-of-Thought, TrimR and Thinking with Reasoning Skills
sources; retain URLs and transfer limitations in additional-stopping-sources.json.
TrimR replaces full correctness judgments with answer existence/equivalence,
but uses separate7B verifiers and asynchronous high-batch execution. Its runtime
claims do not establish single-request Bonsai token savings. A skill store
must exclude benchmark-derived solutions and charge retrieval/prompt work.
Prior Caveman/draft failures make another terse prompt a hypothesis only.

Miraculix reviews the proposed boundary-budget continuation policy. Finish the
frozen native, room and planning arms first. A later margin20/minimum128/first
cap1024comparison would change both termination position and reasoning length,
so cannot isolate a sentence-boundary effect. Punctuation is not thought
completion; margin20is functionally tested but not quality-calibrated. No
implementation or extra inference for this proposal yet.

### Miraculix review: prioritize evidence over more verifier arms

After reviewing the new sources and previous self-judgment/repair evidence,
Miraculix recommends completing the frozen native, room and planning ablations
then consolidating. A verifier must avoid costly fallback or enable a reliable
earlier answer to save tokens; checking a normal answer otherwise adds work.
Public-code-example repair remains a possible quality intervention, but the
existing synthetic repair study showed substantial overhead. Do not launch
another verifier merely because a new paper exists. Reopen that branch only
for a concrete, generic mechanism revealed by the completed arms.

### Native margin: deadline-limited negative result

The frozen margin 0.1/minimum 64 run reaches its fixed deadline after 58 of 60
measured tasks (1174.465 seconds including 16 excluded warmups). It retains
54 correct and 57 normal answers; actual P6643+C48191=T54834. All 58 paired
reasoning texts, visible answers, finish reasons and token counts match the
fresh baseline. Two tasks were not issued; there are no unknown issued costs.
Measured time is 1058.676 seconds. Keep this partial run unranked: no full-suite
saving or quality claim, and no automatic parameter sweep. Text equality does
not prove zero internal sampler actions; actual intervention count remains
unknown. Preserve native-margin-measurement.json and the checksum-bound
output-equality analysis. The compiled controls may also add overhead; sequential
GPU timing cannot isolate that cause.

### Prospective conditional combination decision

Before seeing room/planning inference outcomes, freeze a possible single
combination in conditional-room-planning-plan.json. It is eligible only if
both bounded-room1024 and bounded-algorithm have full known-cost sixty-task
coverage, sixty normal completions, zero paired baseline losses and fewer
total tokens than the new-image bounded-delimiter reference. No implementation
or inference yet. A combined arm would retain all original guards and fallback
costs; isolated savings cannot be added. Otherwise consolidate rather than
launching a speculative combination. Holdout remains untouched.

Miraculix approves the conditional design and clarifies normal completion as
the sixty selected end responses: a capped first attempt and successful fully
charged fallback remain allowed. Latency is reported, not a newly introduced
selection threshold. Compare all four N3/room/planning/combined cells; do not
assume additive savings or try another combination after failure.

### Completed new-image screen: native-markers

All 60 measured tasks are costed: 55/60 correct, 59/60 normal; 54933 actual prompt+completion tokens and 947.567 measured seconds. Compared with the matched fresh baseline, total-token reduction is 1.5202% and request-time reduction 5.1965%. Paired losses: 1; paired wins: 0. First/fallback costs and retained excluded warmups remain in the raw evidence. Index f5b728d09a3f79fbffd76be9838624f62f8b16083f1fb04078330682efda95f5. See native-markers-measurement.json. These are descriptive development results, not quality acceptance. Native checkpoint coverage remains limited; no production promotion.

Decision: reject native-markers. The phase-only penalty reproduces the same
aggregate score, normal count, token total and paired loss as the earlier
API-wide penalty. This is not a cross-image timing comparison. Its 5.20% time
reduction against its own new baseline is descriptive and does not compensate
for the observed quality loss. Skip native-combined: neither isolated native
arm supplies a convincing component benefit. Start the frozen new-image N3
reference before the independent completion-room ablation.

Miraculix confirms rejection and skipping the native combination. Matching
aggregate metrics between API-wide and phase-only markers do not establish
identical individual responses or mechanisms. No further penalty-strength or
marker-list tuning follows this negative result.

### Marker loss diagnosis: output contract, not different date

Checksum-bound manual inspection of the sole paired loss shows both selected
visible answers naming the same date and option A. Baseline ends in A; native
markers ends in the date. The frozen grader therefore rejects the marker
answer under the requested final-line contract. Keep the failure and score;
this is not semantic regrading or evidence that the arithmetic became wrong.
A shorter reflection trace alone does not establish that a useful correction
was suppressed. Retain native-marker-format-diagnostic.json; no case-specific
router or rescue arm follows this inspection.

### Completed new-image screen: bounded-delimiter

All 60 measured tasks are costed: 57/60 correct, 60/60 normal; 46422 actual prompt+completion tokens and 697.875 measured seconds. Compared with the matched fresh baseline, total-token reduction is 16.7781% and request-time reduction 30.1780%. Paired losses: 0; paired wins: 1. First/fallback costs and retained excluded warmups remain in the raw evidence. Index a5913c5df39490bffece13ea380927ab73d80a8424d2e471a14d0a59207dc3e7. See native-bounded-delimiter-measurement.json. These are descriptive development results, not quality acceptance. Native checkpoint coverage remains limited; no production promotion.

Decision after the matched N3 reference: retain it as the current zero-paired-loss
development candidate. First attempts cost 25508 tokens, with nine fully charged
fallbacks costing another 20914. More first-answer room is a concrete hypothesis
for reducing that overhead; no claim that all fallbacks are avoidable. The fresh
run reproduces the old aggregate quality and token totals; its timing belongs
only to the new runtime cohort.

### Additional literature audit before room results

Reviewed the October 2026 early-stopping audit, ESTAR-LITE and Decide Early.
The audit reinforces charging verifier and final-answer costs, checking reasoning
leakage after forced exits, and avoiding monotonic-correctness assumptions.
ESTAR-LITE offers a separately trained tabular controller, distinct from the
weight-changing FT/RL variants; its reported relative accuracy retention is not
a half-percentage-point guarantee. Decide Early reports a larger quality loss
than allowed here. Retain source URLs and applicability limits in
additional-stopping-sources.json. No extra arm is justified by these results
alone; complete the frozen room and planning experiments first.

Miraculix's feedback on the completed matched N3 reference: the reproducible
16.78% token saving is positive development evidence, not the 50% objective.
The quality result belongs to the entire policy including its costly fallbacks,
not to the shortened first path alone. Room1024 must replace fallbacks with
correct normal first answers to preserve that safety; normal but undetected
errors are a specific risk. Keep the prospective combination criteria and
independent evaluation requirement unchanged.

### Completed new-image screen: bounded-room1024

All 60 measured tasks are costed: 54/60 correct, 60/60 normal; 33708 actual prompt+completion tokens and 486.712 measured seconds. Compared with the matched fresh baseline, total-token reduction is 39.5708% and request-time reduction 51.3047%. Paired losses: 3; paired wins: 1. First/fallback costs and retained excluded warmups remain in the raw evidence. Index 2fed0bd9ee05eb8c8cee1f8eefabd079a27b9cd8b098602852da3011c80d1b70. See native-bounded-room1024-measurement.json. These are descriptive development results, not quality acceptance. Native checkpoint coverage remains limited; no production promotion.

Decision: reject completion-room1024. Its three paired coding losses outweigh
the 39.57% token reduction and 51.30% descriptive latency reduction. The six
selected failures remain under the original grader. Sixty normal completions
are not sufficient evidence of correctness. Because room1024 fails the frozen
zero-paired-loss prerequisite, the conditional room-plus-planning combination
is ineligible regardless of the later planning result; no criterion changes.
Continue the two separately frozen planning ablations.

### Passive room transition diagnosis

The sixty paired first requests differ only in their completion cap. All sixty
first reasoning texts are identical. Eight first answers change from length to
stop, reducing fallback calls from nine to one. First calls increase by 2095
tokens while fallback costs fall by 14809, yielding 12714 fewer total tokens
than N3. Each of the three paired coding losses changes from a capped first
attempt with successful original fallback to a normal incorrect first answer
without fallback. This confirms the narrow mechanism; it does not establish
that normal answers in general are unsafe. Preserve room-transition-measurement.json
and its exact retained source script. No grades or output contracts are changed.

Miraculix confirms rejection and the ineligible combination. A new output-contract
router would now be motivated by the observed loss grouping and needs fresh
validation; calling it generic would not remove development selection bias.
Do not add that arm. Finish the frozen planning ablations, then consolidate.

### Quantization-specific follow-up research

RATIO calibrates model-specific token penalties using a full-precision reference;
it is not a generic fixed list or uniform-marker sweep. Independent Bonsai
calibration and a reference runtime would be required. Do not copy a token list
from a different model or tune it to the observed development losses. The
Quantization Inflates Reasoning study further cautions that prompting and
decoding interventions have inconsistent quality-length effects. Neither study
proves that ternary Bonsai has the same mechanism as INT3/INT4 models. The
official Bonsai known-issues page reconfirms medium and top-level reasoning
budgets; its generous-cap workaround does not alter this fixed experiment.
Sources and applicability limits are retained in additional-stopping-sources.json.

### Additional adaptive-budget brainstorm

Discussed one possible geometric fallback stage with Miraculix: retain the
128/512 first attempt, then a fresh 1024-reasoning-budget/8192-completion attempt
after the unchanged public trigger, finally the original request only if the
same public checks still reject. This would charge all three calls and all
prefills, stop on unknown costs and never route by case identity. Astra advises
against launching it now: normal incorrect intermediate answers would bypass
the original fallback, while rejected intermediates add cost. The existence of
a large fallback block alone does not establish a calibrated stopping or
acceptance signal. Record the idea and limitation rather than calling a fixed
extra budget a safe adaptive search or launching an unprincipled sweep.
Complete the frozen planning tests before consolidation.

The suggested grade-free opportunity calculation uses retained per-attempt
server retokenization estimates. Across the nine original fallbacks, only
7992 estimated reasoning tokens lie beyond token 1024. Removing exactly those
tails for free while holding all answers and other costs unchanged would leave
38430 total tokens, about 31.11% below baseline rather than 50%. This is an
optimistic counterfactual, not achieved saving or an upper bound for policies
that change other behavior. A real intermediate attempt incurs additional
prefill/output cost and may alter correctness. Preserve
fallback-reasoning-bound-measurement.json and its retained exact source script.

### Completed new-image screen: algorithm-only

All 60 measured tasks are costed: 56/60 correct, 59/60 normal; 59647 actual prompt+completion tokens and 1046.971 measured seconds. Compared with the matched fresh baseline, total-token reduction is -6.9307% and request-time reduction -4.7488%. Paired losses: 0; paired wins: 0. First/fallback costs and retained excluded warmups remain in the raw evidence. Index cd5195347334ee0ded3ba55284ee4fc9f7cbf1ee29a9fa12a14d50c24f15f3fc. See native-algorithm-only-measurement.json. These are descriptive development results, not quality acceptance. Native checkpoint coverage remains limited; no production promotion.

### Planning-only mechanism and Astra review

Read-only diagnostics on checksum-audited existing responses find 20 to 9 complete code blocks in first reasoning, but reasoning length rises from 85930 to 113715 characters; visible answers decline from 25528 to 23516 characters. Actual prompt usage rises by 748 and completion usage by 3118, totaling 3866 additional tokens. Character counts are not token counts. The instruction changes observed output form without an efficiency gain; fewer code blocks alone is not success. See planning-mechanism-diagnostic.json. Miraculix (Astra medium) reviewed this completed experiment: reject the efficiency claim, finish the independently frozen bounded-algorithm arm, then consolidate; room remains ineligible for combination. No new routing or threshold is derived from grades.

### Independent draft audit by Miraculix

Astra reviewed the results report without new inference. Corrected the description to unchanged pinned task-specific adapters (including the integer-answer MATH500 subset), defined the measured policy-invocation intervals, exposed primary partial-run failures alongside audit exclusions, clarified that reasoning retokenization estimates are not added to actual usage, and distinguished the margin arm's twenty-minute guard from the reporting cutoff. No cohort mixing was found. No measured values, graders or ranking rule changed.

### Completed new-image screen: bounded-algorithm

All 60 measured tasks are costed: 54/60 correct, 60/60 normal; 40249 actual prompt+completion tokens and 592.411 measured seconds. Compared with the matched fresh baseline, total-token reduction is 27.8446% and request-time reduction 40.7296%. Paired losses: 3; paired wins: 1. First/fallback costs and retained excluded warmups remain in the raw evidence. Index 7c16f8287594f270c3fee615b72b575270a6e19e4fadb311695e9945c760a257. See native-bounded-algorithm-measurement.json. These are descriptive development results, not quality acceptance. Native checkpoint coverage remains limited; no production promotion.

### Bounded planning decision and final development consolidation

Reject bounded-algorithm: three paired coding losses and one gain, despite 27.84% token and 40.73% descriptive time reduction. All 60 selected answers finish normally, but normal completion is not correctness. Compared with matched N3 it uses 6173 fewer total tokens and has three fewer correct answers. First calls cost 25664 tokens and five original fallbacks cost 14585; zero complete reasoning code blocks alone is not success. Astra reviewed this final experiment and agrees: algorithm-only, N3 and bounded-algorithm are separate comparisons; the interaction is not causally isolated by aggregates. No new error-derived arm or room/planning combination follows.

Correction to a live progress update: the statement that the first eight bounded-algorithm tasks were all correct overlooked the already recorded HumanEval/130 failure. A later coding update also undercounted the losses. Both user-facing errors were corrected with the audited final three-loss result; saved grades and all costs were never changed.

Rebuilt both strict cohort leaderboards. The earlier cohort has eleven fully costed distinct configurations (Top10 displayed) and three unranked partial failures. The new cohort has five fully costed configurations and one partial margin run. Repeated N3 results are not independent configurations or statistical quality proof. Retain leaderboard-final-measurement.json and leaderboard-native-final-measurement.json. The report docs/research/reasoning-results-20261112.md includes both matched baselines and tables. The best reproduced zero-paired-loss candidate saves 16.78% total tokens; the joint 50%/0.5-point objective remains unmet. The frozen development series ends here, as the remaining reviewed ideas lack an independently calibrated acceptance signal. Original full benchmark evaluation and untouched independent validation remain future work, not claimed results.

### Final validation

The complete offline regression runner passed (exit0) outside the restricted sandbox after all timed model runs finished, including socket and benchmark-evidence fixtures. Its retained log is /tmp/bonsai27/reasoning-final-regressions.log, SHA256 6ba264281c5fb868a8c983230db47e2e452e02707fe2bf5a0675da90f746d7f5. The log includes expected negative-case diagnostics; these are not failing suite results. Parsed 80 changed/new Python and JSON files without bytecode, verified the pinned native patch checksum, and rebuilt the 40-document documentation artifact. Both strict cohort leaderboards were regenerated from immutable raw evidence. These checks validate implementation/evidence contracts, not the unestablished population quality target. See final-validation-measurement.json.

## Resumed research series — 2026-11-12, deadline 19:00 Europe/Berlin

The user explicitly resumed work until the joint objective is achieved or 18:00 UTC today. The first series and its decisions remain historical evidence. No candidate has achieved the joint target. Astra reviewed new directions: executable calculation and a separately trained relative-budget router. Both require independent feasibility and cost gates; extra judges alone cannot fit the target budget.

### Prospective independent end-bias calibration

Before any new benchmark inference, freeze `tools/reasoning_bias_pilot.py`: eight newly authored arithmetic, combinatorial, logic, scheduling and coding problems, unrelated to benchmark task selection. Compare constant additive end-token biases 0, 2, 5 and 8, greedy medium reasoning, outer cap 8192, two excluded warmups per arm, alternating arm order per case and a 1180-second ceiling. Selection requires normal answers throughout, no loss on baseline-correct synthetic cases and at least 20% actual prompt+completion savings; select the cheapest eligible arm, then require a further independent gate before any 60-task run. These eight cases cannot establish noninferiority or represent the benchmark distribution.

Motivation: [Answer Convergence as a Signal for Early Stopping](https://arxiv.org/html/2506.02536v1) boosts the end-of-thinking logit with a model-dependent scale and disables the processor after transition. Our inexpensive API pilot uses a constant global bias, a deliberately different approximation whose final-answer corruption must be checked. It is not a reproduction of that paper. Existing native boundary margin 0.1 was ineffective; no benchmark-derived threshold sweep is authorized by this protocol. Record every warmup and measured call, known failures and any unknown usage separately.

[Conformal Thinking](https://machinelearning.apple.com/research/conformal-thinking-risk-control) calibrates risk thresholds on separate validation data. Its exchangeability and sample requirements cannot be replaced by tuning these 60 development tasks. The authors' current repository README describes preliminary code and pending full assets. No conformal quality guarantee is claimed here.

### Prospective independent language and phase-aware stopping pilots

Freeze `tools/reasoning_synthetic.py` before inference. Twelve newly authored tasks cover arithmetic, subsets, modular arithmetic, scheduling, boolean and ordering logic, general knowledge, exact Unicode/quoted literals and Python code. Reference values were checked with direct integer arithmetic/enumeration before any model calls. Two excluded warmups per arm and response family precede measurements. Preserve medium effort and 8192 completion cap, greedy decoding, uncached prompts, alternate arm order by case, retain source snapshots and known/unknown issued costs, reject empty or invalid slot states. Timing is a diagnostic pilot measurement.

First test only a fixed Chinese-internal-reasoning instruction against baseline; final language, literals and format remain requested by the user. No budget or bias combination. [EfficientXLang](https://arxiv.org/html/2507.00246v1) provides the mechanism, but its pass@4 and multilingual-model evidence does not establish Bonsai greedy/pass@1 quality. Count all noncompliant-language cases; do not select only successful translations. The selection gate is all normal answers, no loss on baseline-correct synthetic cases, no visible internal tags and at least 20% P+C savings. Passing permits a frozen development screen, not statistical acceptance.

Separately, use these independent calibration tasks to compare the already implemented phase-aware native boundary margins 8, 12 and 16, minimum 64 accepted reasoning tokens, with baseline. Values are specified here before that pilot, not selected from benchmark answer errors. Unlike the constant global end bias, this control applies only within reasoning at an accepted sentence boundary and leaves final-answer logits alone. It is still a heuristic and can suppress later self-correction. The same eligibility gate applies, and an additional fresh literal/code gate is required for a selected margin before a 60-task screen. No threshold is to be tuned against development benchmark grades.

### Completed independent constant-end-bias pilot

{"0": {"n": 8, "correct": 6, "normal": 8, "total_tokens": 5883, "seconds": 94.74056954306434}, "2": {"n": 8, "correct": 6, "normal": 8, "total_tokens": 5883, "seconds": 94.0279308220197}, "5": {"n": 8, "correct": 6, "normal": 8, "total_tokens": 5883, "seconds": 94.67057697396376}, "8": {"n": 8, "correct": 7, "normal": 8, "total_tokens": 5654, "seconds": 90.03970798800583}}

All40issued calls returned reconciled usage; the report records idle=True, but the original runner did not retain or enforce a nonempty final slot list. Treat that check as a documented limitation; subsequent runs enforce and retain it. No arm achieves20% total-token saving, so none advances to the60-task suite. Eight synthetic cases are calibration only. The global bias changes the final coding example at8, demonstrating that the API intervention can affect output, but most traces remain identical. Baseline strict code-block failures are retained. See independent-end-bias-measurement.json.

### Completed independent language pilot

{"baseline": {"n": 12, "correct": 11, "normal": 12, "visible_internal_tags": 0, "total_tokens": 6308, "seconds": 99.68771717094933}, "chinese": {"n": 12, "correct": 12, "normal": 12, "visible_internal_tags": 0, "total_tokens": 4606, "seconds": 75.73407831709483}}

Actual P+C reduction: 26.9816%. All36 issued calls are costed (12028 tokens including excluded warmups); final nonempty idle slots and unchanged source snapshots are retained. The fixed language instruction passes the predeclared gate and advances to one frozen 60-task development screen. It corrects the baseline code-window formatting failure but increases cost on some exact-literal and language tasks. No quality guarantee or general language advantage is inferred. See independent-language-measurement.json.

### Prospective bounded activation-steering feasibility

Astra reviewed ASC (https://arxiv.org/html/2507.04742v1), Efficiency Steering (https://arxiv.org/html/2506.15647v1) and Thinking Speed (https://arxiv.org/html/2507.03704v1). Existing upstream extraction averages padded positions; implement a small independent last-real-position extractor against the pinned libraries instead. Thirty-two independently authored paired unfinished prefixes cover arithmetic, equalities, sequences and code planning, with identical questions and semantics. No benchmark examples, grades or solutions are inputs. Fixed zero-based block24 (25th block), compact-minus-verbose mean direction; no end markers and no padding. This is an ASC-inspired variant, not paper reproduction or a KL guarantee.

Budget at most one hour of feasibility work after the language screen. Require actual CUDA0-only model/KV/recurrent placement, FA/q8/32000, finite nonzero direction, exactly one full-microbatch endpoint per text, retained token counts, and repeated endpoint relative error <=1e-4 after memory resets. Native control vectors affect prefill and visible output as well as reasoning; keep them fixed throughout a request. Before any 60-task screen require disabled/null equivalence, independent complete-answer/code/literal gates and MTP on/off checks with target verification/rollback evidence. Stop rather than patch speculative graphs merely to obtain a result. No second GPU model owner during ongoing benchmark inference.

### Prospective independent first-language/bounded combination gate

Freeze sixteen additional authored cases (eight arithmetic/logic/calendar, four exact-language/literal, four coding) before inference. Compare baseline, existing bounded128/512, fixed Chinese and Chinese only in the eligible bounded first attempt. Keep the original request for all fallback calls; classify and check the original task before adding a language instruction, preserving the narrow boolean witness contract. This compound policy is not an isolated 2x2 causal estimate because fallback language is deliberately original. No routing by task identity, benchmark grade or hidden tests. Existing public date bypass, budget128, first completion512, outer8192 and fallback triggers stay fixed.

All four arms receive retained excluded number/literal/code warmups and alternating measurement order, all actual attempt usage, idle checks and a1180-second ceiling. Advancement of the combination requires all selected answers normal, no visible internal tags, no loss on baseline-correct independent cases, and >=20% P+C saving versus independent baseline. If it fails, do not tune this gate against its errors. A passed gate only permits a descriptive60-task screen. Astra notes that a token budget represents a different amount of work across languages; savings are not additive.

### Prospective fixed reasoning-prefix gate

The Thinking Speed paper (https://arxiv.org/html/2507.03704v1, section2) also reports a simpler intervention: prefill the first reasoning word `To`. Its experiments use distilled DeepSeek models and stochastic sampling; this is no evidence for Bonsai greedy decoding. Freeze one literal prefix `To`, no bias, budget, added examples or changed effort. The pinned parser explicitly supports `continue_final_message="reasoning_content"` with `add_generation_prompt=false`. Before inference, require rendered-template/tokenizer evidence that the unfinished assistant reasoning contains exactly the chosen prefix, one active reasoning phase, and no visible answer prefix; retain Unicode and quoted-literal rendering checks. Compare against baseline on the twelve independent synthetic cases with unchanged normal/code/literal graders and full actual prompt/output costs. Same20%/no-paired-loss/all-normal/no-visible-tags gate, followed by the fresh independent sixteen-case fixture if eligible. Do not choose replacement opening words from benchmark failures. Any changed template semantics or lost prefix stops the arm.

Further primary-source review: REFRAIN (https://arxiv.org/html/2510.10103v1) combines provisional-answer cues, reflection terms and sentence-embedding similarity, with a likelihood/length bandit reward; lexical markers alone are not equivalent. CoDE-Stop (https://arxiv.org/html/2604.04930v1) generates intermediate answers to measure confidence dynamics; all probe costs and safe state restoration would be required locally. LYNX (https://arxiv.org/html/2512.05325v1) trains a hidden-state exit probe and calibrates it on separate data. Independent synthetic probe training is permitted here, but its data and calibration requirements do not vanish, and none of these papers establishes a0.5-point guarantee for this model/host.

Astra's source audit adds a critical caveat to the opening-word proposal: Thinking Speed section2 reports only60%/68% of original accuracy under its strong initial-word compression. The4.4x figure is therefore not quality-preserving evidence. Use it solely to motivate an inexpensive falsification pilot; abandon on paired quality loss, without trying benchmark-selected word variants. Retain actual rendered-template/tokenizer proof and a separate parser test; do not infer or fabricate omitted prefills from a startswith heuristic.

### Prefix functional gate and additional literature (2026-11-12 12:05 UTC)

The actual running Bonsai `/apply-template` endpoint renders one assistant turn, `<think>\nTo`, with no premature reasoning end or final content. A CPU-only helper linked against the pinned runtime applies the retained model template and parses artificial completion text. It recovers reasoning `To solve carefully.` and exact Unicode final content `Zürich 𠮷`; the initial parsed reasoning is `To`. These are functional checks, not model-quality measurements. Raw requests/tokenization, helper source and actual parser output are in `/tmp/bonsai27/prefix-template-gate/`; retain them with the independent pilot before inference. The prefilled prefix belongs to actual prompt usage and must not be added to completion usage. No text reconstruction heuristic is introduced.

[Self-Doubt](https://arxiv.org/html/2505.23480v1) motivates an independent `premises` arm: establish sufficient consistent premises, derive once, preserve requested output constraints. This is a paraphrased system instruction, not a reproduction of the paper's appended user prompt. Predeclared gate: the same 12 independently authored cases, excluded shape warmups, at least 20% actual prompt+completion savings, all normal, no baseline-correct losses and no visible delimiter leakage. No opening/prompt sweep follows a failed gate.

[EDRM v3](https://arxiv.org/html/2605.22873v3) separates deployable routing from oracle answer selection; its Full gains must not be treated as deployable accuracy. Its examined selectors recover only part of the oracle gap and some learned fits enter full-set results. We do not use benchmark-label selection or calibration. [Conditional Entropy Shaping](https://arxiv.org/html/2605.19358v1) is RL training, so it does not meet the no-base-weight-training constraint. These findings strengthen the need to test confidence selectors independently rather than assuming agreement or low entropy establishes correctness.

### Chinese 60-task screen: rejected partial (2026-11-12 12:06 UTC)

{"run": "results/strategic-20261112/native-stratified60-chinese8192-dev", "status": "incomplete", "error": "TimeoutError: timed out", "measured_rows": 24, "known_rows": 23, "correct_known": 19, "normal_known": 19, "known_measured_token_lower_bound": 50360, "total_tokens": null, "unknown_usage_cases": ["math500/test/intermediate_algebra/345.json"], "elapsed_seconds": 1155.2685725380143, "quality_acceptance": false, "ranked": false, "index_sha256": "56ebb474fa8b3e04e9ea8cf03124766f1d9fc6796a6f44bb7d5587060d6a5c74"}

The independent 12-case language success did not transfer to this development screen. Multiple 8192-token caps and additional coding failures precede the 20-minute deadline. Only 23 returned measured responses have known usage; the next timed-out request has unknown cost. No full-suite saving or accuracy is claimed, no ranking, and no task-specific language routing is introduced. Server slots were confirmed idle before the next experiment.

### Calculator feasibility design (2026-11-12 12:09 UTC)

`tools/calculator_assist.py` offers one exact arithmetic tree tool, using a 2048-token first completion allowance. A normal answer returns directly; a single tool call receives the bounded interpreter result and a final model call without tools. A fully returned cap/empty answer replays the original request with only the remaining generated-token allowance. Total generated allowance is at most 8192, medium thinking throughout, every prompt/call charged. Unknown usage or transport errors abort; no third call or hidden-test feedback. Public tool arguments/results remain in raw artifacts. Four mock control tests pass; this is not yet a model measurement.

The new 16 independently authored cases in `independent-calculator-cases.json` cover arithmetic, fractions, discount/tax, weighted units, combinations, probability, modular arithmetic, gcd, a sum, recurrence, logic, rate conversion, exact Unicode/English and two code contracts. Gold arithmetic was verified locally before inference. The arm must show at least 20% total prompt+completion savings, all normal, no baseline-correct losses and no delimiter leakage before any 60-task screen. A schema overhead failure is retained, not repaired by arithmetic-only benchmark routing.

### Independent prefix screen: completed

- baseline: 11/12 correct, 12 normal; 6308 measured prompt+completion tokens, 95.967 seconds; reduction 0.0000%; baseline-correct losses []; wins [].
- prefix-To: 11/12 correct, 12 normal; 6828 measured prompt+completion tokens, 103.082 seconds; reduction -8.2435%; baseline-correct losses []; wins [].

All issued calls including excluded warmups: 14104 tokens; unknown artifacts []. Selected for the next independent/development gate: None. See `independent-prefix-measurement.json`. Independent synthetic feasibility only. This cannot establish 0.5 percentage-point noninferiority or full-benchmark performance.

### Astra feedback and extraction safeguards (2026-11-12 12:14 UTC)

Astra recommends completing calculator delegation, bounded activation steering feasibility and the fresh Chinese/bounded interaction gate before expanding prompt searches. Record calculator tokens before delegation and repeated prompts separately; do not retune its limit after outcomes. The Chinese success failed to transfer, so no quality assumption survives into the compound gate. A selected native threshold remains calibration, requiring a fresh confirmation.

The extractor now explicitly places every model tensor, including embeddings, on CUDA0 with the runtime's tensor-buffer override. Its common argument parser pads unused override entries with null sentinels; those are accepted, while actual caller mutations remain rejected. A runtime loader round-trip checks exact vector dimensions, zero other layers and exact block-24 values. The auxiliary WSL2 launcher refuses a changed image or active server, stops only the owned model container, checks actual CUDA access, runs one capture owner, retains logs/hashes, and restores the original server. These safeguards are prepared, not yet runtime-validated. No second model owner or base-weight update is introduced.

### Independent native-end screen: completed

- baseline: 11/12 correct, 12 normal; 6308 measured prompt+completion tokens, 102.464 seconds; reduction 0.0000%; baseline-correct losses []; wins [].
- margin-8: 11/12 correct, 12 normal; 6308 measured prompt+completion tokens, 102.121 seconds; reduction 0.0000%; baseline-correct losses []; wins [].
- margin-12: 11/12 correct, 12 normal; 5440 measured prompt+completion tokens, 87.640 seconds; reduction 13.7603%; baseline-correct losses []; wins [].
- margin-16: 10/12 correct, 12 normal; 3913 measured prompt+completion tokens, 62.947 seconds; reduction 37.9677%; baseline-correct losses ['subsets']; wins [].

All issued calls including excluded warmups: 23857 tokens; unknown artifacts []. Selected for the next independent/development gate: None. See `independent-native-end-measurement.json`. Independent synthetic feasibility only. This cannot establish 0.5 percentage-point noninferiority or full-benchmark performance.

### Calculator preregistration review, before first inference (2026-11-12)

Astra reviewed the independent calculator protocol. Fractional outputs now explicitly require reduced p/q (rather than allowing decimal spellings rejected by the frozen synthetic text grader). This change precedes all calculator inference; benchmark grading is unchanged. Tool descriptions now state integer/modulus/exponent constraints, and malformed deeply nested JSON is handled as a bounded tool error. Calculator normality requires a normally completed nonempty final answer and nonempty reasoning in at least one actual attempt; immediate answers after a tool result are valid. Original-message replay has only the remaining 8192-token generated budget, not an unrestricted baseline fallback. All actual prefills and completions remain charged. No routing uses fixture IDs or answers.

### Plan-style activation steering preregistration (before capture, 2026-11-12)

Astra reviewed the fixed-layer capture and loader. The independently authored compact/verbose pairs differ in plan style and sometimes algorithmic decomposition; this direction is not an isolated brevity axis or a reproduction of upstream ASC. Both plain-text input files contain one escaped newline per pair (32 single escapes, zero double escapes), matching the pinned single-pass escape processor. Capture uses only the final real token, clears hybrid recurrent/KV memory between inputs and checks repeated-prompt reproducibility. Every model tensor including embeddings remains on CUDA0; no base weights are trained.

Fix one direction at zero-based graph block 24. Before observing capture or generated outcomes, fix raw mean-difference scales 0, 0.25 and 0.5, plus disabled baseline. Abort if the largest scale exceeds 0.10 of mean positive endpoint norm. Require exact zero-vector/disabled text, reasoning, finish and usage equivalence on the twelve independent cases. Require MTP disabled/enabled equivalence for three family probes at scale 0.5. Every configuration has two excluded warmups per family; startup timing remains separate. Only a completed, known-cost positive scale saving at least 20% P+C with no additional paired losses, all normal and no internal tags can advance to fresh confirmation. No strength/layer sweep after failure; feasibility budget is one hour. All attempts and startup identities are retained. The capture launcher now preserves timeout diagnostics and verifies auxiliary removal before restoring the original GPU owner.

### Independent calculator screen: completed

- baseline: 16/16 correct, 16 normal; 6360 measured prompt+completion tokens, 99.816 seconds; reduction 0.0000%; baseline-correct losses []; wins [].
- calculator-once: 16/16 correct, 16 normal; 13849 measured prompt+completion tokens, 124.427 seconds; reduction -117.7516%; baseline-correct losses []; wins [].

All issued calls including excluded warmups: 23601 tokens; unknown artifacts []. Selected for the next independent/development gate: None. See `independent-calculator-measurement.json`. Independent synthetic feasibility only. This cannot establish 0.5 percentage-point noninferiority or full-benchmark performance.

### Activation capture succeeded; prospective safety-only protocol revision

Capture completed in 23.58 seconds on 32 independently authored pairs, all 62–85 tokens, with identical endpoint token IDs. Direction norm is 12.2675493 versus mean positive norm 53.5739848; repeated-prompt relative error is zero and the loader round-trip passed. The original idle server was restored after confirmed auxiliary removal. Raw scale 0.5 would perturb by 0.1145, exceeding the preregistered 0.10 technical bound; it is blocked before any steered generation. Rather than silently rescale or increase the limit, remove that arm and retain only the already preregistered 0.25 arm (relative norm 0.05725), disabled baseline and zero-vector checks. The MTP functional comparison uses the remaining 0.25 arm. This is an explicit safety-only amendment after activation norms but before any output/quality/timing observation. No new strength is introduced and the discarded arm is not tested. Capture is not evidence of token savings or quality.

### Independent activation screen: completed

- baseline: 11/12 correct, 12 normal; 6308 measured prompt+completion tokens, 99.520 seconds; reduction 0.0000%; baseline-correct losses []; wins [].
- zero: 11/12 correct, 12 normal; 6308 measured prompt+completion tokens, 101.256 seconds; reduction 0.0000%; baseline-correct losses []; wins [].
- scale-0.25: 11/12 correct, 12 normal; 5981 measured prompt+completion tokens, 95.056 seconds; reduction 5.1839%; baseline-correct losses []; wins [].

All issued calls including excluded warmups: 20485 tokens; unknown artifacts []. Selected for the next independent/development gate: None. See `independent-activation-measurement.json`. Independent synthetic feasibility only. This cannot establish 0.5 percentage-point noninferiority or full-benchmark performance.

### Research follow-up and exact-token continuation review (2026-11-12 12:38 UTC)

[EntroCut](https://arxiv.org/html/2601.22617v1) probes answer-prefix entropy after inserting a terminator at reflection points. Its signal differs from confidence in ordinary reasoning tokens. Its thresholds were model/dataset specific, and several reported accuracy losses exceed our 0.5-point target. A local reproduction would need independently calibrated thresholds, all probe/prefill costs and reliable branch restoration. [Think Just Enough](https://arxiv.org/html/2510.08146v1) uses calibrated entropy to stop repeated extended reasoning rounds; its multi-round comparison does not directly establish safe truncation of a single response. [ASAG](https://proceedings.mlr.press/v306/li26ev.html) motivates attention-state stopping, but attention extraction through this hybrid Flash Attention backend is a separate integration requirement. These are external claims, not measurements on Bonsai.

Astra reviewed exact-token continuation as a distinct transport experiment. The pinned server retains accepted token IDs before UTF-8 buffering and exposes them through verbose chat responses. Any feasibility implementation must verify prompt IDs and counted generation IDs, preserve sampler settings, continue only known capped responses with closed reasoning and visible content, join token IDs before detokenization, and use the unchanged pinned parser. No text repair, hidden-test feedback or assertion of KV-state preservation. First gate: independent integer, prose, Python identifier, Unicode string, non-BMP literal and stop/EOS controls, with cache disabled and enabled. A successful transport gate alone does not establish quality or savings.

The cost ceiling is explicit: N3 first attempts already cost 25,508 tokens. Against 55,781 baseline tokens, the 50% goal leaves only about 2,382 tokens for all nine continuations including actual prefills. Exact-token continuation alone therefore has limited potential to meet the joint goal. The previous text-prefix continuation failure remains unchanged.

### Router feasibility priority after Astra review

Astra recommends a single independent routing-feasibility experiment ahead of more style prompts, answer probes or exact-token continuation. Freeze the already tested cheap endpoint (`routed-short`, budget 32), compare it with the original medium/8192 endpoint, and charge all real evaluation calls. Compute an explicitly hindsight oracle: per task, choose the cheapest observed endpoint that does not lose a baseline-correct result. This oracle is an optimistic endpoint-selection bound, not a deployable policy or a measured production saving. If its savings are below 50%, stop this router attempt rather than train an incapable selector. If feasible, a small regularized logistic router may use only fixed public prompt features; task-template families must remain disjoint across training, calibration and test. Neither the frozen development benchmark nor the untouched holdout may supply training labels.

Exact-token continuation remains lower priority: its previously recorded cost bound cannot support the 50% goal by itself. A generic CPU parser helper was started during source exploration but failed to link against the initial host library path; the unneeded prototype was removed. No model continuation measurement or transport success is claimed.

### Independent routing feasibility protocol, frozen before inference

`tools/make_router_fixtures.py` creates 48 new cases from twelve deterministic authored families: 24 training cases in modular arithmetic, subsets, coin counts, fractions, run compression and rotation; twelve calibration cases in lattice paths, Boolean logic and chunks; twelve test cases in recurrence, digit arrangements and interval merging. Each family belongs to exactly one partition. The generator uses no benchmark inputs or answers. Arithmetic references use independent checks where practical, and all sixteen code references must pass the existing restricted execution harness before inference. These synthetic tasks are not asserted representative of the full benchmarks.

Compare the original greedy medium/8192 endpoint with the already fixed `routed-short` controller at reasoning budget32 (8192 completion cap, existing observable-risk replay included). No new budgets, style prompts or task-family routing. Keep two excluded warmups per API shape (number, literal and code), as in the feasibility harness. Every invocation remains below twenty minutes and retains source hashes, raw calls and unknown costs. Run training first. Its hindsight oracle chooses the cheaper normally completed endpoint without losing baseline-correct tasks. If even this optimistic training endpoint bound saves less than 50%, stop this router attempt before fitting or issuing calibration/test model calls. No inference decisions may inspect partition, family, case ID, reference code or answers.

If feasible, fit a fixed regularized logistic regression using only public prompt features: log character/word/digit counts, arithmetic and bracket counts, code/literal contract flags, and simple operator/keyword presence. Predict baseline-correct/cheap-wrong risk; use only calibration labels to choose a threshold with zero paired losses and lowest total selected cost. Freeze it before test evaluation. The test must show at least 50% actual selected-endpoint savings, normal selected responses and no paired losses before any development benchmark. Evaluation generation of both endpoints is separately fully charged; the oracle and offline selected endpoint totals are counterfactual estimates, never presented as actual deployed savings. A passing synthetic screen still cannot establish 0.5-point population noninferiority.

### Independent language-bounded screen: completed

- baseline: 15/16 correct, 16 normal; 8218 measured prompt+completion tokens, 134.186 seconds; reduction 0.0000%; baseline-correct losses []; wins [].
- bounded: 16/16 correct, 16 normal; 8257 measured prompt+completion tokens, 132.950 seconds; reduction -0.4746%; baseline-correct losses []; wins ['fresh-code-rotate'].
- chinese: 16/16 correct, 16 normal; 9645 measured prompt+completion tokens, 182.310 seconds; reduction -17.3643%; baseline-correct losses []; wins ['fresh-code-rotate'].
- chinese-bounded: 13/16 correct, 16 normal; 3511 measured prompt+completion tokens, 50.083 seconds; reduction 57.2767%; baseline-correct losses ['fresh-alternating', 'fresh-subsets', 'fresh-modular']; wins ['fresh-code-rotate'].

All issued calls including excluded warmups: 31859 tokens; unknown artifacts []. Selected for the next independent/development gate: None. See `independent-combination-measurement.json`. Independent synthetic feasibility only. This cannot establish 0.5 percentage-point noninferiority or full-benchmark performance.

### Compound-screen error diagnostics

A separate read-only `independent-combination-diagnostics.json` was written outside the frozen evidence directory. All three Chinese/bounded paired losses have one normally returned attempt, not transport errors or caps. The alternating-square result is numerically wrong (511 instead of 496), the subset count is 1 instead of 9, and the modular residue is 23 instead of 45. The first also violates the requested bare last-line format, but fixing formatting would not correct its value. Existing observable-risk checks did not request fallback. This is evidence against treating normal completion or terse confidence as sufficient correctness evidence; graders and routing remain unchanged.

### Router training screen: pre-measurement harness failure

The first invocation stopped after six excluded baseline warmups, before any measured task or cheap-endpoint call. The new controller-only `budget` option was incorrectly forwarded into the public API request object, and the controller correctly rejected the unsupported contract. All 472 issued tokens have known usage; idle/source checks passed. This is a harness failure, not a model result. Preserve its evidence and restart from fresh warmups in a new directory after excluding controller metadata from API requests. A regression test now verifies the exact cheap32 request contract. No endpoint, fixture, budget or grading change.

### Resumed-series offline regression validation

The complete `tests/run-regressions.sh` passed outside the restricted sandbox (exit 0); retained log: `/tmp/bonsai27/followup-regressions-unrestricted.log`. The initial sandbox invocation stopped on localhost socket permission restrictions in image-client fixtures, not a code failure. These offline checks do not establish model quality or runtime savings. Later additions require their own checks and another final regression run.

### Python compute delegation: prospective mechanism and fixed protocol

After the arithmetic-tree tool failed on overhead and infrequent delegation, Astra reviewed a distinct representation: Python can directly express enumeration, recurrence, simulation and modular arithmetic. This does not merely shorten the calculator schema. It changes the first path to a program-producing computation request; correct execution still cannot establish correct modeling.

Fix one `python(code: str)` tool and one short delegation instruction. First API call: medium, reasoning budget 128, completion cap 512. A single tool result permits one final API call with the original 8192 allowance minus actual first-call completion usage. A known returned cap/empty answer instead replays original messages with that same remaining allowance. No tool repair, third model call or hidden-test feedback. Other tasks, including code requests, may return directly. Unknown API cost/transport state aborts. Every actual prompt and completion, interpreter/container startup and cleanup interval is charged. CPU-only execution uses the existing Python container image, no network, read-only root/source, unprivileged user, 128 MiB memory, one CPU, 32 processes and no capabilities; combined output is bounded at 4096 bytes and host wall time at two seconds including startup. Standard-library access is not itself the security boundary. Runtime telemetry remains in raw artifacts, outside model context.

Before model comparison, require real integer, fraction, loop, modular, Unicode, syntax-error, timeout, output-overflow, network-denial and read-only-root gates. Also require real model tool-call/result/final-answer interoperability. `independent-python-cases.json` freezes sixteen new independent tasks: two each of enumeration, modular arithmetic, recurrence/simulation, fractions and optimization; two ordinary arithmetic tasks; two code and two literal controls. References are computed and cross-checked before inference. All belong to this feasibility set, not the development benchmark or holdout. Compare every case to a fresh warmed medium/8192 baseline, all costs known, all selected responses normal/tag-free, zero baseline-correct losses and at least 20% P+C savings before proceeding to fresh confirmation. Log delegation rate, tokens before delegation, execution failures and repeated-prefill cost. A success would measure Python plus the bounded first path; isolate the tool contribution on separate fresh tasks before a 60-case screen. Failure ends this fixed arm rather than initiating a schema/prompt search.

The real isolated execution gate passed all ten functional cases, including Unicode, denied network/root writes and bounded output. It exposed a performance issue in cleanup: Podman defaults to a ten-second stop grace after a killed client. Before model inference, change only owned-container cleanup to `podman rm --force --time 0` and repeat the full functional gate in a fresh directory. The original gate and its 12.3-second timeout/cleanup observation remain retained; no model comparison has used either implementation yet.

The representation is motivated by [PAL](https://arxiv.org/abs/2211.10435) and [Program of Thoughts](https://arxiv.org/abs/2211.12588), which delegate execution of model-generated programs to an interpreter. These older studies do not measure Bonsai or guarantee token reduction. [Reasoning, Code, or Both?](https://arxiv.org/abs/2605.26414) also cautions that executable code does not automatically improve robustness to problem variations. The present pilot must establish its own all-cost, paired-quality evidence.

Astra's alternative executable-counterexample proposal would restrict a critic to generating inputs, with trusted checks for explicit public properties; generated assertions or invented expected outputs would not certify errors. This could expose semantic errors missed by formatting checks, but covers only narrow contracts and adds calls. Keep it as a possible component, not an assumed general 50% solution. No benchmark outputs or private tests enter inference.

### Additional primary-source triage: search width and temporal stopping

[Uncertainty-Aware Allocation](https://arxiv.org/html/2610.22858v1) separates path value from sibling dispersion and reduces expansions in beam/MCTS searches. Its largest savings compare against already expensive search (for example 100 MCTS iterations), not our one-response baseline. Several reported comparisons also lose more than 0.5 percentage points. It supports avoiding redundant branches, but cannot justify adding several paths and calling the result cheaper without measuring all their cost. [TRACE](https://arxiv.org/html/2604.17304v1) combines induced-answer persistence with confidence across a window. Its answer induction still needs auxiliary generation from partial context, and some stable answers remain wrong. Our backend would additionally need exact branch restoration or repeated prefills; ordinary reasoning-token confidence is not an implementation of this method. Neither external result is reported as a Bonsai measurement.

### Independent router-endpoints screen: completed

- baseline: 16/24 correct, 24 normal; 31553 measured prompt+completion tokens, 488.205 seconds; reduction 0.0000%; baseline-correct losses []; wins [].
- cheap32: 21/24 correct, 24 normal; 21388 measured prompt+completion tokens, 328.931 seconds; reduction 32.2156%; baseline-correct losses ['modular-1', 'modular-2', 'modular-3']; wins ['code-runs-0', 'code-rotation-0', 'code-runs-1', 'code-rotation-1', 'code-runs-2', 'code-rotation-2', 'code-runs-3', 'code-rotation-3'].

All issued calls including excluded warmups: 53833 tokens; unknown artifacts []. Selected for the next independent/development gate: None. See `independent-router-train-measurement.json`. Independent synthetic feasibility only. This cannot establish 0.5 percentage-point noninferiority or full-benchmark performance.

### Router training feasibility: stop before fitting

The completed 24-case training screen has known costs, unchanged sources and an idle server. The baseline costs 31,553 tokens (16 correct); cheap32 costs 21,388 (21 correct), but loses three baseline-correct modular answers. Eight coding wins involve the original one-code-block contract: the baseline emits extra example blocks. No grader or extraction change is made. Even hindsight selection with observed correctness saves only 37.1882% (19,819 tokens), below the frozen 50% bound. Stop this router branch before fitting or calibration/test inference. Actual evaluation including warmups cost 53,833 tokens; the oracle is counterfactual, not measured deployed savings. See `independent-router-bound-measurement.json`.

### Python functional gate repeated: passed

All ten real execution tests passed after immediate owned-container cleanup. The infinite loop takes 2.253 seconds including cleanup; ordinary successful executions take approximately 0.27–0.39 seconds. Both frozen coding reference implementations also pass the existing isolated runner. Source/report hashes and timings are retained in `independent-python-functional-measurement.json`. This is functional evidence only, before model delegation or quality measurement.

### Independent python screen: completed

- baseline: 0/1 correct, 1 normal; 181 measured prompt+completion tokens, 2.401 seconds; reduction 0.0000%; baseline-correct losses []; wins [].
- python-once: 1/1 correct, 1 normal; 786 measured prompt+completion tokens, 4.525 seconds; reduction -334.2541%; baseline-correct losses []; wins ['python-interop'].

All issued calls including excluded warmups: 3857 tokens; unknown artifacts []. Selected for the next independent/development gate: None. See `independent-python-interop-measurement.json`. Independent synthetic feasibility only. This cannot establish 0.5 percentage-point noninferiority or full-benchmark performance.

### Python model interoperability: passed

After twelve excluded shape warmups, the independent explicit-tool control used one real Python execution and one final model response, with the correct normal, tag-free answer. It costs 786 prompt+completion tokens and 4.525 seconds versus 181 tokens and 2.401 seconds for the no-tool baseline, which answered incorrectly on this tool-request control. This single interface check is not a representative savings comparison; it only permits the preregistered fresh sixteen-case feasibility screen. All real costs, raw code and tool results remain retained.

### Grade-free output-only reachability bound

A read-only accepted-token analysis of all sixty returned requests in the older 4096-cap observer cohort verifies checksums, complete token coverage and reasoning-byte alignment. Deleting every token after `</think>`, including required correct answers, separators and EOS, could remove at most 9,223 of 49,818 actual tokens (18.5134%). This impossible-free-deletion ceiling rules out output-only trimming as a sole 50% solution in that cohort. It is not an intervention or attainable saving, and it is not transferred numerically to the newer 8192-cap baseline. The old run remains quality-incomplete because capped answers occurred. No grade, reference answer or task difficulty entered this analysis. See `output-only-bound-measurement.json`.

### Additional primary-source review: rank/entropy stopping

[SyncThink](https://arxiv.org/html/2601.03649v1) uses the raw terminator-token rank against a time/entropy threshold, rather than a fixed logit margin. Its published lambda is 0.8. This is a distinct potential native signal, although its per-dataset quality losses sometimes exceed our 0.5-point target and it has no Bonsai evidence. Full-vocabulary entropy cannot be reconstructed from our retained top-20 probabilities; missing ranks remain unknown. A possible implementation must retain exact MTP rollback semantics and compare a disabled control before testing any quality claim. [BOSS](https://arxiv.org/html/2610.26383v1) explicitly charges generation and adjudication prompts to one shared ledger. It improves budget allocation on tested Llama models, but compares substantially larger realized budgets than one greedy completion, so its accuracy results do not establish a 50% saving here.

### Prospective native rank/entropy experiment

Implement one opt-in SyncThink-inspired policy with fixed lambda 0.8 and threshold `floor(min(t, 8192) * exp(-0.8 * H))`, where H is full-vocabulary raw target-logit entropy and rank counts strictly higher logits (zero indexed). The paper does not specify its maximum pacing constant clearly; 8192 is our declared completion-cap adaptation, not an exact reproduction. Inspect at each valid UTF-8 accepted boundary after at least one reasoning token; no sentence-boundary requirement, task routing, answer probing or lambda/strength sweep. The already established end-tag sampler handles acceptance, phase and rollback; apply must not mutate sampler state. Default lambda -1 disables this feature. Original CUDA/MTP2/cache/context defaults remain unchanged.

Before model comparison require actual-vocabulary sampler tests for disabled equivalence, entropy/rank behavior, ties, nonfinite logits, reasoning phases, cloning/replay and MTP on/off functional controls. Build through the existing backend/image workflows and identify the new image separately. First use twelve independent synthetic cases with warmed disabled baseline and the single fixed policy. Require known full costs, all normal/tag-free responses, no baseline-correct loss and at least 20% prompt+completion savings for fresh confirmation. A failure ends this fixed policy rather than selecting another threshold. Do not interpret the source paper's macro-average as meeting our per-task or statistical quality requirement.

### Independent python screen: completed

- baseline: 13/16 correct, 15 normal; 27924 measured prompt+completion tokens, 437.209 seconds; reduction 0.0000%; baseline-correct losses []; wins [].
- python-once: 15/16 correct, 16 normal; 14590 measured prompt+completion tokens, 99.317 seconds; reduction 47.7510%; baseline-correct losses ['compute-walk']; wins ['compute-power', 'compute-power-sum', 'compute-code-zip'].

All issued calls including excluded warmups: 45404 tokens; unknown artifacts []. Selected for the next independent/development gate: None. See `independent-python-measurement.json`. Independent synthetic feasibility only. This cannot establish 0.5 percentage-point noninferiority or full-benchmark performance.

### Python pilot diagnosis and decision

The fixed sixteen-case screen completes with 47.7510% fewer prompt+completion tokens and 77.284% less measured request time (14,590/99.317 versus 27,924/437.209). The baseline has one capped response, retained as a failure. The candidate improves three answers but loses the previously correct graph-walk task. Its first program imports unavailable numpy; the isolated interpreter reports ModuleNotFoundError. After receiving that error with tools disabled, the model emits another tool call as literal text rather than a numeric answer. The original normal-completion field means stop/nonempty/reasoning-present, not tool-protocol validity; that text therefore counts as normal in the frozen harness but is plainly unusable and graded wrong. Do not reinterpret it as a valid answer, execute an unplanned second tool, install packages after observing the task, or tune the schema on this failure. The fixed arm stops here and cannot advance on aggregate gains. All 45,404 issued tokens, including warmups, are retained.

### Rank/entropy implementation details before inference

Astra independently confirms zero-based rank and a next-step clock. The implementation counts accepted generated reasoning plus one, explicitly resetting that clock after template prefill. It waits for at least one generated reasoning token. Pending split UTF-8 bytes suppress stopping until complete; there is no punctuation gate. Full-vocabulary stable entropy and strict-higher rank require two linear scans with no sorting. Apply does not change phase or counters; acceptance of the end tag determines DONE. Attempt trace messages explicitly do not count accepted interventions. Existing accepted-token statistics retain their older prefill-inclusive meaning and are not used as the new clock. Clone/copy retains both clocks. The next gate additionally requires reduced measured runtime, since scanning entropy has real overhead. No strength/time search is authorized by this protocol.

### Rank sampler code review before runtime

Astra found no numerical or phase blocker, but requested explicit split-UTF8 clone/replay tests and identified a conservative 16-byte latch that could permanently suppress stopping after a long incomplete token. Stop the first owned compiler container before any runtime publication or model test, retain its interrupted build log (exit 137), and replace that latch with a bounded final-codepoint tail. Add real vocabulary byte-token tests for pending state and clone/copy/replay. Start a fresh pinned build rather than reusing objects with changed source provenance. The pacing clock resets for each reasoning block, not across an entire multi-block answer; this is a declared adaptation. Real complete recurrent rollback remains an unresolved gate, not proven by sampler unit tests.

### Native runtime supervisor review

Astra's lifecycle review identified failure paths before execution. Log capture is now best-effort and cannot skip CID-based removal. SIGTERM/SIGINT enter cleanup; an owned pilot client runs in its own process group and must be terminated/reaped before restoring the original owner, preventing requests from reaching the wrong image. Deadline checks precede issued-request artifacts. Response parse/integrity errors retain unknown/incomplete status. Functional/pilot execution completion is distinguished from passing a quality/saving gate; restoration is separately bounded, outside the 1180-second experiment budget. Real process-group cleanup and race/escalation fixtures were added. No new model calls occurred during this review.

### Frozen rank feasibility inputs

The next native pilot uses twelve new independent cases in `independent-rank-cases.json` (SHA256 7050b054761cf8fce73e688525949542ae76c0ec4554126b0513c1dc2a10ac6b). Arithmetic, modular, subset and recurrence references are computed before inference, with two literal and two coding controls. They are distinct from the sixty-task development set and its holdout. Every new image/configuration retains its own warmups and baseline; earlier timings are not reused as new measurements.

### Rank backend build passed; image packaging retried

The fresh pinned backend build passes all actual-vocabulary sampler tests, including new full-vocabulary rank/entropy and split-UTF8 replay checks, and publishes verified runtime inventory cbf3e0a8ee73f36b8f813a13d2e04bb53eec331811a42bb1e5464ebedf7ff4f5. The first image_build.sh invocation fails while spooling a large COPY layer in RAM-backed /tmp (exit 125, no space). It produces no replacement image receipt or runtime measurement. Retain that log and repeat the unchanged image workflow with its supported TMPDIR pointing to ignored disk-backed results/syncthink-build-tmp. No model comparison has begun.

### Rank image packaging completed

The disk-backed TMPDIR rebuild succeeds. The immutable image is sha256:8732e3592e1a95eef3920904702ac9443e608c38289d845febfeb95be64b08c6 with verified Blackwell runtime inventory cbf3e0a8ee73f36b8f813a13d2e04bb53eec331811a42bb1e5464ebedf7ff4f5. The real API functional gate starts with separate original-image, new-disabled and rank-enabled MTP on/off controls. Compilation and sampler tests are not quality measurements.

### Grade-free Python second-call cost bound

Checksum-verified second-round API responses account for 5,352 tokens across twelve calls in the rejected Python pilot. Removing all those calls for free would leave 9,238 versus 27,924 baseline tokens (66.9173% optimistic reduction). This impossible-deletion ceiling does not assume successful execution, an adequate public output contract, correct programs or free fallback. No old answer is regraded. See python-second-round-bound-measurement.json. Astra recommends considering direct interpreter return only for explicitly supported complete public contracts; emitting source code through an interpreter adds no general semantic correctness guarantee. Integer-only optimization with all coding paths unchanged cannot reach 50% on the development cohort because coding already accounts for more than half its tokens. No coding passthrough or weak substring router is introduced merely to enlarge apparent coverage.

### Further primary-source review: token triggers and prefill adapters

[Mid-Think](https://arxiv.org/html/2601.07036v1) combines a closed think block with a new reason block and an Okay cue. Its Qwen3-14B table reports 2,589 versus 4,904 output tokens, but 92.1 versus 94.4 accuracy. It therefore does not establish our quality target. Our earlier prefix and marker tests already cover related token-trigger interventions; the exact format would also require a declared parser contract, rather than silently moving visible reasoning outside its accounting. No local result is inferred. [Sonata](https://machinelearning.apple.com/research/adaptive-thinking) predicts self-consistency from prefill hidden states using an offline-trained adapter. It could avoid repeated inference probes, but needs independent training and calibrated budget alternatives. Our current cheap32 alternative fails the independent optimistic 50% feasibility bound, so fitting a better predictor over those same two actions cannot solve that limitation. These are mechanism assessments, not newly measured savings.

### Native rank API functional gate: passed

All sixteen original-image, new-disabled and rank-enabled MTP on/off calls complete with known usage, unchanged sources and restored original ownership: 1,780 issued tokens and 104.792 seconds including server transitions. New-disabled messages and token usage exactly match the original image on all four controls. Rank-enabled MTP on/off messages and token usage also match. All four semantic controls pass; the multiplication uses 117 versus 345 tokens, while literal and coding controls remain correct. Raw logprobs show non-greedy accepted end transitions, confirming an actual intervention rather than an inactive option. These small controls are excluded functional evidence, not benchmark savings or a proof of full recurrent rollback. Proceed to the fixed twelve-case independent warmed pilot. See independent-rank-functional-measurement.json.

### Independent rank-entropy screen: completed

- baseline: 12/12 correct, 12 normal; 5748 measured prompt+completion tokens, 91.195 seconds; reduction 0.0000%; baseline-correct losses []; wins [].
- rank-entropy-0.8: 10/12 correct, 12 normal; 2491 measured prompt+completion tokens, 36.977 seconds; reduction 56.6632%; baseline-correct losses ['rank-subsets', 'rank-residue']; wins [].

All issued calls including excluded warmups: 9095 tokens; unknown artifacts []. Selected for the next independent/development gate: None. See `independent-rank-measurement.json`. Independent synthetic feasibility only. This cannot establish 0.5 percentage-point noninferiority or full-benchmark performance.

### Rank/entropy pilot decision: reject

The fixed lambda-0.8 policy saves 56.6632% prompt+completion tokens (2,491 versus 5,748) and 59.4525% measured request time (36.977 versus 91.195 seconds), but loses two baseline-correct answers: subset counting and modular exponentiation. All twelve answers finish normally without visible internal tags; the baseline scores 12/12 and the candidate 10/12. All 9,095 issued tokens including excluded warmups are known. Outer ownership supervision completes, verifies unchanged sources and restores the original owner. No threshold sweep, fresh confirmation or sixty-task run follows this failure. The independent coding references pass separately; an initial preflight attempted a missing reference field before any execution, then separately authored references were checked without changing frozen fixtures.

### Prospective terminal-interpreter controller

Astra recommends one distinct architecture screen, not a claim that the previous Python arm passed. Preserve exactly the previous first-call instruction/tool schema and 128 reasoning / 512 completion limits for all tasks. A successful bounded interpreter execution may directly answer only a single-user text request ending with one of two exact integer directives. Quotes, conflicting explanation/proof/code/other-output cues and additional roles suppress terminal delivery. This is a deliberately narrow heuristic, not a general language-contract proof. Whole stdout must be a canonical integer with at most one trailing LF and exit code zero, with no error flag. Mark its answer origin interpreter_stdout and finish reason controller_stop; preserve actual first response and charge only actual API usage, never invent a model completion. Successful unsupported outputs retain the original second-model flow. Any execution/argument error instead replays the original request once with remaining actual completion allowance, excluding tool errors and prior reasoning. No program repair or extra tool execution occurs. This jointly tests terminal delivery and generic failure recovery; it is not an isolated terminal ablation.

Freeze twenty new independent cases (SHA256 73c73699166b5307a022e9ca59bf515a8cf793043a55bb5b42a64e4f2a4a1b3e): eight integer tasks, six coding tasks and six unsupported/negative controls. Seven integer cases qualify; the lattice task contains the word step and is conservatively rejected by the guard. Expected eligibility is frozen before inference. Controls include quoted/negated directives, multiple outputs, an explicitly prescribed two-line explanation, fractions and division by zero. Do not claim the model actually exercised an error-replay branch unless raw events show it. Gate: at least 50% actual total P+C saving, lower measured time including sandbox, no baseline-correct loss, known full costs and protocol-complete outputs. Retain unchanged grading; new controller-origin finals are labeled separately from model stops. Failure ends this controller with no guard/schema/prompt tuning.

### Terminal controller review and functional checks before inference

Astra identifies that the previous executor combined stdout and stderr, and that the explanation fixture had ambiguous terminal punctuation. Before any model call, add optional separate-stream capture (old default preserved), share the same combined byte/time limits, and require empty stderr plus canonical complete stdout for terminal delivery. Seven real restricted executions pass: negative integer, zero, stderr-only, mixed warning, nonzero exception, timeout and overflow. The six coding references pass; their source/assertions are unchanged by the explanation-only fixture correction. The final frozen fixture SHA256 is e693f47f81526794a6a938b8d14e425c8c76c3477cd357b3c4b9268abb38993c, replacing the prospective hash above before inference. Explanation now explicitly requires two lines with an unambiguously quoted first-line string. Six controller unit tests cover literal stream contracts, actual usage, explicit answer origin, error and length replay, and unsupported public contracts. Seven report tests cover the fixed 50% and reduced-runtime gate. See independent-terminal-functional-measurement.json.

### Separate-stream UTF-8 correction before terminal inference

Astra catches a further stream validation issue: artificial interleaving of stdout/stderr chunks cannot establish either stream's UTF-8 validity. The separate-stream mode now strictly decodes each stream independently and labels combined output as diagnostic selector read order. Nine real restricted execution checks pass, including valid Unicode in both streams and separately invalid byte fragments that could otherwise combine into a valid character. The final terminal controller excludes extra stream telemetry from the model's unsupported-format second prompt, retaining the prior public tool-result fields. No model call precedes these corrections; the fixed twenty-case pilot starts afterward. See independent-terminal-stream-v2-measurement.json.

### Independent python-terminal screen: completed

- baseline: 16/20 correct, 20 normal; 13815 measured prompt+completion tokens, 228.446 seconds; reduction 0.0000%; baseline-correct losses []; wins [].
- python-terminal: 20/20 correct, 20 normal; 10990 measured prompt+completion tokens, 78.237 seconds; reduction 20.4488%; baseline-correct losses []; wins ['terminal-grid', 'terminal-code-rotate', 'terminal-code-dedupe', 'terminal-code-invert'].

All issued calls including excluded warmups: 27695 tokens; unknown artifacts []. Selected for the next independent/development gate: None. See `independent-terminal-measurement.json`. Independent synthetic feasibility only. This cannot establish 0.5 percentage-point noninferiority or full-benchmark performance.

### Terminal controller decision: below the fixed token gate

The complete twenty-case pilot has 20/20 correct versus 16/20, no paired loss and no visible internal tool tags. It uses 10,990 versus 13,815 actual prompt+completion tokens (20.4488% reduction) and 78.237 versus 228.446 measured seconds (65.7525% reduction, including sandbox execution). Six answers originate directly from canonical interpreter stdout; fourteen remain model answers. Eighteen candidate cases need one model call, two need two. Eight actual interpreter executions succeed; no original-request error replay is exercised by this model pilot. Deterministic functional tests cover that branch separately. All 27,695 issued tokens including excluded warmups are known; sources are unchanged and the server is idle. The 50% token gate fails, so no confirmation, guard/schema tuning or sixty-task promotion follows. The quality gains and runtime improvement remain useful observations, not achievement of the joint target.

### Further primary-source review: reusable skills, verifier and KV compression

[Thinking with Reasoning Skills](https://aclanthology.org/2026.acl-industry.154.pdf) retrieves compact procedural cards from a disjoint source library. Its coding results are mixed across models; added prompts can cancel completion savings. A local adaptation would require independently authored source material and frozen retrieval, with no development-task solutions in its library. This differs from our rejected generic algorithm instruction, but does not justify assuming a 50% gain. Astra is reviewing feasibility. [TrimR](https://arxiv.org/html/2505.17155v2) uses an external instruction-tuned verifier to detect complete, convergent answers; reported high-batch speedups do not include evidence for our GPU-constrained single-request configuration. Bonsai's earlier binary self-judge failures do not validate this external verifier. [Reasoning Path Compression](https://arxiv.org/html/2505.13866v1) compresses the KV cache rather than emitted tokens and reports a 1.2-point AIME accuracy loss at its highlighted setting. Its recurrent-state compatibility and requested quality/token targets remain unproven here. No local inference claim is inferred from these papers.

### Frozen retrieved-skill component protocol

Before authoring its evaluation fixtures, freeze twelve independently written textbook algorithm cards (library SHA256 b510ef1a91bbcb56b3f59412e3e37cd24979a2f566b4804319552c4a68aeecb9). No benchmark trajectories, solutions or IDs enter this library. Deterministic top-one BM25 uses k1=1.2, b=0.75, at least two distinct trigger matches and card-ID tie order; no auxiliary model or generated query. Insert at most one card with an applicability warning. Preserve medium effort, 8192 cap and the complete user prompt; no budget cascade. All additional actual prompt tokens and retrieval time count. Four retrieval unit tests pass.

Then author sixteen fresh cases (fixture SHA256 ae19ae8db66edee08ea68400e0f44ec8d6f958a9f9fcc5a3cebca47b82eb249c): eight coding and four mathematical coverage cases plus four controls, including two additional coding cases. This is deliberately enriched for card coverage, not an estimate of representative workload savings. Before model calls, record that the document-title decoy actually retrieves modular powers, the weighted scheduling decoy retrieves unweighted interval scheduling, and the bracket-counting decoy retrieves balanced delimiters; only the literal no-match control receives no card. These check rejection of inapplicable advice rather than merely no-op behavior. Astra independently reviews the implementation and all four mathematical answers. Cards sometimes supply nearly complete recipes: the mechanism is external procedural information, not merely changed thinking organization. Gate: at least 20% actual P+C savings, lower request time, all normal and no baseline-correct loss, complete known costs. This is a component gate and cannot satisfy the joint 50% goal. Freeze the cards, retrieval, prompt and fixtures with no post-result tuning.

### Skill warmup coverage defect found during the first invocation

The shared warmups all produce no retrieval match. Although the retrieval configuration runs, the actual augmented system-message path has no excluded warmup before timing collection. This does not meet the repository's per-configuration warmup requirement. Preserve the running invocation unchanged as diagnostic evidence, not a valid warmed runtime comparison. Do not edit its imported files or infer acceptance from its times. Any further comparison needs two excluded matched-card warmups for coding and numeric paths in addition to the no-match controls; this is a harness correction, not library or prompt tuning. A baseline-correct loss or insufficient token saving can still reject the mechanism without another model run, but cannot promote it.

### Retrieved-skill diagnostic result: reject

- baseline: 13/16 correct, 16 normal; 14366 actual prompt+completion tokens; 233.386 diagnostic seconds; baseline-correct losses [].
- retrieved-skill: 16/16 correct, 16 normal; 15743 actual prompt+completion tokens; 273.926 diagnostic seconds; baseline-correct losses [].

Reduction: -9.585132%. All issued tokens: 31053; unchanged sources and idle completion retained. The augmented-path warmup defect prevents valid runtime comparison. Token savings fail the fixed 20% component gate independently, so reject without a rerun or library/retrieval tuning. No promotion. See independent-skill-measurement.json.

### Frozen text-channel compute architecture before inference

The rejected native-tool terminal controller is not retuned. A distinct architecture removes its native tool schema and replaces it with a short visible-channel program protocol. Grade-free actual requests in the completed terminal pilot show 6,640 first-prompt incremental tokens (332 per task); this motivates testing schema overhead, not assuming it can be removed for free. The new controller also combines a bounded first attempt with original-request replay, so this is not an isolated schema ablation. The initial controller preceded new fixture authorship; Astra's pre-inference review then required rejecting contradictory tool-call metadata and explicitly reserving five-character [[RUN prefixes. No model call occurred before these corrections. Final controller SHA256: 0ff5cc80f19ab50fc4c8aa40a3c5bcd20e09fb9b3be7aa36257314859b371f37.

One 128-reasoning/512-completion call can return either an ordinary answer or exactly a marker and a single Python fence. Only the complete visible answer is parsed, never reasoning. Reject explanation, multiple fences, embedded backticks, excessive program length and tool-call metadata. Public marker collisions or unsupported message structures bypass the controller and retain the original request. One bounded separate-stream interpreter execution is allowed. Retain the previous narrow integer contract and stdout checks unchanged; label direct returns interpreter_stdout/controller_stop, with the raw model response and its actual API usage preserved. Successful unsupported outputs receive one model finalization with execution JSON as user data; execution errors or malformed/capped staging replay the original request once. Remaining allowance subtracts actual first completion tokens from 8192. No repair, second execution, benchmark identifiers, reference tests or gold answers enter the controller.

Freeze twenty independent cases: SHA256 c8ac10c6b022dc84ad5fd373e0e70f20792f7e52ba8cfe83929e7547a87b785a. Eight numerical cases, six coding cases, and six format controls include four public marker collisions. Those four exercise bypass, not generated malformed-program handling; deterministic tests cover malformed staging separately. All six coding references pass in the restricted executor, and all eight numeric answers receive independent cross-checks. Eight controller tests and three warmup coverage tests pass before inference.

Two excluded warmups per arm and shape cover integer execution, direct coding, ordinary literal output, marker bypass and fraction execution plus a second model call. Numeric warmups require actual terminal execution and fraction warmups actual execution plus two calls; all warmups must be normal and correct. Missing actual coverage aborts before measured requests, without searching for a replacement warmup or prompt. The fraction reference is independently computed as the sum of reciprocals 11..30, 2482853440057/2329089562800; the modular-power reference is 66. Fixed gate: at least 50% measured actual P+C reduction, lower request time including sandbox, no baseline-correct loss, normal protocol, unchanged sources and complete known costs. No post-result prompt/parser/guard tuning; a pass would only justify development-cohort evaluation, never the 0.5-point claim.

### New primary-source mechanism checks: surface compression and latent steps

[CONCISON](https://aclanthology.org/2026.aacl-long.268.pdf) protects mathematical/code content while removing discourse and using causal arrows plus tokenizer-filtered abbreviations. It reports output-token reductions rather than our full P+C objective; its Qwen evaluations disable the long reasoning channel, unlike our required medium configuration. Its aggregate 1.1-point accuracy decline exceeds our target, and its strip/continue experiment remains several points below baseline at some settings. Still, its content-preservation rules and actual-tokenizer filtering distinguish a bounded component experiment from the earlier generic Caveman prompt. No local savings follow from the publication. [Shorthand for Thought](https://arxiv.org/abs/2604.26355) requires supervised fine-tuning after vocabulary merges, so it violates the unchanged-base-weights scope. [Soft Thinking](https://proceedings.neurips.cc/paper_files/paper/2025/file/f7396d1c54d51416958d63e285377103-Paper-Conference.pdf) is training-free but feeds probability-weighted embeddings and uses entropy stopping; its highlighted length reduction is at most 22.4%. Supporting continuous embedding steps, accurate step accounting and MTP/recurrent state here requires a separate backend investigation. It is not a simple prompt/API intervention and is not assumed compatible with the current quantized runtime.

### Final pre-inference text warmup/protocol review

Astra catches two harness coverage gaps: direct coding/literal warmups could be satisfied by replay, and fraction warmups could be satisfied by an execution failure followed by original-request replay. Before any model call, require the actual direct one-call/no-execution/model-origin paths, and a successful interpreter result plus the actual execution-data continuation. Five coverage tests pass. Also reject unhandled visible native tool tags as normal finals outside the public marker bypass; nine controller tests pass. This final protocol validation correction changes text_compute.py SHA256 to 85e78e6d8794c89eb32070d110bf66a9c2a51140d661d086ffb3c9fc16e03f57, superseding the earlier preflight hash; fixture and prompts remain unchanged. Harness SHA256 is 71fa32f1be2288081d88ac87b0ab2ac876cf1a0ad283b4c73d11ff739d465803. Freeze all imported sources for the invocation.

### Prospective content-preserving notation component

Astra considers one fixed CONCISON-inspired, thinking-enabled adaptation worth a low-expectation component screen. The independent general vocabulary and prompt module precede fixture authorship; a pre-inference review clarifies that arrows express genuine logical consequences only. Unlike the source paper, preserve medium thinking and the 8192 completion allowance, without budget/routing/sampling changes. Keep necessary dependencies, exceptions, negations and corrections; protect numbers, operators, code, identifiers and literal strings. Final language, explanation and exact-format requirements remain unchanged; no output postprocessing. Symbol protection is an instruction, not a mechanically guaranteed invariant.

Freeze sixteen new independent cases, SHA256 f3cbe11b08984b8bcccac30bcc69fcc0db5fbf5e61766b3c728b54975ec2149e: six mathematics, six coding and four format/literal/explanation controls. Preserve this distribution despite Astra suggesting eight coding; it meets the requested minimum six and no result has been observed. All six restricted coding references pass and all six numerical answers receive separate computational cross-checks (independent-style-reference-validation/report.json). Before model inference, filter the entire twenty-pair general vocabulary solely with actual tokenizer costs in bare and leading-space contexts; retain every pair strictly cheaper in both. Save every request/response and the resulting fixed prompt. No selection using fixture responses.

Two excluded warmups per arm and numeric/code/literal shape; alternate AB/BA measured order; identical original graders. One candidate only. Component continuation requires at least 20% actual P+C reduction, lower summed request time, all normally completed answers, no baseline-correct loss, unchanged sources, full known costs and valid warmups. Failure means no prompt/dictionary/intensity sweep. A component pass cannot establish the required 50% or 0.5-point noninferiority. Record incremental prompt cost, reasoning/final lengths and abbreviation use to distinguish an ignored instruction from net overhead. No model call has yet been issued for this component.

### Independent text-compute screen: failed

- baseline: 0/0 correct, 0 normal; 0 measured prompt+completion tokens, 0.000 seconds; reduction unknown; baseline-correct losses []; wins [].
- text-compute: 0/0 correct, 0 normal; 0 measured prompt+completion tokens, 0.000 seconds; reduction unknown; baseline-correct losses []; wins [].

All issued calls including excluded warmups: 37444 tokens; unknown artifacts []. Selected for the next independent/development gate: None. See `independent-text-compute-measurement.json`. Independent synthetic feasibility only. This cannot establish 0.5 percentage-point noninferiority or full-benchmark performance.

### Text-channel compute: warmup prerequisite failed

The invocation ends before all twenty measured cases: zero measured requests are issued. Both baseline fraction warmups and both candidate fraction warmups hit the 8192 generated-token cap. The candidate first emits format-conflict discussion instead of a complete program, then original-request replay also caps; neither fraction execution nor successful execution-data continuation occurs. Other excluded shapes pass. All 37,444 issued tokens are retained, sources are unchanged and the server finishes idle. This is failure of the preregistered warmup prerequisite, not a measured token/quality comparison or evidence of efficacy on the twenty cases. Do not replace the fraction warmup, tune this policy or promote it. See independent-text-compute-measurement.json and the checksum-bound warmup evidence.

### Notation component tokenizer freeze

Actual server tokenization retains zero of the twenty proposed word pairs: none saves tokens in both bare and leading-space contexts. Retain the empty dictionary exactly; do not search more words. The planned screen therefore tests protected compact notation and causal structure only, without any abbreviation claim. All 80 tokenizer requests/responses are saved in independent-style-tokenizer.json; these are tokenizer operations, not LM generation calls. The one fixed component screen retains its original 20% continuation gate.

### Separate prospective private-JSON compute contract

Preserve the failed text-marker policy without repairs or replacement warmups. A new architectural hypothesis uses a native response-format grammar for a private {action,payload} envelope. The controller delivers an exact JSON-decoded answer payload or executes only a python payload; neither grammar nor successful execution establishes semantic correctness. Medium thinking, first 128-reasoning/512-completion limits, the unchanged narrow integer guard, one interpreter execution and the actual combined 8192 completion allowance remain fixed. Unsupported output returns to one final model call; malformed/capped envelopes or execution errors replay the original public request. Preserve all raw responses and charge all actual usage, escaping overhead and execution time. Model-payload and interpreter origins receive explicit controller completion provenance.

Astra reviews the pinned chat implementation: the grammar is active from the beginning and explicitly permits optional reasoning before JSON; do not claim it only activates after thinking. Before any model call, clarify that public answer payloads may contain requested code fences, reject duplicate JSON keys and non-UTF-8 surrogate payloads, and test strict round trips, phase boundaries and actual remaining-budget bookkeeping. Five unit tests pass. Freeze the corrected module before the five new functional cases in json_compute_contract.py. The gate checks direct code, exact Unicode/backslash literals, integer execution, explicit Python fraction execution plus model finalization, and a public literal JSON format collision. Require every exact answer, prescribed actual phase, normal finish, nonempty reasoning and fully known cost; failure stops without tuning. This gate has no warmed comparative timing or efficacy claim. Only a clean pass could justify a new independent efficacy pilot.

Frozen tools/json_compute.py SHA256 e1b3f20c6b67dc738edd101c9eb38c8d3886779d41f4baf47e9666acfa7a43ba.

Frozen tools/json_compute_contract.py SHA256 51a9649aff2f20b992e600caf71018bac58a4348b30d2f58699edaca3a281439.

### Further source checks and limits of latent projection

[A*-Decoding](https://arxiv.org/abs/2505.13672) allocates a search budget with external process supervision; its savings are relative to inference-scaling competitors, not proof of halving our one-path baseline. [Opt4Reasoning](https://arxiv.org/html/2609.34181v2) projects step-boundary hidden states into a learned low-dimensional convex region, preserving orthogonal residuals. Its published range includes over 50% output reduction, but fitting uses gold-conditioned MATH training traces and hyperparameter selection uses MATH500. Those inputs cannot be used here. Independently authored trajectories could support a separate fit/test geometry study, not immediate transfer of the published gains. Existing local captures retain short-prefix end states and their mean difference, not the step-boundary trajectories needed for this geometry. Dynamic in-forward projection also needs a distinct GPU implementation and MTP verification/rollback validation. Astra recommends a later independently fitted geometry study rather than relabeling the old control-vector evidence or claiming runtime compatibility. No projection experiment has run locally.

### Notation trace observation while frozen screen runs

The compact-style flatten_once trace spends 5,793 completion tokens versus baseline 422, repeatedly considering extra input conventions and whether strings/bytes should be exceptions, despite the public contract saying each iterable is concatenated. Its final implementation passes the frozen finite tests, but those tests do not establish every iterable behavior. Preserve the original grade and tests; do not add post-result checks to change this run's score. This illustrates why passing a small coding test set is not a general quality guarantee and why trace-length reduction cannot be inferred from a compact final answer. A separate numeric answer is already a paired loss. No prompt adjustment follows.

### Frozen grade-free trace logging

Add post-run descriptive logging of lexical 16-unit exact repeats, repeated normalized paragraphs, fixed uncertainty/verification word matches, reasoning/answer characters and actual per-attempt API costs. Feature extraction receives text only; no task IDs, expected answers or grades. English lexicons are deliberately limited observational signals, not confidence or error detectors; repetition can accompany valid correction and cannot authorize path pruning. Preserve every raw response and bind source/report checksums. No feature is used to alter a policy, fit a model, change a grade or claim causal savings. Two boundary tests pass. Freeze trace_diagnostics.py before applying it to complete saved baseline/cascade runs; source SHA256 aecf86144e646d31bb90e9888035c3f66a69e4bc953e30e34e674179ddab27ac.

### Independent compact-style screen: completed

- baseline: 15/16 correct, 16 normal; 15803 measured prompt+completion tokens, 256.005 seconds; reduction 0.0000%; baseline-correct losses []; wins [].
- compact-style: 15/16 correct, 16 normal; 15571 measured prompt+completion tokens, 278.552 seconds; reduction 1.4681%; baseline-correct losses ['style-knights']; wins ['style-code-median'].

All issued calls including excluded warmups: 33062 tokens; unknown artifacts []. Selected for the next independent/development gate: None. See `independent-style-measurement.json`. Independent synthetic feasibility only. This cannot establish 0.5 percentage-point noninferiority or full-benchmark performance.

### Notation component decision and channel diagnosis

Reject the fixed component: baseline and candidate both score 15/16, with one baseline-correct knight-count loss and one median-code gain. All sixteen answers finish normally, but total actual tokens fall only from 15,803 to 15,571 (1.4681%) while summed request time rises from 256.005 to 278.552 seconds (8.8075%). All 33,062 issued tokens including excluded warmups are known; sources are unchanged and the server is idle. No prompt, dictionary or intensity search follows and no sixty-task promotion occurs.

Separate post-run actual-server retokenization estimates reason/answer channels without replacing API usage: baseline reasoning 12,746 and answer 2,281; candidate reasoning 12,135 and answer 564. Thus estimated reasoning falls 4.7937% while final output falls 75.2731%. Actual completion falls 15,075 to 12,747, but prompt overhead grows 728 to 2,824 (131 extra tokens per task). This is mostly shorter final output, not a successful halving of thinking. String-boundary token estimates do not exactly sum to completion counters and are never added to total usage.

Frozen grade-free trace logging also reconciles all actual attempts of the native sixty-task baseline (60 calls, 55,781 tokens) and best cascade (69 calls, 46,422 tokens). Exact repeated 16-unit reasoning windows number 589 and 482 respectively. These lexical units are not model tokens, and duplicate-window counts cannot establish redundant semantic work or safe stopping. A generic checksum audit verifies fourteen retained measurement indices and all their indexed files without mismatch; this is artifact integrity, not a fresh runtime or quality-acceptance audit. See trace-channel-diagnostics-measurement.json for bound diagnostic artifacts.

### Private-JSON functional contract: reject before efficacy pilot

Four prescribed phases pass: exact code and Unicode/backslash payload round trips, one integer execution with interpreter-origin delivery, and one fraction execution followed by a model final. All five delivered answers happen to be correct and normal, but the public-literal JSON case incorrectly executes print(0) instead of returning the literal as an answer payload. A second model call eventually returns the requested literal. Outer JSON syntax therefore does not guarantee correct private/public action semantics. This fails the preregistered phase contract, despite the final answer being correct.

All seven API calls total 2,145 actual tokens; sandbox execution and actual phases are retained. Sources remain unchanged, all costs are known and the server finishes idle. Timings are functional diagnostics only. No prompt/parser/collision-rule tuning, replacement contract case, twenty-case pilot or sixty-task promotion follows. See independent-json-compute-contract-measurement.json. This is a protocol result, not proof of token savings or a general impossibility result.

### Frozen bounded teacher-trace geometry feasibility study

Astra recommends at most sixty minutes for a capture/geometry preflight, with no active projection. Use 24 independently authored public instances: twelve fit and twelve test, each six mathematics and six coding. Fit/test share problem templates but not identical public questions; this measures representation changes across instances, not unseen problem families. All twelve code references pass the restricted executor; all mathematics results receive separate computational checks. A duplicated recurrence instance is corrected before any model input or capture, and the final fixture contains 24 distinct prompts.

Three teacher-authored, correct intended plans per task contain two paragraphs: direct, verbose, and necessary pitfall/correction controls. These are not model-generated reasoning or certified complete proofs; the reference checks establish task solutions, not every natural-language claim. Actual medium chat templates and tokenizer results for every exact prefix are retained. Capture all 144 paragraph endpoints at fixed block24, using a complete microbatch per prefix, exact special-token parsing, GPU0 weights/KV/state and recurrent resets. No generation, MTP acceptance or warmed latency claim is involved. A repeated first-prefix reset must have relative activation error at most 1e-4.

Freeze PCA dimension ten, centering and basis fitted only on all 72 fit states; no whitening, dimension/layer scan or test refitting. Measure paired distances to the fit-direct center per test task, reporting both paragraph boundaries and domains separately. Token positions and trace lengths remain explicit. Necessary controls include distinctive correction wording and length; this confounding and the common direct center prevent interpreting distance as correctness or safe intervention. No projection follows regardless of a favorable plot. Two boundary tests verify fit/test separation and fixture balance.

Frozen sources and fixture SHA256:

```json
{
  "tools/extract-reasoning-geometry.cpp": "2cc63a4badaf3370229ceb797e99f4abf7d20292ada29ba5b3607771ced4605c",
  "tools/capture_reasoning_geometry.py": "73fa21823774518b234f5073f07b0ffdb8732e600261e9c90d3857b9ea01ebaa",
  "tools/prepare_reasoning_geometry.py": "65715970e3eb446707bd5d66223859c2e5aee31b28b1fb902c8488437c3bf09c",
  "tools/analyze_reasoning_geometry.py": "fe3fe459e498e345a03058102dc4c5166f4c9c8f61e0ad180bad77d37771ec70",
  "tools/make_geometry_fixtures.py": "d3b0295f276f2924160ddd9dd8bcc7f03c7b5ff08ae5c3e343ec11b0e18c9200",
  "data/research/strategic-20261112/independent-geometry-cases.json": "46bf6b9d2ffb2118b2ca3ff96d6a91bba4a536ad31c3878d8012b1564c8687fe"
}
```

### Geometry capture initialization failure: retained, no states

The first helper loads the local model but fails during common sampler initialization with Experimental reasoning controls require template tags and host sampling. No endpoint states or generated completions are produced. The launcher removes only its owned capture container and restores the original server to healthy idle slots. The retained failed report and stderr remain under independent-geometry-capture. Investigation finds the temporary development include tree has acquired the newer rank/entropy sampling field since the old research image was built, making its C++ common-parameter layout incompatible with that image. This is a capture-tool ABI failure, not a geometry or token-saving result. Do not bypass the check or alter model prompts; compile against the matching older header layout and retain a separate second invocation.

### Reporting clarification: independent screens are not sixty-task results

The user asks where the twenty-case results originate. Clarify that the terminal-interpreter screen uses twenty newly authored tasks, not the frozen sixty-task benchmark or a benchmark subset. The twelve- and sixteen-case screens are also separate mechanism/functional checks with their own paired baselines. They cannot enter the sixty-task Top 10 or replace its quality estimate. Since the previous full-cohort result there is no new better complete sixty-task measurement: 55,781 baseline tokens versus 46,422 for the best reproduced cascade. The report now highlights this separation explicitly before the independent-screen table.

### Teacher-trace geometry preflight completed: no safe projection target

The matching-header capture succeeds: 144 endpoints, 5,120 dimensions at block24, exact repeated-prefix activation equality after recurrent resets, 11,071 prefill tokens including two reset probes, zero generated completion tokens. This is auxiliary capture computation, not benchmark P+C usage or a warmed throughput comparison. Original server restoration to healthy idle is confirmed. The first failed initialization remains separately retained.

Fit-only ten-dimensional PCA explains 72.8493% of fit variance. On twelve test tasks, direct representations are closer to the fit-direct center than verbose representations on 10/12 tasks (mathematics 4/6, coding 6/6). However, necessary pitfall/correction controls are no farther than verbose on only 4/12 (mathematics 1/6, coding 3/6). Mean paired squared-distance excess over direct is 7.4292 for verbose and 7.5894 for necessary. Both paragraph boundaries show the concern: verbose/necessary excesses are 4.3777/5.1060 at boundary1 and 10.4806/10.0728 at boundary2. Descriptive trace-length/distance correlation is 0.5136 across repeated test states, not an independent-sample significance calculation.

The representation signal therefore does not establish a safe compression target: necessary reasoning is moved away from the direct center similarly to verbose wording. Fixed teacher wording, prefix length, shared task templates and code/math domain remain confounded. No projection, dimension/layer sweep, region fitting, token-saving estimate or sixty-task promotion follows. This does not disprove Opt4Reasoning; it rejects treating this small center-distance observation as a safe local intervention. See independent-geometry-measurement.json and checksum-bound raw captures.

### Prospective user-requested three-prefix readiness controller

The user explicitly requests three distinct 128-token thinking prefixes with a
Yes/No model readiness check after each; return after the first Yes, otherwise
select the highest DeepConf-style confidence and continue that single path in
256-token steps with another readiness check after each. The unchanged frozen
60-task development suite remains the evaluation target. Also report reached,
judge-Yes, final-correct and final-incorrect counts separately for direct
attempts one, two and three. Readiness is not correctness.

Frozen implementation: tools/reasoning_path_judge.py. Sample the unchanged task
at temperature 1, top_p .95, top_k20, min_p .05 and seeds 4711/5741/6827. Stop
at the native </think> marker before visible answer generation. Initial caps
are 128 actual completion tokens (therefore at most 128 reasoning tokens,
with a natural closing marker charged if emitted). Judge sees original public
messages plus the full partial trace as JSON, no labels/tests, with thinking
disabled and an eight-token cap. Exact Yes/No, case-insensitive and surrounding
whitespace only, is required. All-No selection maximizes the minimum complete
32-position mean of negative mean top-20 log probabilities; a trace shorter
than 32 uses its whole available mean, explicitly labeled. Closing-marker
positions are excluded. Complete actual probability coverage is mandatory;
ties choose the earliest path. This is DeepConf-inspired, not a calibrated
correctness probability or a faithful reproduction of the full DeepConf search.

Selected paths get at most eight 256-token continuations, each judged. A Yes
finalizes immediately through the native content continuation template. At the
continuation limit finalize anyway, explicitly marked without a Yes; never
silently promote that event to readiness success. Final generation cap2048;
actual completions across discarded paths, judges and finalization share an
8192-token ceiling. Repeated prompt prefills are additionally fully charged.
No baseline fallback, gold-assisted routing, repair or grader changes. Text
prefix reconstruction is not live KV resume. The original default runtime
and its MTP2/32000/q8/FA/CUDA0 settings remain unchanged.

Astra reviewed the design and highlighted self-judgment errors, full exploration
cost, correlated confidence and exact continuation contracts. Four deterministic
protocol tests pass, including direct positions1/2/3, selected-path continuation,
limit exhaustion and invalid judge/logprob rejection. Independent API contract
calls show 128/256 continuation accounting and full prefix preservation; a
native thinking stop then content finalization returns37 for23+14. These are
functional checks, not benchmark scores. Raw preliminary contract artifacts
remain under /tmp/bonsai27/judge-path-probe; retain them in the identified
functional run before the sixty-task experiment. No result-based threshold or
prompt tuning is planned.

### Three-prefix functional run completed; technical empty-window fix

The identified independent two-case functional run is complete, not a benchmark:
results/strategic-20261112/three-path-judge-functional. All issued27322P+C tokens
are known;0/2correct, one normal selected final,134.068s diagnostic. The addition
case's three correct partial traces receive No; a subsequent native close-only
continuation triggers a logging exception because there are no new reasoning
positions. The fractional-sum case completes all eight chunks and finalizes
without any Yes; its selected answer is wrong. Do not retune the judge or select
new warmups based on these outcomes. The original sixty-task fixture SHA is
88832da898449ad00bc7b22533a1b2958fdf2278b05a00db8d03cd6c376a97f7 and matches
both retained native baseline fixture objects and source hashes exactly.

Before benchmark collection fix only empty continuation-confidence logging:
a close-only continuation has score null and zero positions, rather than
throwing. Initial paths still need nonempty confidence; continuation scores
are diagnostics, never used to rerank or switch paths. Also derive initial
attempts reached from saved actual calls even when protocol processing fails,
and retain per-phase P/C/total/call-count costs. These fix accounting/protocol
handling, not the frozen question, budgets, sampling or selection rule.
The four preliminary API contract calls cost740actualP+C tokens, separately
from the identified two-case run; preserve their artifacts in results before
benchmark collection. No token-saving or quality success is inferred.

### Close-only functional correction verified; sixty-task plan frozen

The addition-only technical recheck completes correctly with2472actualP+C
(2289prompt,183completion),15.556s diagnostic, all costs known and sources
unchanged. The judge still never says Yes; after eight close-only continuation
checks the fixed controller finalizes without readiness. No question/sampling/
selection/budget adjustment follows. These are functional observations, not
additional benchmark cases.

Run the full original sixty tasks with all fifteen excluded family/difficulty
warmups first. tests/run-path-judge-benchmark.py snapshots every imported
research-tool source and retains per-call requests/responses, phase/path,
idle checks, GPU telemetry and timestamped identified server logs. Retain known
protocol failures as failed cases, without retry; unknown transport costs stop
the invocation. Each invocation has1200seconds and each case240seconds. If a
clean invocation deadline occurs between tasks, a frozen --resume operation may
continue the same plan only with all prior costs known, unchanged source hashes
and confirmed idle. It retains every earlier case/warmup and distinct segment
telemetry/logs. Overall measured sixty-task time is never reset; exceeding1200
seconds makes complete_suite_within_twenty_minutes false. Such segmentation is
not satisfaction of the original full-suite twenty-minute goal. No new subset
or independent screen is substituted for the sixty cases. The active runtime
is unchanged and the current original baseline is a matched-image recorded
measurement; any subsequent fresh baseline must be labeled separately.

### Mid-run audit requested by the user: judge thinking is disabled

The user asks whether the Yes/No question accidentally enables thinking. Audit
all retained judge requests/responses, not just controller settings. The first
76 completed judge calls (including warmups) all have enable_thinking=false,
empty reasoning_content and two actual completion tokens per Yes/No answer.
They consume47597prompt+152completion=47749tokens. A checksum-bound follow-up
snapshot covers79calls:40excluded-warmup judges cost16705P+80C=16785;39measured
judges so far cost31885P+78C=31963. All79requests disable thinking and all79raw
responses have empty reasoning. See judge-thinking-audit-interim.json in the
active sixty-task run. This is a mid-run configuration/accounting audit, not a
complete benchmark result. The large judge cost is repeated input processing,
not extra generated judge reasoning. Main thinking calls remain medium.

Astra's read-only implementation review requests separate raw-judge Yes counts
from final-answer correctness even after finalization errors, explicit close-only
checks with zero new reasoning, and three separate time measures (case time,
active invocation time, UTC elapsed including resume gaps). It also identifies
that the invocation guard is logical, not an external hard supervisor. Do not
claim a strict twenty-minute complete-suite guarantee. Before any resume,
manually reject finalization_error and compare captured image/executable/model/
argv identity with segment0; source/plan matching alone is insufficient.
Retain raw partial-case costs separately if a transport failure aborts the run.
No running source is changed in response to this review.

### Objective correction and prospective latency repeats, 15:30 UTC

The user clarifies that end-to-end latency at preserved quality is the primary
objective. Actual API completion_tokens counts all newly generated thinking,
visible answers, discarded branches and Yes/No outputs; do not add reasoning
tokens again. Prompt tokens and actual cache counters are runtime diagnostics.
Earlier P+C-based gate outcomes remain historical, not retroactively changed.
The recorded full60 native baseline generated48925tokens; bounded-delimiter
produced38043 (22.24% fewer), with697.875s vs999.506s and57/60 vs56/60.

Stop the uncached three-path diagnostic deliberately:9/60 completed measured
cases,9correct,12461actual completion tokens and507.425s. There are15 excluded
warmups and an unknown in-flight request case-024/attempt-007. The run remains
incomplete and unranked; final evidence capture was interrupted. Never treat
118180P+C as generated tokens. Main repeated prefills and cache_prompt=false
are a technical cost defect, not extra hidden judge reasoning.

Astra medium independently recommends repeating unchanged Python-terminal on
the frozen60: independent20-case results20/20 vs16/20 and78.237s vs228.446s
including sandbox costs previously failed only the P+C gate. This justifies a
new latency screen; it does not validate the full60 or0.5pp noninferiority.

Launch the identical pinned image with two explicitly assigned GPU slots,
main0 and judge1, cache_prompt=true, no CPU cache (--cache-ram0), CUDA0/MTP2/q8.
Global context remains requested32000; capture actual allocated/per-slot sizes
rather than assuming two32000 contexts. Baseline, unchanged bounded-delimiter,
unchanged Python-terminal and path-judge-v2 each get the original15 excluded
warmups and60 measured tasks, unchanged graders. All calls are sequential.
Runner includes Python execution and controller overhead inside task latency.

Path-judge-v2 changes cache placement and stops repeating unchanged naturally
ended thinking: after all three No, finalize the selected naturally ended path
with explicit natural_end_without_yes. Otherwise continue at most256 per chunk;
natural ending remains allowed, without forcing spurious extra reasoning.
There is no new judge prompt, confidence threshold or benchmark-informed route.
Astra advises this technical correction; a No is never proof of incorrectness.
Initial paths share slot0: selecting an older path may replay its prefix, and
only actual counters establish cache reuse. No95% cache assumption is made.

### Cache-separated functional pilot completed, 15:25 UTC

Identified independent addition check: correct37,159actual generated tokens,
11.904s task /17.466s invocation,7calls,585prompt and155actual cached tokens
(26.50% weighted input cache hits). All three judges returnNo despite correct
reasoning; explicit natural_end_without_yes finalization avoids eight redundant
close-only checks. This is a technical pilot, not a warmed quality comparison.
Actual slots report16128tokens each, requestedglobal32000 rounded by backend
to32256. No implicit full32000 per-slot claim. Cache inspection shows selected
older-path finalization reuses23/75prompttokens, not the full reasoning prefix;
the experiment measures remaining replay rather than assuming persistent forks.
Four protocol tests pass. Fresh baseline is now running before the prospectively
frozen Python-terminal, bounded-delimiter and cached path-judge-v2 arms.

### Further read-only Astra latency review during the frozen batch

Astra recommends a later isolated V3: retain initial top20 confidence scores,
but remove unused continuation logprobs/top_logprobs after independently
confirming identical generated IDs/answers/finish. The earlier full observer
showed roughly9.5% instrumentation overhead; that is not a measured V3 saving.
Other candidates are avoiding duplicate idle polls between successfully returned
calls and separating HTTP time from JSON persistence. Preserve complete raw
artifacts and strict checks after any failure. Do not alter the running batch.
The unchanged margin12 setting (independent11/12 vs11/12, no paired losses,
14.47% latency reduction) is a secondary repeat candidate if time remains.
Do not combine it with V3 or promote it from this tiny independent screen.

### Fresh warmed two-slot baseline completed, 2026-11-12T15:43:28.421408+00:00

Frozen60 completed with15excluded warmups; {"cases": 60, "correct": 56, "normal": 59, "prompt_tokens": 6856, "completion_tokens": 48925, "total_tokens": 55781, "seconds": 935.879933556891, "cached_tokens": 0, "weighted_cache_hit_rate": 0.0}.
All issued costs known; sources unchanged; full invocation 1038.4632327040017seconds, within1200. No candidate conclusion yet.

### Astra review of the new tool-flow failure, during the unchanged run

One completed coding task executes a function definition successfully but prints
nothing, then consumes the remaining7692tokens in an unsuccessful tool-result
answer. The first500tokens plus continuation total8192; no hidden usage exists.
Astra recommends a separate future arm that withholds compute tools only for
explicit public requests to return source code, with ambiguous requests unchanged.
Use independent authored complex-code and code-as-data contrast tests, fixed
routes and strict graders before any new60. Do not add a NoThink classifier yet.
Do not combine routing and empty-output recovery in one experiment. Empty stdout
is not semantic success. Visible code continuation is not presumed quality-neutral:
prior independent Unicode regressions remain relevant. No active source changes.

### Python-terminal full60 completed; reject, 15:59 UTC

Fresh unchanged Python-terminal:53/60correct,58normal,C46992,P34713,
903.460s vs baseline56/60,59normal,C48925,P6856,935.880s. Only3.46% less
latency and3.95% fewer generated tokens, with5pp lower development accuracy.
Four paired losses (two code, two date) and one date win. Actual input cache
hits13612/34713=39.21%; serverprefill53.948s,decode843.333s,other6.178s.
All costs known, unchanged sources, fifteen excluded warmups, total invocation
under1200. Independent20-case speed/quality advantage did not generalize.
Preserve the historical pilot and this negative result without filtering cases.

The queued bounded run stops before its first API call: archived pure-policy
validation rejects the transport-only id_slot field. Zero issued/generated
cost, incomplete unranked artifact retained. Fix only the adapter: remove
id_slot before archived planning and insert slot0 at actual dispatch, retaining
that actual request in raw artifacts and controller attempts. Cache remainsTrue.
No profile policy, grader or fixture changes. New output directory for rerun.
Also preregister unchanged native margin12 as a subsequent sixty-task latency
repeat, based on the previously independent no-loss12-case screen, not this
suite's answers. It gets the same fresh runtime and15excluded warmups.

### Transport adapter functional recheck completed, 16:02 UTC

Bounded addition recheck returns37 normally,79actual generated tokens,1.512s
technical task time; all costs known and source hashes unchanged. This is a
functional adapter check, not a timing comparison or an extra benchmark task.
The corrected full bounded run uses latency-repeat60-bounded-delimiter-v2;
retain the earlier zero-request adapter failure. The subsequent pathv2 and
margin12 runs are frozen in batch2. Their timing comparisons use the fresh
56/60,935.880s baseline; never mix the old999.506s timing into this cohort.

### User excludes further MTP/DFlash tuning

The user states MTP and DFlash2 have already been sufficiently tested and MTP2
is optimal. Cancel the proposed2/4/8 pilot before issuing any inference or
changing any runtime. No MTP experiment was performed in this follow-up.
Retain n_max2, CUDA0 placement and existing draft settings. Subsequent work
focuses on reasoning, continuation and unnecessary inference calls. Raw MTP
counters remain useful diagnostics; they are not a new optimization search.

### User refocuses the remaining search on generated-token reduction

The user identifies generated tokens as the remaining major lever. Prioritize
actual completion_tokens across all reasoning, answers, discarded branches and
judges, with total latency as the final outcome and quality unchanged. Do not
restart MTP/DFlash or generic runtime searches. The current bounded/path/margin12
full60 batch directly tests this scope and remains unchanged. Cache diagnostics
explain overhead but cannot substitute for reducing generated work.

### Generated-work triage with Astra, 16:12 UTC

The fresh baseline's actual server timings reconcile 914.272314 seconds of
decode, 21.182614 seconds of prefill and 0.425006 seconds of remaining measured
controller/HTTP/persistence time. Decode is 97.69% of the measured task time.
This supports prioritizing generated work; it is not a claim that every emitted
token has identical latency or that prompt processing is free.

Astra rechecks the independent cached addition pilot: the judge receives the
complete draft containing `23 + 14 = 37`, but returns No without thinking.
There is no observed serialization or phase loss. A plausible explanation is
that "task solved" includes the requested final output format, which the next
finalization call is supposed to supply. This is a semantic hypothesis, not
proof of the judge's internal reason. A later independently authored contrast
test could distinguish solution-information readiness from complete response
compliance. Changing that question would be a new policy, not a bug fix; the
current three-path batch remains frozen.

Astra's proposed public-code counterexample guard duplicates the prior P0--P2
coverage study (7/18 public coding examples). It is not a new untested main
mechanism. Existing witness() certifies only the complete narrow Boolean task;
it does not silently execute coding benchmark examples. No new verifier arm
is justified by that suggestion alone.

Recheck primary ASAG, SyncThink and RPC sources. ASAG's attention-state signal
still needs separate hybrid/Flash Attention integration. SyncThink's fixed
rank/entropy component already has an independent local study. RPC prunes KV
entries rather than reducing emitted tokens and reports a 1.2-point AIME
quality loss in its abstract; it does not satisfy the current mechanism or
quality goal. No duplicate experiment or external-to-local saving claim follows.
Sources: https://proceedings.mlr.press/v306/li26ev.html,
https://arxiv.org/abs/2601.03649, https://arxiv.org/abs/2505.13866.

### Prospective rendering-readiness diagnostic, before inference

With Astra, freeze one alternative question in
data/research/strategic-20261112/independent-render-readiness-cases.json.
It asks whether a definite answer or complete deliverable is present, allowing
only copying/formatting next. It expressly does not certify correctness. Eight
new independent contrast pairs cover number formatting, definite wrong result
versus guess, alternatives, completed/open correction, code versus plan, missing
code branches, required explanation and multipart completeness. Labels precede
inference. A finished incorrect result intentionally has a Yes label: further
reasoning might have corrected it, so this recognition task cannot validate safe
stopping or the quality target.

After the current full60 batch, compare the unchanged original question and
this one candidate on identical task/draft JSON, with thinking disabled,
temperature0, eight completion tokens and seed4711. Retain two excluded authored
warmups per question; alternate arm order by case. Count every actual completion
and prompt, preserve raw requests/responses and runtime identity. Candidate gate:
16 valid outputs, zero false Yes among eight unfinished cases, and at least7/8
true Yes. Failure ends the diagnostic without wording or threshold revision.
Passing permits only a separate independent real-finalization test, not a new60
or a safety/accuracy claim. No active controller or running source is changed.

### Bounded-delimiter repeat completed, 16:16 UTC

Fresh full60:57/60correct,60normal,C38043,P8379,cached1487 (17.75% of
input),721.803596 measured seconds. Matched fresh baseline56/60,C48925,
935.879934seconds:22.2422% fewer generated tokens and22.8743% less task time,
zero paired losses and one paired win. All costs known, sources unchanged,
15excluded warmups,809.071seconds full invocation. Generated counts and grades
match the earlier full60 bounded arm exactly; older697.875seconds timing belongs
to its own baseline cohort and is not substituted for this new measurement.
The50% generation target remains unmet. Retain the earlier zero-request adapter
failure separately; the corrected complete artifact is
results/strategic-20261112/latency-repeat60-bounded-delimiter-v2.

### Readiness diagnostic pre-inference review

Astra identifies and fixes diagnostic-only accounting before any call: derive
all-issued costs from every raw request/response, including a returned response
whose later idle check fails; invalid or missing usage stays unknown. Freeze
all tool modules and benchmark-import dependencies, rather than just the direct
parser. Alternate arm order by contrast pair, balancing both readiness labels
across orders. No timing inference is planned from this semantic diagnostic.
The negative examples deliberately contain explicit incompleteness cues, so
even a pass cannot establish subtle real-trace detection. The original question
has a different semantic target: its confusion matrix against readiness labels
is diagnostic, not evidence that it is generally worse at its own task.

### Three-prefix cached screen stopped incomplete, 16:36 UTC

The twenty-minute guard interrupted an in-flight request. Retain 29 completed
measured cases, 28 correct, 33,487 actual generated tokens and 936.603406 task
seconds. Their matched baseline cases used 36,939 generated tokens and
713.422011 seconds. This partial result cannot meet the full-suite 50% target:
its already-known generated count exceeds half the entire baseline's 48,925.
It is not a complete sixty-case comparison and is excluded from rankings.

Completed measured phase totals are initial reasoning 10,586 tokens (83 calls),
continuation reasoning 15,219 (73), final answers 7,370 (29), and no-thinking
judges 312 (156). All 156 returned judges have empty reasoning_content. Direct
attempt 1: two Yes, both correct finals, out of 29 reached; attempt 2: zero Yes
out of 27; attempt 3: one Yes and a correct final out of 27. These denominators
cover only completed measured tasks, not all planned sixty.

case-044/attempt-018 has no returned API usage and remains an unknown cost;
the immediate final idle check also failed. Do not resume or reconstruct a
complete result. The subsequent independent diagnostic confirms idle slots
before issuing anything new. A later read-only source check finds the frozen
sources unchanged; it does not rewrite the incomplete report or replace its
failed finalization. See three-path-cache-partial-measurement.json for bound
evidence and all known costs, including warmups and the partial task.

### Rendering-readiness diagnostic completed; reject, 16:37 UTC

Both frozen questions produce the same measured confusion counts: 16 valid
binary outputs, five true Yes, three false No, eight true No and zero false
Yes. Both miss the definite-but-wrong result, resolved alternative and complete
multipart draft. The candidate fails the fixed minimum seven of eight true
Yes. Its instruction to ignore correctness does not establish that the model
can separate these concepts reliably. No wording or threshold revision follows.

All 36 calls, including four excluded warmups, cost 72 actual generated tokens;
all costs are known, sources unchanged, and final slots idle. This semantic
diagnostic measures neither safe early stopping nor benchmark accuracy. The
prepared single-prefix controller and twelve-task end-to-end pilot remain
unrun because their prerequisite failed. Astra's pre-inference review addressed
strict code blocks, duplicate JSON keys, integer contracts, actual controller
source snapshots and explicit Yes-path coverage; no result is claimed for that
unexecuted preparation. See independent-render-readiness-measurement.json.

The next unchanged full sixty-case arm is native-margin12, with its earlier
independent feasibility evidence retained. It keeps MTP-2 and the original
grader, and adds no separate judgment generations.

### Prospective fixed fallback-composition bound, before native60 completion

One remaining grade-free possibility is to change only bounded-delimiter's
existing fallback request: keep its exact first attempt, routing, budget128,
512 completion cap and public risk checks, but use the fixed margin12/min64
native settings on the original-request fallback. This is not a new per-case
router and uses no references or private assertions. No controller is edited
or run during the active source freeze.

After native60 finishes, first compute only an offline reachability projection
from its actual raw completions. The existing nine fallback cases are fixed by
the earlier policy's observable outputs. Unchanged nonfallback generation is
14,044; their nine first attempts add 4,608. The projected fallback completions
must therefore total at most 5,810 to meet the integer half-budget of 24,462.
If the fixed composition exceeds that bound or loses an original baseline-
correct task, stop without another model run. Do not synthesize runtime savings
by adding historical request times. A favorable projection would still require
a fresh independent end-to-end gate with actual fallback coverage before any
new full60, and would not itself be a measured combined-policy result.

### Final code-reuse upper bound preregistration, 16:58 UTC

Astra clarifies that earlier syntax-exit bounds did not completely include
saving the final answer by returning a code block already present in reasoning.
Before considering another inference, compute a deliberately generous bound
using only saved fresh-baseline traces: apply the unchanged public code
contract/detector, then pretend every generated token of each matching task
could be removed for free, including the prefix needed to reach that block.
This overestimates savings and uses no grades to select affected tasks. If even
that whole-task upper bound is below 50% of all actual baseline completion
tokens, this particular detector-triggered strategy cannot meet the goal in
this cohort. No retokenized offset is presented as an actual API count. No
claim about all conceivable code detectors or changed model prompts follows.

### Native margin12 full60 completed, 16:56 UTC

The unchanged native-margin12/min64 arm completes all sixty tasks after fifteen
excluded warmups: 56 correct, 59 normal, 45,387 actual generated tokens and
1,035.659357 task seconds. Baseline is 56/60, 59 normal, 48,925 generated and
935.879934 seconds. Generation decreases 7.231475%; time increases 10.661562%.
There are zero paired losses or wins. Full invocation remains within twenty
minutes, every cost is known and frozen sources remain unchanged. Native server
decode totals 1,009.077304 seconds versus baseline914.272314; fewer generated
tokens alone did not improve this measured runtime. Sequential runs do not
isolate the cause of changed per-token speed. No post-result margin tuning.
Artifact: results/strategic-20261112/latency-repeat60-native-margin12.

### Fixed fallback projection rejected, 17:00 UTC

The nine fixed native fallbacks total16,905 generated tokens, exceeding the
necessary5,810 bound. Together with14,044 unchanged nonfallback tokens and
4,608 initial fallback attempts, the offline projection is35,557 tokens,
a27.323454% saving versus48,925. All original fallback requests match their
native arm after removing only the two native controls. This is not a measured
combined-policy run and has no synthetic timing claim. The preregistered
necessary gate fails; no new inference or quality-based exception follows.
See fixed-fallback-composition-bound.json.

### Code-reuse whole-task upper bound rejected, 17:00 UTC

The unchanged public contract/detector finds a complete syntactic Python
candidate in13 saved baseline tasks. All actual completion tokens of those
entire tasks sum12,282, only25.103730% of48,925. Removing every affected task's
entire generation for free is more generous than removing only the suffix
and final answer after detecting a block. Even that impossible free-prefix
case cannot reach50%, so this particular detector-triggered method is closed
without inference. No code block is treated as semantically correct and no
grades selected affected tasks. Other detectors/prompts are outside this bound.
See code-reuse-whole-task-bound.json. Astra specifically reviewed this scope;
the earlier7.716% historical P+C tail bound alone did not cover final answers.

### Evidence and future logging, after all full runs

The saved-evidence audit checks all four complete fresh-runtime arms: identical
case/warmup plans, original requests and grader sources, runtime/image/model
identities, every indexed checksum, actual usage arithmetic, row/report totals,
saved grading decisions and per-call pre/post idle evidence. It never regrades
or modifies reports and excludes incomplete arms. See
fresh-latency-evidence-audit.json and tests/audit-latency-repeats.py. The summary
retains incomplete status and unknown costs explicitly rather than ranking them.

Only after the final benchmark completed, future harness logging gains explicit
known generated and prompt totals including warmups and partial returned calls;
the legacy P+C field remains unchanged. Direct-attempt groups also expose
completion tokens. Idle, log capture and source verification now finalize
independently: an idle failure still invalidates the run but no longer prevents
retaining server logs or checking frozen sources. Historical raw reports are
not rewritten. Controller protocol tests verify no-thinking judges, exact
all-call completion summation, GPU slot placement, and natural-end finalization
without an extra reasoning chunk. This is logging/protocol validation, not
evidence of improved inference quality.

Astra final review strengthens the saved-evidence audit: require index coverage
for every consumed input, recompute correctness/normal/case aggregates from
rows, and compare selected visible answers and normal-completion status to
saved raw responses. All four complete arms still pass. The audit proves
identity, accounting and saved-grade preservation, not a full replay of every
inner controller parameter. Historical Top10 order remains based on its
original P+C criterion; displayed completion columns do not imply reranking.
Future direct-Yes counts now derive from returned raw direct judges even if
subsequent finalization fails, with an explicit completed-task denominator.
No historic report or earlier success count is rewritten.

### Final native-integration prerequisite review, 17:11 UTC

No new efficacy run is declared. ReBalance requires independently calibrated
confidence/history-dependent activation steering; CATS requires category-specific
representations and layer intervention. Their author code targets Transformers,
not the pinned Prism MTP path. Neither an existing constant direction nor a
new wording prompt reproduces those interventions. Sources:
[ReBalance](https://github.com/yu-lin-li/ReBalance),
[CATS](https://github.com/Zmfei/CATS).

[DoubtLess](https://github.com/leoluolol/DoubtLess) contrasts brief and verbose
small-model logits at each thinking step and requires shared token-to-ID
mappings. Its two helper contexts add computation even without independent
helper generation. The published vLLM path is not a drop-in Prism implementation.
Before any download of helper weights or inference, compare the exact thinking
boundary token IDs of the running Bonsai tokenizer with pinned Qwen3-0.6B
metadata. One mismatch suffices to reject that particular off-the-shelf pair;
matching a few IDs cannot prove complete compatibility. Save raw metadata,
requests/responses and hashes. No benchmark tasks, labels, generation, fitting,
threshold changes or claimed speed/quality result are involved.

Astra separately reviewed all three mechanisms and recommends this static
prerequisite check rather than an API-only approximation. Earlier constant-vector
and teacher-geometry failures do not disprove these distinct native methods.

### Published helper pair rejected; adjacent family check declared

The running Bonsai tokenizer maps `<think>`/`</think>` to248068/248069;
pinned Qwen3-0.6B maps them to151667/151668. Chat boundary IDs also differ.
The published example pair therefore cannot be directly substituted. This
static check generates zero tokens and downloads no helper weights. See
contrast-tokenizer-prerequisite.json; it does not reject all possible helpers.

The official Qwen3.5-0.8B configuration declares a248,320 vocabulary and hybrid
attention. Next inspect its pinned tokenizer metadata and compare every encoded
vocabulary token and BPE merge against the local GGUF tokenizer, without loading
weight tensors. Equal boundary IDs alone are insufficient. Any successful
mapping check remains only a prerequisite: hybrid recurrent-state handling,
two helper caches, native logits composition and MTP verification/rollback
remain unimplemented and cannot be inferred from tokenizer compatibility.
[Official configuration](https://huggingface.co/Qwen/Qwen3.5-0.8B/blob/main/config.json).

### Adjacent helper mapping result, 17:13 UTC

The pinned Qwen3.5-0.8B tokenizer defines248,070 tokens: every one has the
same ID/string in the local248,320-token GGUF vocabulary. All247,587 BPE
merges and their order match. Bonsai has250 additional audio/padding entries
not defined in the helper tokenizer JSON, so complete mapping equivalence is
not established. This is a substantially nearer candidate than Qwen3-0.6B,
not a blanket rejection of helper steering. Its output configuration already
has248,320 logits; handling unnamed entries, pretokenization and special-token
policies still requires explicit equivalence checks. The helper has hybrid
linear/full attention, adding recurrent-state synchronization to the native
integration. No helper weights were downloaded or loaded, no tokens generated,
and no timing or quality claim follows. See adjacent-tokenizer-prerequisite.json.

A future native contract must keep all helper/main state on CUDA0, verify
alpha-zero equivalence to the original target, apply the corrected target distribution during
MTP proposal verification, preserve native closing/EOS logits, and keep both
persistent helper contexts synchronized to the accepted prefix, rolling back
rejected proposals. First measure two forced-forward helper contexts
against target decode time and memory on independent prompts; fewer tokens
alone do not establish end-to-end savings. No production switch is enabled.

### Final deployment-shape confirmation declared, 17:16 UTC

The restored operational server has one slot and exactly32,000 context tokens;
the fresh four-arm judge-compatible cohort used two aligned16,128-token slots.
Resolve this deployment-shape difference with one final matched pair on the
restored container: unchanged baseline, then unchanged bounded-delimiter128.
Retain the same fifteen excluded warmups and all sixty tasks in each invocation,
medium effort,8192 outer cap, exact original graders and all actual generation
costs. Each invocation remains at most twenty minutes; start no other inference.
No threshold, prompt, sampler, routing, controller or fixture changes and no
holdout/full-original benchmark access. Freeze all tool/import code until both
runs stop. This is confirmation and timing replication, not a new candidate or
proof of0.5-point population noninferiority. Reject any unknown/incomplete arm
from full-suite comparisons. Keep these times separate from the two-slot cohort.

Astra final review distinguishes corrected target verification from persistent
state commitment in the proposed helper integration: applying a correction
only after acceptance would be too late. The corrected target distribution
must participate in verification; committed auxiliary state follows only the
accepted prefix. Saved static checks retain their exact analysis scripts in
supplementary tokenizer-analysis-provenance.json without modifying the original
evidence indices.

### Final regression validation before deployment confirmation

The complete `./tests/run-regressions.sh` finishes with exit0 after the logging
and audit changes:61 unittest groups contain294 cases; shell/version/download/
packaging fixtures also pass and are not included in that count. Retain the
log checksum and entry-point checksum in final-regression-validation.json.
An earlier sandbox-only invocation failed to open a local fixture listener;
the authorized outside-sandbox complete rerun passes. These are regression
fixtures, not additional inference or quality measurements.

### Original-benchmark acceptance contract, future work only

Freeze the candidate, exact sampler/runtime identity, benchmark revisions,
original grading procedures, aggregate weighting and a paired noninferiority
analysis before opening the independent evaluation. Keep per-family results,
actual all-call completion tokens and warmed task times; retain caps/errors as
failures and unknown-cost runs as incomplete. Full original benchmarks are not
started before this deadline and remain separate from repeated development.

Even under an ideal independent identical-distribution assumption, zero losses
on60 tasks has a one-sided95% binomial upper loss bound of4.87%, far above0.5%.
With zero losses, at least598 independent observations would be needed for
that simple bound to fall below0.5%. This is only an explanatory loss-probability
bound, not the full paired accuracy-difference analysis; repeated selection on
this development suite also invalidates treating it as untouched independent
confirmation. Aggregate wins cannot erase the need to report paired losses.

### Descriptive subgroup accounting declared, 17:23 UTC

Using only the already completed and audited two-slot baseline/bounded pair,
aggregate actual completion tokens and task time by the frozen difficulty
strata and benchmark families. Also separate bounded requests that used one
call from those that used multiple calls. This is descriptive accounting,
not a new policy, quality gate, learned router or task selection. Preserve all
sixty tasks and report subgroup paired losses/wins. No new model requests or
changes to running source files are involved.

The descriptive result preserves20/20/20: generated savings are22.84%,18.71%
and23.40% for easy/medium/hard respectively; paired losses are zero in each.
By family, HumanEval saves38.54% and ARC38.89%, while MATH500 increases1.41%,
BBH is unchanged, and GSM8K saves11.70%. These are small, selected development
subgroups, not reliable family-specific deployment guarantees.

The51 one-call cases use14,044 versus29,534 generated tokens (52.45% less),
whereas the nine two-call cases use23,999 versus19,391 (23.76% more). The
second-call subgroup is defined after execution, not an available cost-free
router signal. Dropping or reporting only the51 favorable cases would falsify
the full-suite comparison. Their cost contrast identifies fallback overhead as
a remaining bottleneck, but the already tested fallback-avoidance interventions
lose quality and the fixed native fallback composition fails the50% bound.
No additional routing or threshold is introduced. Retain the checksum-bound
input reports in descriptive-subgroup-accounting.json.

### Cap semantics clarification from saved requests

The baseline request cap is8192. Historical bounded-delimiter uses an initial
512-token call and, when required, the unchanged8192-cap baseline replay;
its theoretical all-call ceiling is8704, not a strict8192 aggregate ceiling.
The audited two-slot bounded run's actual maximum is6475 generated tokens
on one task, so none exceeds8192 in that completed measurement. The separate
three-path judge controller explicitly enforces8192 across all calls including
judges and finalization. Preserve these distinct protocol semantics and all
costs; do not change the currently running policy to conceal the distinction.

The future full-benchmark report must also identify the development tasks
already used here wherever they occur in an original benchmark. Running the
original full task lists preserves the standard aggregate, but that aggregate
is not entirely untouched selection evidence. Report the development overlap,
the previously unseen remainder and the independent holdout separately; do
not silently remove tasks from a standard benchmark or call its repeated
selection subset independent confirmation.

### Restored one-slot baseline completed, 17:33 UTC

All60 measured tasks complete after15 excluded warmups:56 correct,59 normal,
48,925 completion tokens,6,856 prompt tokens, zero reported prompt cache hits,
941.222187830048 measured task seconds. Actual generated tokens and saved
quality outcomes match the earlier two-slot baseline; timing is newly measured
and belongs only to this original one-slot32000 cohort. Source hashes are
unchanged and no costs are unknown. The invocation meets its twenty-minute
limit. The sequential unchanged bounded-delimiter arm has started; reserve
any paired saving/quality conclusion until it completes and both evidence
indices pass the saved-evidence audit.

### Astra review: concrete future helper integration contract

The existing chat API cannot supply synchronized full helper logits or atomic
three-model rollback. A native implementation would keep two persistent helper
contexts, with brief/verbose instructions and the same accepted main-path
tokens. Shared helper weights and all main/helper KV and recurrent states must
remain onCUDA0. During thinking only, compose target logits with the fixed
helper contrast and preserve the native thinking-close and every EOS logit;
match the reference implementation's candidate filtering and sampler order.

For MTP verification, each target position sees helper distributions conditioned
on exactly that position's preceding generated prefix. Verify using the
corrected target distribution. After partial block acceptance, rewind main and
both helper states, remove rejected tokens and their phase effects, then commit
replacement/bonus tokens exactly once. Different helper instruction lengths
require synchronization by common generated-token index, not absolute position.
The hardest new requirement is hybrid recurrent-state rollback across all
three contexts, not merely tokenizer matching.

Before efficacy: alpha-zero exact target token/answer/usage equivalence;
independent zero/partial/full proposal-acceptance, closing/EOS, Unicode and
consecutive-request tests; helper logits after rollback must match clean full
prefix replay. Then measure actualCUDA0 residency, peakVRAM and both helper
forward costs on independent prompts. Stop on memory or time failure. Helper
forced-forward work is a real runtime cost, not fabricated generated response
tokens. No weights were downloaded and no native integration or efficacy
result is claimed today. This plan preservesMTP2 and uses no benchmark labels.

### Additional bounded-policy replay audit declared

After the active pair finishes, reconstruct every bounded-delimiter decision
from the saved outer request and raw ordered API responses, including excluded
warmups. Reapply only the recorded transport slot placement, compare each
reconstructed request with the saved raw request, consume every attempt exactly
once and require the aggregate response to match exactly. This supplements
index/accounting/grade-preservation auditing with host-controller replay; it
neither regrades answers nor claims to replay internal model logits. Do not
change any active tool/import source during the running pair.

### Restored one-slot bounded confirmation completed and audited, 17:46 UTC

The unchanged candidate completes all 60 measured tasks after 15 excluded
warmups: 57 correct, 60 normal, 38,043 actual completion tokens, 8,379 prompt
tokens, 1,487 cache hits (17.75% weighted), 654.809078478109 task seconds.
The matched restored one-slot baseline is 56/60, 48,925 completion tokens and
941.222187830048 seconds. Savings: 22.24220746% generated tokens and
30.42991475% measured task time. Zero paired losses, one win (HumanEval/39).
Both invocations finish within twenty minutes, with unchanged recorded sources
and no unknown costs. Token counts and decisions reproduce the two-slot pair;
these newly measured timings belong only to the original one-slot32000 cohort.
Sequential warmed measurements remain descriptive rather than randomized
repeated timing estimates.

The final identity/index/cost audit checks all 722 baseline and 774 candidate
indexed files, raw usage sums, unchanged original grader/fixture hashes,
selected answers and saved quality aggregates. A separate exact host-policy
replay reconstructs all 75 rows / 85 calls in each bounded cohort, including
warmups, with no new inference or regrading. The generalized audit also reruns
the earlier four-arm cohort and reproduces its previous audit output exactly.
See deployment-latency-summary.json, deployment-evidence-audit.json and
bounded-policy-replay-audit.json. The 50% generated-token target remains unmet;
no production default is changed and no population half-point quality claim
is made. Holdout and full original benchmark runs remain future work.

### Final validation and disposition

The final development server is healthy and idle, verified through the API and
actual Podman identity: one GPU slot, exactly 32,000 context tokens, the original
controls container still running. The temporary two-slot container remains
stopped. No extra inference is issued for this check. Bind the retained health,
slots, properties and container identity in final-runtime-state.json.

After both benchmark arms stop, the audit gains an explicit cohort-prefix
option and the supplementary bounded-policy replay becomes a reusable offline
script. Both cohort audits and both complete bounded replays pass. Final static
validation parses 54 changed/new Python sources and 62 JSON inputs, checks the
regression shell syntax and passes git diff --check. The previously completed
full regression run contains 294 unittest cases plus shell fixtures; it is
separate from these final offline audit invocations. Documentation is rebuilt
through tools/build-docs.mjs. No base weights are trained or changed, no MTP or
DFlash search is performed, and original benchmark graders remain unchanged.

The final measured result is a development candidate, not the requested joint
50% generation / 0.5-point quality guarantee. Preserve the complete positive
and negative evidence, freeze this candidate for any future independent/full
benchmark comparison, and leave production defaults unchanged. Dynamic native
steering and state-correct helper-logit contrast remain concrete future work,
with no claimed efficacy or ready-to-enable implementation.

### Final metadata-only continuation: text tokenization probe declared

The optimization benchmark batch is closed, but use the remaining deadline
window to test the next helper prerequisite on freshly authored text strings.
Load only the already pinned Qwen3.5-0.8B tokenizer JSON with a temporary,
version-pinned tokenizers0.22.2 wheel under /tmp; no global installation, model
weights or training. Compare exact ID sequences with the idle Bonsai /tokenize
endpoint, explicitly disabling automatic added boundaries and enabling special
-token parsing. Include ordinary multilingual/code/whitespace inputs, common
chat/thinking markers, and explicitly separate extra audio/padding markers.
Record every string, request, response, mismatch and tokenizer provenance.
This finite diagnostic cannot prove complete equivalence or optimization
quality/speed. No completion/generation requests or benchmark fixtures are used.
Package source: https://pypi.org/project/tokenizers/0.22.2/.

### Final text-tokenization result, 17:53 UTC

The preregistered diagnostic matches 21/22 ordinary strings, 6/6 common
thinking/chat/vision-marker strings and 0/3 explicitly separate extra audio
markers. The ordinary mismatch contains decomposed combining-accent text:
`café café naïve Straße`. Matching vocabulary IDs and merge lists therefore
do not guarantee matching text tokenization. The exact cause, such as
pretokenization versus normalization, is not established. All raw requests,
responses, fixtures and the exact analysis source are checksum-indexed in
helper-text-tokenization.json. No weights, training or completion calls occur.

Astra's review agrees that independently re-tokenizing a shared text prefix
cannot be assumed equivalent. This does not reject all helper contrast:
a native implementation could feed the exact accepted main token IDs directly
into the helper, with helper-specific instruction prefixes kept separate.
Unknown extra IDs remain a distinct requirement. First check whether the two
ordinary mismatch ID sequences decode to the same original UTF-8 bytes, without
normalizing input or changing the tokenizer; this is only a diagnostic and
cannot establish equivalent helper states or predictions.

### Supplementary decoding result, 17:54 UTC

The helper's own IDs decode to NFC-composed `café café naïve Straße`, while
Bonsai's IDs decoded through the same shared vocabulary preserve the original
`café café naïve Straße` bytes. Thus the discrepancy is not merely an
alternative segmentation of identical bytes. The retained helper tokenizer
JSON explicitly declares an NFC normalizer. The observed Bonsai path preserves
the decomposed form in this probe. This explains a concrete compatibility
limit without establishing all other tokenizer behavior.

Direct accepted-ID feeding remains an integration hypothesis: it avoids
independent helper text normalization, but exposes the helper to a token
sequence different from its usual encoder output. Its prediction quality and
all extra-token/state contracts still need testing. Do not normalize Bonsai
inputs, alter benchmark fixtures, infer efficacy or load helper weights from
this result. Retain helper-token-decoding.json and the original31-string
probe. Zero generated tokens and zero new benchmark tasks in both checks.

The metadata-only continuation ends before the user cutoff. Optimization
rankings and measured baseline/candidate numbers are unchanged; this new
finding is a future-integration prerequisite, not a successful optimization.

Astra confirms the normalization interpretation after reviewing the decode
result. Both supplementary evidence indices pass checksum verification. The
combined final source set parses 54 Python files and 64 JSON files; the earlier
62-JSON count describes the benchmark-batch checkpoint before these two
metadata-only additions. The temporary package remains under /tmp, with no
binaries, model weights or local raw results added to Git.


## Follow-up: beat bounded-delimiter128 (2026-11-12)

The user explicitly authorizes implementation and complete testing of the new fallback-only margin, sparse-check and exact-state continuation variants. This supersedes the earlier batch cutoff. The immediate reference is 57/60, 38,043 completion tokens and 654.809 seconds from the previous single-slot cohort. The 50% target no longer rejects incremental improvements. The fixed prospective plan is data/research/strategic-20261112-followup/plan.json. Original graders and all sixty tasks remain unchanged. Three fallback controller tests and the 12 benchmark plus two room regression tests pass before inference. Per-attempt nonstreaming HTTP timing is now retained; TTFT stays null because it is unobserved. Native sparse checks and exact continuation require separate correctness gates before efficacy runs.

### Preliminary baseline diagnostic: timed out, excluded

The first new invocation used the older generic runner with cache_prompt=False and a180-second request timeout while the native backend build was in progress. It retained21 rows (15excluded warmups, five measured known-cost returns and one timed-out measured attempt). The issued final request has no returned API response; completion cost is unknown and must not be reconstructed from server logs. The run is incomplete and unranked. The five returned measured completion counts exactly match the earlier original baseline. No whole-sixty savings or accuracy is claimed. Before final measurements, wait for idle and end of build, then run a fresh same-image cohort with cache_prompt=True and the previous canonical240-second task ceiling. Both baseline policies are remeasured. Raw evidence: results/strategic-20261112-followup/baseline. The fixed plan records this change before new inference.

### Native build and regression gate

The sparse-check and observational live-checkpoint native build succeeds, including real-vocabulary accepted-token cadence, prefill exclusion, clone/copy/MTP replay and Unicode boundary tests. The first attempts failed in sandbox DNS resolution and then at stale patch provenance; both logs are retained and neither ran efficacy inference. The final verified runtime inventory is 9de78deeb724f99b8eefbfbb3f1017b76db5a0e8c861705431b67fbe54ade094 and the immutable image is sha256:011a682412ffa20e58ed4c185d62e41bc1d66b2f35b1b1059561f93f89bbf4d8. image_build.sh completed; the last-build receipt is copied under results/strategic-20261112-followup/build-receipt.json. The full offline regression script passes after adding the new fallback/accounting/statistics tests. Production feature defaults remain disabled; no image was pushed. New experimental container bonsai-reasoning-followup-dev replaces only the old stopped development listener. Before efficacy, run the independent native API equivalence gate.

### Independent native API gate: passed

All26 independent returned calls have known actual usage (6286 generated tokens total) and zero unknown cost. Four separately authored Unicode/code/literal/arithmetic cases each pass baseline/default/nofire0/nofire64/nofire128/checkpoint16 exact generated-ID, reasoning, visible-answer and usage equivalence, with full ID-list coverage. Slot parameters confirm the sparse interval is honored. Checkpoint partition counters reconcile exactly. Two separately authored urn-problem calls exercise active interval64/128 request parsing and normal phase termination; emitted end tags do not distinguish natural from forced exits, so no intervention-frequency claim is made. Native accepted-token pacing/rollback is covered by the vocabulary tests. Raw evidence: results/strategic-20261112-followup/native-probe. This is a protocol gate, not benchmark efficiency or independently established quality. The final full-sixty cohort can now start on the same new image with build/test work finished.

### Analysis review before candidate results

Astra reviewed the measurement plan. Cross-run outer request controls and original messages must match in addition to runtime identity. The 240-second timeout applies per API request, not per two-attempt task. Conditional reverse-order confirmation requires the same selected candidate to repeat lower generated cost and task time, at least 57 correct, and zero paired losses against the repeated reference; otherwise evidence is mixed or unconfirmed, with no replacement-winner search. Historical/new runtime timings remain descriptive. A hypothetical zero-loss IID upper bound is not a confirmatory bound on reused development data or proof of 0.5-point noninferiority.

### Completed follow-up arm: baseline

{
  "arm": "baseline",
  "at": "2026-11-12T18:53:56.186505+00:00",
  "exit_code": 1,
  "full60": true,
  "correct": 56,
  "completion_tokens": 48925,
  "seconds": 877.0059446570813
}

All60 frozen tasks retained with known all-attempt costs; excluded warmups and checksummed original grader evidence remain in results/strategic-20261112-followup/final-baseline. These are development measurements; no independent quality guarantee. The entire comparison and paired uncertainty are generated after all arms.

### Completed follow-up arm: bounded-delimiter

{
  "arm": "bounded-delimiter",
  "at": "2026-11-12T19:06:18.172366+00:00",
  "exit_code": 1,
  "full60": true,
  "correct": 57,
  "completion_tokens": 38043,
  "seconds": 658.0401465619798
}

All60 frozen tasks retained with known all-attempt costs; excluded warmups and checksummed original grader evidence remain in results/strategic-20261112-followup/final-bounded-delimiter. These are development measurements; no independent quality guarantee. The entire comparison and paired uncertainty are generated after all arms.

### Post-run audit cache-flag defect discovered

The completed bounded reference retained all 60 measured rows and original graded responses, but the runner's final acceptance audit exited with `Request policy mismatch`: its expected-request construction still hardcodes `cache_prompt=False`, whereas the preregistered final cohort explicitly uses and records `cache_prompt=True`. Independent checksum/controller replay comparison loads all rows and costs. Do not change benchmark source during active inference or modify saved reports/statuses. After the frozen cohort, fix the audit to validate the recorded Boolean cache setting, add a regression test, and re-audit the immutable completed evidence. Baseline remains a fully costed failed-inference screen because one response hits its cap, distinct from this audit defect.

### Completed follow-up arm: bounded-fallback-margin12

{
  "arm": "bounded-fallback-margin12",
  "at": "2026-11-12T19:18:00.136803+00:00",
  "exit_code": 1,
  "full60": true,
  "correct": 57,
  "completion_tokens": 35557,
  "seconds": 616.0841798619658
}

All60 frozen tasks retained with known all-attempt costs; excluded warmups and checksummed original grader evidence remain in results/strategic-20261112-followup/final-bounded-fallback-margin12. These are development measurements; no independent quality guarantee. The entire comparison and paired uncertainty are generated after all arms.

### Completed follow-up arm: bounded-fallback-margin12-64

{
  "arm": "bounded-fallback-margin12-64",
  "at": "2026-11-12T19:29:40.353018+00:00",
  "exit_code": 1,
  "full60": true,
  "correct": 57,
  "completion_tokens": 35733,
  "seconds": 615.2077030709479
}

All60 frozen tasks retained with known all-attempt costs; excluded warmups and checksummed original grader evidence remain in results/strategic-20261112-followup/final-bounded-fallback-margin12-64. These are development measurements; no independent quality guarantee. The entire comparison and paired uncertainty are generated after all arms.

### Completed follow-up arm: bounded-fallback-margin12-128

{
  "arm": "bounded-fallback-margin12-128",
  "at": "2026-11-12T19:41:36.981287+00:00",
  "exit_code": 1,
  "full60": true,
  "correct": 57,
  "completion_tokens": 35358,
  "seconds": 633.2675290311163
}

All60 frozen tasks retained with known all-attempt costs; excluded warmups and checksummed original grader evidence remain in results/strategic-20261112-followup/final-bounded-fallback-margin12-128. These are development measurements; no independent quality guarantee. The entire comparison and paired uncertainty are generated after all arms.

### Completed follow-up arm: bounded-live-continuation

{
  "arm": "bounded-live-continuation",
  "at": "2026-11-12T19:51:00.896130+00:00",
  "exit_code": 1,
  "full60": true,
  "correct": 54,
  "completion_tokens": 25202,
  "seconds": 480.3165197960334
}

All60 frozen tasks retained with known all-attempt costs; excluded warmups and checksummed original grader evidence remain in results/strategic-20261112-followup/final-bounded-live-continuation. These are development measurements; no independent quality guarantee. The entire comparison and paired uncertainty are generated after all arms.

### Cache audit correction and confirmation selection

The audit now validates the recorded Boolean cache setting instead of hardcoding false, and rejects mismatched/non-Boolean values. Original prompt matching was strengthened in the failed-screen comparer. All five normally completed runs pass the corrected audit on unchanged checksum-bound evidence; the baseline remains a full60 known-cost failed-inference screen with one capped response. Selection by the frozen lowest-time rule chooses bounded-fallback-margin12-64; the 0.88-second first-cohort lead over dense margin is not treated as a reliable ranking. Repeat the selected arm and then bounded, without replacing the selection after results.

### Astra review of the complete six-arm cohort

All three fallback policies preserve the first trajectory and reduce work in the nine fallback calls; zero observed paired quality losses does not prove population equivalence. Interval64 was selected by the frozen time rule, but its 0.876-second lead over dense margin is only 0.14%, with 176 more generated tokens. Interval128 has 51 unchanged nonfallback tasks totaling 14,044 identical tokens, but their timing drifts from 252.61 seconds in bounded to 264.50 seconds; sequential noise can change cadence ranking. The reverse repeat tests selected64 versus bounded only. Live continuation has three coding losses despite normal returns and valid native state preservation; there is no evidence of state corruption. Bootstrap quality intervals [0,0] reflect observed concordance, not a population guarantee. Preserve the corrective value of original fallback; do not derive task-specific routing from these development failures.

### Confirmation run: bounded-fallback-margin12-64

{
  "arm": "bounded-fallback-margin12-64",
  "at": "2026-11-12T20:04:46.580117+00:00",
  "correct": 57,
  "completion_tokens": 35733,
  "seconds": 614.5630199199659,
  "index_sha256": "fd3e5c0fa8b600923749290dcf55359eff8881be0dab40616c2f1a4e2da850d8"
}

Full60 retained with excluded warmups and strict acceptance audit. This is reused development evidence, not an independent quality sample.

### Timeout interpretation correction from final source review

The earlier analysis review incorrectly called the 240-second limit per API attempt. The actual runner sets one request_deadline before the controller starts and passes its remaining time into every call, so all attempts for a task share the 240-second limit. No implementation or raw measurement changed. The report is corrected to the actual shared task generation deadline. Primary task seconds stop after generation/controller work and exclude grading, retokenization diagnostics and excluded warmups; per-call HTTP timing is retained separately.

### Confirmation run: bounded-delimiter

{
  "arm": "bounded-delimiter",
  "at": "2026-11-12T20:17:03.339943+00:00",
  "correct": 57,
  "completion_tokens": 38043,
  "seconds": 651.6875516567961,
  "index_sha256": "a17f2e0043c58535b1fa9155d58743a0613713f32400ceae029c473ade4cd72c"
}

Full60 retained with excluded warmups and strict acceptance audit. This is reused development evidence, not an independent quality sample.

### Final follow-up conclusion

The fixed interval64 selection repeats 57/60 and exactly 35,733 generated tokens, taking 614.563 seconds versus the reverse-order repeated bounded reference at 57/60, 38,043 tokens and 651.688 seconds. This repeats 6.07% generation and 5.70% task-time savings with zero paired losses. The first-cohort reductions were 6.07% and 6.51%. Dense margin12 and interval128 also preserve all bounded-correct tasks; interval128 has the fewest first-cohort generated tokens (35,358) but is not established fastest. Live continuation loses HE130/136/59 and is rejected. The immediate bounded-reference development goal is achieved; the original 50% target and population 0.5-point tolerance remain unproved. No production default change, full-original benchmark or independent holdout claim. All eight full60 measured runs remain checksum-bound; every normally completed run passes the corrected acceptance audit. See docs/research/reasoning-followup-20261112.md and the complete/confirmation statistics.

### Final validation

All eight complete 60-task evidence sets pass checksum, original-prompt/control, frozen-grader and all-attempt-cost replay checks. Seven normally completed configurations pass the strict acceptance audit; the original capped baseline remains an identified failed-inference screen. Final targeted regression suites pass 28 tests (12 benchmark/audit, 4 fallback, 7 statistics, 5 comparison), after the earlier 303-test broad gate and 26-call native API probe. Documentation is generated with tools/build-docs.mjs. No benchmark source was edited during an active measured run, and no raw evidence was rewritten.

## 2026-11-13 frozen 120-task expansion

The user requested 40 easy, 40 medium and 40 hard original benchmark tasks.
The new fixture retains every previous dev60 task and incorporates the already
frozen holdout60 without changing task prompts, answers, checks or difficulty.
Each tier has 12 HumanEval coding tasks, 12 MATH-500, four GSM8K, eight BBH and
four ARC tasks. Fifteen unchanged excluded warmups run separately per arm,
plus the existing controller priming request where applicable. The former
holdout is now development data, not an independent validation set.

The six policies, inference runtime, MTP-2, cache setting, seed, temperature,
128-token controller budget and 8192-token completion cap are unchanged. The
shared per-task request deadline remains 240 seconds; the doubled suite has
a separate 2380-second client deadline and 2390-second outer timeout. The
60-task wrapper retains its original deadline. All generated reasoning and
answer tokens across all attempts count once; prompt tokens remain separate.

Before inference, 26 targeted tests passed (suite expansion 2, harness 12,
comparison 5, statistics 7), along with Bash syntax and Python AST checks.
The server daemon restart interrupted the queue supervisor during excluded
baseline warmups; the owned baseline worker survived, was not restarted, and
a persistent recovery supervisor now waits for its finalized evidence before
continuing. No measured tasks were repeated or dropped.

## 2026-11-13 expanded suite: baseline

Complete checksum-audited development run: 114/120 correct, 118/120 normal completions, 96,443 generated tokens, 1832.082 measured task seconds. Warmups excluded. Raw evidence: `results/strategic-20261113-120/baseline`. The former holdout is now development data; no independent quality claim.

## 2026-11-13 expanded suite: bounded-delimiter

Complete checksum-audited development run: 115/120 correct, 119/120 normal completions, 83,706 generated tokens, 1538.833 measured task seconds. Warmups excluded. Raw evidence: `results/strategic-20261113-120/bounded-delimiter`. The former holdout is now development data; no independent quality claim.

## 2026-11-13 synthetic termination development suite

In response to the added request, authored 60 separate development scenarios:
30 easy and 30 hard, each split into ten proof, ten software and ten philosophy
tasks. No original benchmark items were added to these development probes.
All are explicitly in-sample; authored difficulty remains uncalibrated.
Twenty software cases have private executable assertions; the forty prose
cases require blind substantive review, never keyword acceptance or a normal
finish reason as a quality surrogate. Public-request export omits evaluation
material; anonymous review packets bind final answers to checksums. Six
focused tests pass, including no oracle leakage and no fabricated quality.
No synthetic inference was run concurrently with the original 120-task cohort.
See `docs/research/synthetic-reasoning-60.md` for the cap-stress protocol and
separate quality, cap-hit, recovery, premature-stop and generation-cost metrics.

## 2026-11-13 interim diagnostic: early transition can increase answer cost

Without changing the fixed original120 policies, inspected the first new paired
loss of dense fallback margin12: MATH-500 intermediate_algebra/362. Bounded
uses 512 first-attempt plus 3299 retry tokens (3811 total), correct in 63.608 s.
The margin retry uses 7454 tokens, 7966 aggregate, wrong in 161.398 s. The
retry has only 769 reasoning characters but 13481 visible-answer characters,
versus 4352 reasoning and 1444 visible characters for the ordinary retry.
Character counts are diagnostics, not token estimates. Its native log reports
382 accepted reasoning tokens including prefill. Thus reducing the reasoning
channel alone can transfer work into a longer, worse visible answer. This is
an exploratory single-case diagnosis; the cohort remains unchanged and runs
to completion. Synthetic probes must retain channel-specific costs alongside
all-attempt completion usage, final quality and total latency.

## 2026-11-13 expanded suite: bounded-fallback-margin12

Complete checksum-audited development run: 113/120 correct, 119/120 normal completions, 83,745 generated tokens, 1624.217 measured task seconds. Warmups excluded. Raw evidence: `results/strategic-20261113-120/bounded-fallback-margin12`. The former holdout is now development data; no independent quality claim.

## 2026-11-13 expanded suite: bounded-fallback-margin12-64

Complete checksum-audited development run: 114/120 correct, 119/120 normal completions, 84,548 generated tokens, 1626.903 measured task seconds. Warmups excluded. Raw evidence: `results/strategic-20261113-120/bounded-fallback-margin12-64`. The former holdout is now development data; no independent quality claim.

## 2026-11-13 sparse-check transfer diagnostic

Interval64 completes all 120 declared development tasks with 114 correct,
84,548 generated tokens and 1626.903 task seconds. Compared with bounded,
it loses intermediate_algebra/362 (the same 7966-token aggregate as dense
margin12) and has no wins. It repairs dense margin12's prealgebra/1139 loss
but costs 842 tokens and 88.069 seconds more than bounded over the full suite.
Its previous60 subset repeats 57/60 and 35,733 tokens exactly. The original
60-task savings therefore do not establish transfer to the expanded sample.
No threshold, prompt, task order or grade changed in response.

## 2026-11-13 expanded suite: bounded-fallback-margin12-128

Complete checksum-audited development run: 115/120 correct, 119/120 normal completions, 80,386 generated tokens, 1538.912 measured task seconds. Warmups excluded. Raw evidence: `results/strategic-20261113-120/bounded-fallback-margin12-128`. The former holdout is now development data; no independent quality claim.

## 2026-11-13 interval128: generation saving without measured latency gain

The complete interval128 arm matches bounded's 115/120, with zero paired
losses or wins. It uses 80,386 versus 83,706 generated tokens (3.966% fewer),
but measured task time is 1538.912 versus 1538.833 seconds: effectively equal,
not an observed runtime improvement. It retains the cap failure at HumanEval/132.
For intermediate_algebra/362 its retry uses 3130 tokens (3642 all attempts)
and is correct; dense and interval64 retry use 7454 (7966 total), wrong.
Native accepted-reasoning counters including prefill are 2405 versus 382;
visible answer lengths are 1393 versus 13481 characters. These character
counts diagnose channel spill, not token usage. Cadence can avoid an overly
early transition, but fewer generated tokens alone do not establish lower
latency. Inspect raw server timing, native-check counters and telemetry after
the fixed cohort; no implementation changes or further inference during it.

The per-attempt decomposition prevents an unsupported overhead explanation:
both arms use exactly 37,673 first-attempt tokens across 120 calls. Those
HTTP windows total 715.124 s for bounded and 749.561 s for interval128
(+4.82%). Their 21 retry windows total 823.574 s / 46,033 tokens and
789.237 s / 42,713 tokens respectively (-4.17% retry time). First requests
are the same policy shape; prior cache state, sequential order, thermal or
host load can still differ. The decomposition is diagnostic, not a measured
counterfactual or proof that native checks caused the flat total time.

## 2026-11-13 expanded suite: bounded-live-continuation

Complete checksum-audited development run: 108/120 correct, 120/120 normal completions, 55,169 generated tokens, 1090.383 measured task seconds. Warmups excluded. Raw evidence: `results/strategic-20261113-120/bounded-live-continuation`. The former holdout is now development data; no independent quality claim.

## 2026-11-13 synthetic fixture validation and final cohort audit

All twenty authored reference programs pass the private executable checks in
the existing restricted Python containers. This is fixture/harness validation,
not Bonsai accuracy. Six focused suite tests pass. Miraculix (Astra medium)
reviewed the design: method-neutral proof and position-neutral philosophy
rubrics, two stronger hard proofs and additional software boundary checks
were applied before synthetic inference. Six separate excluded domain/tier
warmups are supplied. No synthetic inference has yet been issued.

All six original120 arms have full declared coverage, unchanged graders and
exact audited all-attempt costs. Strict normally-completed-run audits reject
the five arms containing caps; live passes that audit but scores 108/120.
Integrity/normal completion is not quality acceptance. The live arm saves
34.09% generated tokens versus bounded but has eight paired losses and one
win. It fixes capped HumanEval/132 while introducing other errors and is not
a quality-preserving improvement. Interval128 uses 3.97% fewer tokens than
bounded with no paired correctness changes, but equal total task time. The
50% target and population quality tolerance of 0.5 points remain unestablished.

Tables retain the old matched60 cohort and the new120 cohort, with repeated60
and added60 subsets separately identified. Full bootstrap/McNemar statistics,
attempt timings, cache counters, native/checkpoint diagnostics and GPU
telemetry summaries are retained under data/research/strategic-20261113-120.
The frozen reproduce.py regenerates the nested tables from local raw evidence.
No production runtime or model settings changed.

Post-inference validation passes the full offline regression suite, Python AST
and Bash syntax checks, public-request/warmup export and git diff whitespace
checks. The full log checksum and commands are retained in post-validation.json.
The documentation bundle now includes both new study guides.

## 2026-11-13 synthetic reference experiment preregistration

Following the user-approved plan and Miraculix review, freeze three unchanged
reference policies on all synthetic60 tasks: baseline, bounded-delimiter with
reasoning budget128, then bounded-fallback-margin12-128. Each arm retains six
excluded domain/tier warmups, medium thinking, temperature0, seed4711, cache
enabled and8192 per-attempt completion cap. All cascade attempts are charged;
8192 is not silently relabeled an aggregate task cap. The shared task generation
deadline is240 seconds. Synthetic hard proofs have their own7200-second suite
ceiling; original60/120 benchmark limits remain unchanged. Seven new offline
accounting/evidence tests and four existing fallback tests pass before inference.

A separate identified inference adapter preserves original controllers and
snapshots their sources, public requests, raw attempt returns, usage, timings,
server identity/logs and GPU telemetry. It never grades online or transmits
private evaluation criteria. Normal completion and token caps are execution
outcomes, not substantive quality. Grade software after the inference cohort;
proof/philosophy require two blinded independent reviews before policy selection.
The proposed boundary-grace and optional syntax-reserve mechanisms are not yet
implemented or measured. Frozen protocol: data/research/synthetic-reasoning-20261113/plan.json.

### Reference cohort supervisor recovery

The conversation daemon restarted during excluded baseline warmups. The owned
benchmark worker and timeout survived; only its queue supervisor was lost.
A detached recovery supervisor attaches to that exact worker, checks finalized
evidence, and starts the remaining two predeclared arms only after baseline
audit success. No task, warmup or measured request was repeated or discarded.

### Additional primary-source review during reference inference

Reviewed four recent primary papers without changing any active experiment.
The early-stopping audit (https://arxiv.org/html/2611.00166v1) motivates measuring
post-stop answer leakage and retained justification, not just final labels.
OTBench/STP (https://arxiv.org/html/2610.13570v1) offers an offline retained-prefix
oracle diagnostic; oracle-selected exits must never be presented as deployable
policy results. TRACE (https://arxiv.org/abs/2604.17304) aggregates temporal
consistency/confidence, but its reported quality tolerance is looser than our
0.5-point target and probe costs need full accounting. CRATER
(https://arxiv.org/abs/2611.05860) separates correct/incorrect completion from
unfinished censored responses, useful for later calibrated routing; this small
synthetic development set cannot establish its calibration. These are external
research findings, not measured improvements on this host. Metadata and limited
project-specific paraphrases are retained in literature.json.

### Boundary-grace design review and reference progress (not a completed experiment)

Miraculix found no controller accounting or routing blocker in the temporary
punctuation-grace draft. Its proposed first-attempt settings are native budget256,
minimum0, check interval128 and a large finite end margin. The native interval
counts accepted generated reasoning tokens, whereas the hard budget includes
reasoning prefill. This is approximate token-ending punctuation detection,
not semantic readiness or calibrated DeepConf confidence. Decimal points,
abbreviations, code and punctuation inside a token are known limitations.
Natural earlier closing remains possible. The first completion cap stays512;
the original baseline fallback is unchanged and every returned attempt is charged.
Five temporary offline tests pass for exact requests, all-attempt accounting,
unsafe-return aborts, public-risk fallback and transcript tampering. No candidate
inference has been issued, and these tests demonstrate no efficiency gain.

The unchanged baseline has already produced two8192-token hard-proof caps with
no visible answer, so the synthetic suite does expose the intended unfinished
reasoning failure. These are partial execution diagnostics, not a60-task quality
result. The running reference source snapshots remain unchanged. Final visible
answers will be graded only after the three-arm inference cohort; private
rubrics and executable checks never enter online decisions.

### Offered secondary GPU VM: read-only preflight

The user offered an Ada GPU VM for parallel experiments. SSH and rootless
Podman work, but the offered guest currently exposes no NVIDIA PCI device,
GPU device files, NVIDIA/nouveau kernel module, nvidia-smi or libcuda. No
remote model download, package installation or runtime change was attempted.
GPU provisioning or a corrected host is required before remote inference;
the local frozen cohort continues unchanged. Any later remote comparison must
measure both reference and candidate on that same device with its own warmups
and identity. Do not pool latencies across the Blackwell and Ada hosts.
Local ignored preflight evidence contains no authentication material.

### Synthetic reference experiment1: baseline completed

The unchanged baseline completed all60 measured tasks and six excluded warmups
at2026-11-13T09:51:08Z. The evidence audit passes full coverage, frozen sources,
actual requests, per-attempt costs, checksums and idle runtime boundaries.
Measured totals are120,379 generated tokens and2626.268 task-generation seconds;
58 tasks finish normally and two hard proofs reach8192 with no visible answer.
There are no unknown-cost tasks. These are execution results; isolated software
grading and both blinded prose reviews are still pending, so no60-task quality
score or optimization gain is claimed. Bounded-delimiter128 starts next with
its own six excluded warmups. Checksum-bound summary: baseline-execution.json.

### 2026-11-13: Corrected deployment VM and isolated SM89 build preparation

The user corrected the SSH destination to `codex@mintai` and identified it as a future deployment host. Read-only driver API checks succeeded on an RTX 4070 Ti Super (SM89), with 16,376 MiB total VRAM and 15,923 MiB free, no compute processes, and rootless Podman 6.1.4. A disposable NVIDIA CUDA container also accessed the GPU through CDI. The earlier `pi@mint-box-2024` observation remains a separate, unsuitable host preflight. No credentials are retained. Raw corrected-host preflight is under the ignored synthetic run evidence.

The existing built image and pinned model files are being transferred without altering the local running reference cohort. The user explicitly approved project history transfer after automatic review initially rejected the broader history payload. Miraculix's source review found explicit SM89 support in the newer Prism pin, architecture guards around SM120-specific operations, and architecture-independent reasoning control changes. This is feasibility evidence, not a completed SM89 runtime validation.

An opt-in `ada-reasoning` build profile now uses the newer verified source pin and unchanged mandatory controls patch with `89-real`; the original Ada and Blackwell profiles remain unchanged. Its output has a separate directory and explicit profile provenance, rejects unpatched or cross-profile resumed builds, and is selected for an image only by `--ada-reasoning-source`. Fresh compilation, bound native tests, all-CUDA0 runtime checks and API gates remain required before measured inference. Same-device warmed baseline/candidate comparisons will be reported separately from the Blackwell host.

Deployment scope clarification: both the current WSL host and the SM89 Linux VM are intended deployment systems; other user machines are currently unavailable. Optimization acceptance must preserve each tested runtime contract and use per-device warmed comparisons. Portability to the unavailable machines remains untested. Ancillary model/image transfers occurred during the first bounded synthetic arm; any promising timing conclusion requires the predeclared reverse-order confirmation with these transfers complete.

SM89 tooling review: Miraculix found no blocking patch-selection, architecture-labeling or resume-object reuse issue. Two provenance improvements were applied: a disabled Ada source now has image profile `none`, and the atomic build receipt rejects any profile label inconsistent with its packaged build inventory. The image snapshot fixture checks default Ada, explicit experimental Ada, and disabling a previously selected experiment; it preserves the original runtime directory. Four experimental-profile tests cover exact mandatory patches, cross-profile resume rejection and mislabeled image receipt rejection. These are tooling fixtures, not GPU inference measurements.

The model transfer to mintai completed with both exact pinned SHA256 values verified remotely. The unchanged existing image loaded with the same image ID `011a6824…`. The first VM container is an explicitly excluded stock-backend functional check, not a timing arm; the isolated SM89 controls compilation continues separately. All measured VM runs must wait until build/transfer work and the functional container have finished.

The stock SM89 functional check passed three separate public probes: arithmetic68, exact Unicode49 and Python-source syntax41 generated tokens, each with nonempty reasoning and normal completion (158 excluded generated tokens total). IPv4 localhost, IPv6 localhost and a non-loopback IPv4 host endpoint all returned healthy status. Identified argv retains context32000, CUDA0/all-layer/no-fit settings, MTP2, Flash Attention, q8 caches and CPU vision. The source was parsed but not executed; this is not a coding benchmark score. Raw evidence and index were copied back and every listed checksum verified. The owned functional container was then stopped. The separate newer-source SM89 controls compilation remains in progress; no optimized VM quality or speed outcome exists yet.

### Deployment scope review: WSL and Linux VM are both targets

The user explicitly confirmed both hosts as deployment targets, with additional
machines unavailable here. Miraculix reviewed the comparison plan independently:
require per-device references, functional gates, excluded warmups, paired losses
and reverse-order confirmation. Neither identical model files nor greedy decoding
implies identical generated paths across GPU architectures. Once both identified
cohorts exist, compare unchanged baseline outputs and cap/fallback events across
devices descriptively; this can distinguish changed starting trajectories from
controller effects. Compare accepted token IDs only where actually retained;
otherwise report text identity and actual usage without claiming token identity.
Do not pool host latencies or claim untested-machine portability. Zero observed
losses on synthetic60 does not establish the requested population tolerance of
0.5 percentage points. This review changes no active reference requests, controls,
quality criteria or candidate selection rule.

### Additional primary-source review while references run

[GLOBE](https://arxiv.org/html/2610.25970v1) suggests separating early
answer-readiness trials from later trajectory stagnation. Its headline token
metric excludes discarded trials; importing that percentage would violate our
all-generated accounting. The extra encoder and continuation machinery also
need measured overhead. [Confidence Leaps](https://aclanthology.org/2026.eacl-short.43.pdf)
uses multiple-choice answer distributions, accuracy-selected thresholds and
triggered-subset savings, so it does not directly solve open generation here.
Miraculix is reviewing a possible shadow diagnostic; the registered boundary
candidate and active references remain unchanged. See literature-followup.json.

### SM89 native controls build and CUDA operation gate completed

The isolated `ada-reasoning` runtime finished fresh compilation on mintai at
2026-11-13T10:34:56Z. Its native vocabulary, phase, margin, clone/copy/replay,
12 reasoning-budget cases and UTF-8 checks pass. A separate disposable CUDA0
operation invocation passes all257 selected PTQ1_0 MUL_MAT/MUL_MAT_ID cases,
including odd dimensions and Bonsai-sized shapes. CPU was explicitly skipped.
Exact source, mandatory patch, compiler and architecture provenance remain in
build.json; native-validation.json binds the copied build/operation evidence.
This is functional native evidence, not an inference quality or speed result.

The build unexpectedly attempts a pinned UI asset and then successfully downloads
the latest UI fallback. Its UI assets are therefore not fully pinned; do not
claim bitwise reproducibility. Native source and controls provenance are retained.
The project image-build script now builds the explicitly selected experiment;
API validation is still pending. No local reference inference source changed.

### Synthetic reference experiment2: bounded-delimiter completed, higher total cost

All60 measured tasks and six excluded warmups completed and passed the evidence
audit at2026-11-13T10:41Z. Bounded-delimiter128 uses122,844 generated tokens and
2852.768 task-wall seconds, versus120,379 and2626.268 for the unchanged reference:
2.05% more generated tokens and8.62% more time. Timing has the documented ancillary
transfer confound; the returned token accounting is unaffected. Both arms have58
normal finishes and two terminal caps; these are not accuracy scores. Software
execution and the two blinded prose reviews remain pending. The third frozen
reference arm now runs with its own excluded warmups.

There are38 multi-attempt tasks,37 with a first cap. Retried first attempts cost
19,368 tokens and their fallbacks96,684. Every hard proof and every hard philosophy
first attempt caps. Software has lower generated totals, while proof and philosophy
have higher totals; no quality conclusion follows. This diagnoses a possible
visible-answer headroom problem in the512-token first completion, rather than
establishing that all extra reasoning is necessary. The historical room1024 coding
losses still prohibit assuming that simply widening the first cap is safe.
See bounded-delimiter-execution.json, bounded-fallback-costs.json and the grade-free
bounded-cap-phase-diagnostic.json. No active request, grading rule or registered
boundary-grace candidate was changed after this observation.

All37 first caps already contain visible answer text. This establishes that output
had begun; no exact channel token boundary is reconstructed. Miraculix points out
that the historical room1024 run preserved every first reasoning text yet replaced
three corrective fallbacks with wrong normally finished answers. A separate visible
phase budget would be cleaner accounting, but remains a headroom ablation with the
same quality risk. Do not derive a prose-only safety route from known coding losses
or equate normal completion with correctness. A public explicit output-length
contract can justify resource allocation, never a quality exemption. Registered
boundary-grace remains first; no new headroom policy is selected from ungraded rows.

### Fixed shadow diagnostic for a possible later stagnation mechanism

Miraculix found no official linked GLOBE implementation. Its sent80 description
leaves the exact sentence regex and online boundary handling unspecified. A fixed,
explicit reconstruction is therefore retained as globe-segment-shadow-plan.json
and globe-segment-shadow.py, not labeled an exact reproduction. It waits for all
three complete reference arms, examines every measured attempt including discarded
ones, and reports only completed segment coverage and remaining reasoning Unicode
codepoints after segment10. Zeros remain in the aggregate denominator. Caps and
natural endings are separate. Ten segments are necessary but not sufficient for
eight reversals; no embeddings or actual reversal/displacement tests are computed.
The diagnostic gives no token/time saving or correctness estimate, and high
coverage alone cannot authorize stopping. This differs from the earlier teacher
center-distance study, whose necessary-correction confound remains relevant.

The experimental SM89 image build completed through image_build.sh at
2026-11-13T10:47:14Z: image01379911e8e5…, version1.8.0, explicit ada-reasoning
profile and inventory7a949378…. The atomic receipt records the approved full Git
revision170af39 and dirty source snapshot. This is an identified development image,
not a clean release or published tag. Receipt/build-log hashes are retained in
image-build.json. Its owned LLM-only API functional container is now starting;
no inference comparison is claimed from successful image creation.

### Excluded SM89 API functional attempt1: invalid requested margin, no benchmark

The first API gate returns four known512-token ordinary/disabled responses
(2048 excluded generated tokens) and then HTTP400 before the active request.
A separate saved diagnostic request/response identifies the precise rejection:
reasoning_end_margin1000000 exceeds the pinned API's supported maximum20.
The client initially retained the error status but not its body; the separate
rejection diagnostic and server log preserve that evidence. No inference or
quality result is inferred from the rejected call. The failed run is retained.

This was a draft configuration error, not an SM89 kernel incompatibility.
Before any candidate benchmark, boundary-grace version2 replaces the invalid
margin with20 and explicitly drops the unconditional forced-boundary claim.
It is a supported conditional logit-gap control; natural stops and the256 native
budget still apply. Original version1 metadata remains marked invalid. Eight
offline replay/accounting tests pass for the revised draft. A separately versioned
VM functional attempt now retries supported settings, retains HTTP error bodies,
and will test cancellation/slot reuse only after successful active requests.
Neither the local frozen reference source nor its requests changed.

### Excluded SM89 API functional attempt2 passed; separate reference cohort starts

The supported-margin version passes disabled text/finish/actual-usage equivalence,
active native diagnostics, natural early ending, exact Unicode, Python syntax,
nonempty reasoning, deliberate stream cancellation with idle recovery, and slot
reuse. All ten returned calls cost3228 excluded generated tokens. Cancellation
has no final usage: its generated cost remains explicitly unknown, never zero.
The code probe was parsed only. The raw index and every listed file checksum
verify after transfer. controls-functional-v2.json binds the exact image and gates.
No functional timing is used as a benchmark speed claim.

A separately registered full60 SM89 reference cohort starts only after the image
build, large transfers and functional work finish. Order: baseline, then bounded;
each has six excluded warmups, the same fixture and8192 per-attempt contract,
and all returned attempts are charged. Its plan requires stopping on incomplete
or unknown-cost arms. Per-device task times and quality remain separate from
WSL; no cross-architecture token identity is assumed. No candidate is selected
from the ungraded synthetic outputs. Raw VM cohort and local reference-plan.json
retain exact identity and scope.

Miraculix's further primary-source review identifies a ConPress multi-question
inference effect, but its first-task shortening and subsequent trained results
are not all-generated single-request savings. Real co-arriving batches would
need both answers, packing and queueing latency counted; no artificial extra
question is added here. CALM's probes/marker masking overlap prior local work,
and PUMA adds a trained detector and repeated probes. None is promoted as an
unmeasured easy solution. Sources and rejection scope are retained in
literature-followup.json. The independent margin20 contrast gate is fixed before
calls; an unchanged migration probe establishes API support, not an early-boundary
intervention. No threshold/prompt search follows a negative contrast gate.

### Preregistered contrast implementation and post-reference runtime QA

The excluded boundary contrast now retains all twelve planned calls, request/response
artifacts, exact runtime identity, server log and a checksum index. Miraculix's
offline review identified three pre-execution fixes: unknown issued-call costs
must null the total while preserving a known subtotal; a nonempty visible answer
is required as evidence of the reasoning-to-answer transition; and the final
slot state must be confirmed idle. Finish reasons and the right-whitespace
normalization of the decoded-prefix comparison are explicit. No calls have yet
been issued, and the frozen reference cohort remains unchanged. The retained
implementation is probe-boundary-contrast.py beside its registered plan.

The SM89 post-reference QA supervisor is separately retained in
ada-reasoning-sm89-20261113/post-reference-qa.py. It waits for both complete VM
reference reports and successful checksum audits, then runs the unchanged
API, vision and restricted coding tests against the same identified32k
LLM-only container. The restricted Python image is currently absent; any pull
occurs only after measured inference finishes. QA is excluded functional work,
not another speed arm or an overall benchmark quality grade.

Before answer packets exist, review-disclosure.json freezes the fixture and
exporter hashes and discloses the review limitation: both reviewers have seen
aggregate execution summaries and some operational task IDs. Randomized packets
hide policy, costs and reasoning traces, but cannot erase earlier experimental
context or prevent recognizing an answer. Initial grades must be saved
independently before comparison; suspected recognition stays in notes, with no
selective exclusion. All initial grades and adjudication will be preserved. This
is exploratory synthetic development quality, not fully blinded confirmation.

A read-only timing-boundary audit clarifies the existing synthetic measurement:
its task timer starts after saving the outer request and ends when the controller
returns. It includes all attempted HTTP calls, retry idle checks and per-attempt
request/response/timing persistence; it excludes later aggregate response/report
writes, between-task bookkeeping, warmups, startup and offline grading. Full
suite elapsed time remains separately recorded. The descriptive analysis label
was corrected before execution; no timer, recorded sample or inference source
changed. Retained analysis and grading scripts now live beside the experiment
metadata rather than only in the temporary directory.

A further Miraculix brainstorming round found no supported new high-coverage
combination. Deterministic certificates for a complete, publicly specified
contract could safely accept a narrow subset, but successful code execution or
public examples are not complete verification. Existing calculator/witness
results and the open-ended proof/philosophy/software mix make broad savings
unsubstantiated. No new certificate policy or observed-error routing is added.

The additional offline latency decomposition is fixed before complete-cohort
analysis. It retains per-call actual generated/prompt/cache usage, server prompt
and predicted timing phases, client windows and native draft/accepted counters;
aggregates are token-weighted and split between first and retry calls. Missing
counters stay null. Draft counters are auxiliary proposer work, not added to API
completion usage because accepted proposals overlap target tokens. MTP2 remains
fixed and its computation is already inside measured request wall time. Native
phase counters and client residuals are descriptive, not a synchronized GPU
profile or causal attribution. No running inference source was modified.

### SM89 synthetic baseline completed; quality pending

The VM baseline completes all60 measured tasks and6 excluded warmups, and its
wrapper evidence audit passes. It generates142,551 actual completion tokens in
1304.682 measured task seconds; full invocation elapsed1373.681seconds. There
are54 normal finishes and6 terminal caps, with no unknown task cost. These are
execution counts, not54 correct answers. baseline-execution.json binds report
and evidence-index hashes; raw evidence remains on the VM until both arms finish,
then will be copied and audited locally. The separately warmed bounded arm is
now running. Different trajectories versus WSL prohibit attributing the whole
time difference to decode speed or pooling either device's times. Quality is
pending unchanged executable checks and independent anonymized prose reviews.

### Complete synthetic reference cohort and first executable quality results

All three WSL arms now complete 60 measured tasks after six excluded warmups
per arm, with checksum evidence audits and no unknown task cost. Baseline uses
120,379 generated tokens and 2626.268 task seconds; bounded-delimiter uses
122,844 and 2852.768; bounded-fallback-margin12-128 uses 111,713 and 2586.686.
The margin arm saves 7.20% generated tokens and 1.51% time versus baseline,
well short of the target. Timing is sequential and ancillary transfers overlapped
part of the bounded arm, so descriptive differences need reverse confirmation.
Terminal caps are respectively two, two and one; these are not accuracy scores.

The unchanged restricted software grader completes all 20 cases per arm:
baseline passes 19, bounded-delimiter 15, and margin12-128 15. All outputs,
executed scripts, source hashes and executor-image identity are retained under
offline-review/software-evidence. No extraction repairs or assertion changes
were made. These losses already invalidate treating the bounded variants as
quality-preserving across this synthetic mix; the remaining 40 prose answers per
arm are undergoing independent substantive review. Whole-suite quality remains
null. The 120 prose answers deduplicate into 63 exact task/answer-hash units;
all aliases remain retained and no answer is selected by outcome.

Complete-cohort execution, paired descriptive statistics, trace diagnostics,
GLOBE segment-only shadow analysis and latency decomposition are retained under
data/research/synthetic-reasoning-20261113. Shadow geometry prerequisites do not
constitute a trained geometric detector, measured early-exit savings or quality
evidence. The registered boundary functional contrast is now running separately
after the frozen reference cohort. VM bounded inference continues on its own
GPU; device trajectories and timings remain separate.

### Boundary functional contrast passes its predeclared gate

The fixed three-public-prompt contrast completes all12 excluded calls with
known usage,6144 generated tokens, raw request/response and checksum evidence.
Active reasoning closes at134,156 and146 accepted reasoning tokens including
prefill, before the256 hard native budget. Each normalized decoded reasoning
is a prefix of the ordinary path, which continues farther; each active response
has visible answer text. Thus the phase-change effect is established for these
three probes. All later visible answers hit the512 total cap, so this establishes
neither completed answers, correctness nor savings. Exact native stop cause
and raw-token prefix identity remain unobserved.

The registered v2 controller is now integrated with strict diagnostics,
all-attempt accounting, at most one exact original-request fallback and idle
checks. Eight controller and seven synthetic-runner fixtures pass. The next
experiment is the predeclared whole60 candidate with six excluded warmups;
fixture, runtime, MTP2, per-task timeout and outer8192 cap remain unchanged.
No policy parameter is selected from quality grades. The three reference arms
are already closed and preserve their original source snapshots.

### Independent initial reviews saved before reconciliation

Both reviewers completed all63 unique task/answer-hash units without accessing
the private source-policy keys. Root initial grades have SHA256
f02e1cf7f5b715fe584a060667611a44fe601d1ce05f3b81884483cdfb462381;
both initial files pass schema, hash-binding and complete-coverage validation.
Initial files remain immutable. Reconciliation concerns substantive criteria
and errors, not speed or policy selection, and occurs before unblinding.
Normal finishes never substitute for these grades. Ancillary erroneous claims
and a complete valid proof followed by a redundant erroneous alternative need
explicit, consistent treatment. Whole-suite quality is pending adjudication.

The descriptive native timing analysis attributes2606.814 of2626.268 baseline
task seconds to server predicted/decode work and19.193 to server prompt work.
These counters support focusing on generation in this workload, without
constituting an independently synchronized causal GPU profile. Existing exact
visible-state continuation already failed original-suite quality gates; merely
noticing that capped answers have started is not evidence that continuation
preserves their correctness. No failed policy is silently promoted or renamed.

### Complete synthetic quality reconciliation and negative transfer result

The two independent63-item initial reviews and11 substantive adjudications are
saved before policy unblinding. The frozen consensus SHA256 is
dc1a46e8576b7962e2aa05eb6fb2f7b76d2d6f93a4a956471ea2e53dee61dab4.
The preregistered full-pass rule requires solved, every criterion satisfied and
no critical error; partial criteria are separately retained. Joining every alias
with all unchanged restricted software checks gives complete180-answer coverage:
baseline44/60, bounded40/60, sparse-fallback40/60. By proof/software/philosophy,
these are16/19/9,16/15/9 and15/15/10 out of20 each. Bounded loses four baseline
passes and gains none; sparse fallback loses five and gains one. Both changes
are minus6.67percentage points, far outside the allowed0.5points. This rejects
quality-preserving transfer on this development mix; it does not replace earlier
original-benchmark results or establish population accuracy. No source grader,
assertion or rubric changed. Complete quality-summary.json binds inputs and
retains per-answer grades and paired loss/gain identifiers. Inference reports
retain their original pending-quality fields; this separate finalized quality
artifact supersedes that status without rewriting raw evidence.

Primary-literature followup is retained in literature-followup-readiness.json.
The new early-stopping audit (arXiv2611.00166v1) counts all generated work but
assumes ideal KV management, and checks post-stop reasoning leakage and later
correctness reversals. The System-1 reader study (arXiv2610.25768v1) reports a
fixed-cap held-out mean of59.7%estimatedcostsaving/+0.03pp at0.5pp training-fold
tolerance, but concerns multiple-choice option selection and replay, not local
open-ended answer generation. Its headline adaptive loss0.58pp exceeds our
target. Microsoft interwhen provides implementable monitors, with additional
entropy-model or answer-probe costs. These external results are hypotheses,
not our measurements. Miraculix recommends a charged early-finalization upper
bound on new, separate task families before any tiny-reader training. Plausible
wrong prefixes, later corrections, abstention coverage and GPU scheduling must
be included. No classifier training or extra inference is initiated.

### 2026-11-13: completed SM89 reference execution and identified runtime checks

The RTX 4070 Ti Super reference cohort is complete: baseline generated 142,551
tokens in 1,304.682 seconds; bounded-delimiter generated 140,960 in 1,307.375
seconds. Each arm retained six excluded warmups and all sixty measured tasks.
Both evidence audits pass with no unknown generated usage. The 1.116% token
reduction accompanies a 0.206% task-time increase. These are sequential
development measurements, not a demonstrated deployment speedup.

Unmodified restricted software checks passed 20/20 baseline answers and 15/20
bounded answers. Independent prose review remains pending; software pass counts
are not whole-suite accuracy. Actual identified API, vision and coding checks
all passed on the new SM89 runtime after the cohort. This is the existing 32k
API check set, not the distinct owned 16k/8k QA suite. Local checksum audits
verified both execution envelopes and all 28 runtime-QA evidence files.

Retained metadata: `data/research/ada-reasoning-sm89-20261113/complete-execution-and-runtime-qa.json`.
The raw cohort and grading evidence were copied to WSL during the ongoing
boundary-grace candidate. That short SSH/disk activity is a timing limitation
of that candidate; preserve all tasks and require quiet reverse-order
confirmation before claiming a speed improvement. Forty-two new unique prose
answers are being reviewed independently; four exact task/answer hashes reuse
the already frozen WSL consensus without modification. Review packets hide
policy identifiers but prior operational context prevents a fully blind claim.

### 2026-11-13: frozen SM89 whole-suite quality

Both independent initial prose reviews are complete. Seven disagreements were
reconciled before private policy mappings were accessed. The consensus froze at
11:47:52 UTC (SHA256 `5166f19821acaa29f0b627ce59f2c91eee658382115bb8c11c13e2438dd20342`).
Together with unchanged software execution, the complete sixty-task results are:

| SM89 arm | Full passes | Proof /20 | Software /20 | Philosophy /20 | Generated tokens | Task seconds |
|---|---:|---:|---:|---:|---:|---:|
| baseline |45/60|17|20|8|142551|1304.682|
| bounded-delimiter |40/60|17|15|8|140960|1307.375|

Bounded has five paired losses and zero gains, a loss of 8.33 percentage points.
It fails the quality constraint and provides no timing benefit on this cohort.
This is an intentionally challenging synthetic development suite, not a new
original-benchmark score. WSL and SM89 are distinct runtime/backend cohorts;
their totals must not be pooled into a claimed hardware-only comparison.
Raw inference reports retain their historical pending-quality field; the
separate checksum-bound `data/research/ada-reasoning-sm89-20261113/quality-summary.json`
is the completed evaluation and supersedes that pending status.

The exact frozen boundary-grace candidate was transferred to the idle VM after
reference inference and runtime QA. Its full sixty-task run plus six excluded
warmups is now running there as well as on WSL; no adaptive parameter changes
were made after examining reference grades. This transfer is another disclosed
brief SSH/disk activity during WSL candidate timing.

### 2026-11-13: cost-aware stopping literature and optional-answer-tail audit

Primary-source followup is retained in
`data/research/synthetic-reasoning-20261113/literature-followup-cost-and-concision.json`.
[LearnStop](https://arxiv.org/html/2606.30852v1) explicitly distinguishes KV-fork,
prefix-cache and black-box probe costs; its risk allowances are substantially
looser than this project's quality constraint. It supports charging probes and
testing live continuation, not assuming an auxiliary classifier is free.
[Answer convergence](https://arxiv.org/html/2506.02536v1) motivates stability
signals, with transfer to complete programs and open-ended proofs still unproven.
[CONCISON](https://aclanthology.org/2026.aacl-long.268.pdf) is particularly easy
to overinterpret: Appendix H disables Qwen's thinking channel and the reported
mean accuracy loss exceeds our allowance. It is not direct evidence that a
compressed prompt will solve medium-thinking Bonsai's token consumption.

Miraculix's current suggestion is a narrower test: preserve reasoning and avoid
unsolicited final-answer repetition. A frozen descriptive audit covers every
baseline proof and philosophy answer from both synthetic cohorts (80 answers).
Software is conservatively assigned zero assumed removable tail. An annotation
may remove only a strict suffix after all requested content; requested examples,
qualifications and proof steps must remain. Plan and answer hashes are retained
under `results/synthetic-completion-tail-audit-20261113/`. This is an offline
opportunity estimate, not an online stopping rule, a repaired benchmark score,
or evidence of realized savings. Actual-tokenizer checks wait until inference
is idle. A separate newly authored component test is conditional on a worthwhile
opportunity; no additional model inference or classifier training runs alongside
the current full sixty-task measurements.

The descriptive character audit is now frozen. Miraculix marked an optional
suffix in35/40 WSL and31/40 SM89 proof/philosophy baseline answers. Root checked
the proposed boundary excerpts and requested-content risks. Removed-suffix
characters would be19.16% and31.76% of those visible answers respectively, with
one pathological repetitive SM89 tail contributing substantially. These are
character fractions of selected domains, not token reductions for the full
suite; software is assigned zero opportunity and no recorded answer or grade
has changed. No prefix-correctness certification or feasible stopping detector
is implied. Checksums and limitations are retained in
`optional-answer-tail-character-audit.json`; actual-tokenizer checks remain
deferred until inference is idle.

Before viewing that audit result, a conditional16-task component plan was
authored and its coverage validated: eight easy/eight hard, eight software,
four proof and four philosophy tasks. The fixed instruction asks for every
requested part once and removes unsolicited additions; it does not request
abbreviations or a forced early reasoning stop. Because it is a system prompt,
it can influence reasoning as well as the final answer. It is not claimed to be
an answer-channel-only native intervention. All tasks are mandatory in both
arms; per-platform ordering is counterbalanced and six warmups are excluded.
The proposal remains unexecuted and conditional on token-level opportunity.
Its prose requirements still need conversion into frozen full rubrics, and
software assertions must be authored before inference. This is a component
screen, not a replacement for the full60 or original120 cohorts.

Miraculix reviewed the conditional plan. A proof-method-specific requirement was
corrected to accept any valid interval-intersection proof. These are newly
authored development instances, not an independent holdout: some conceptual
families overlap existing tasks. The quality screen now also forbids new losses
of mandatory criteria in already-failed answers. Software checks must not add
unstated exceptional-input requirements. Counterbalancing across platforms is
not a substitute for a quiet reversed-order repeat on each platform.

Before tokenizer calls, root operationalized activation as at least5% estimated
removable tokens relative to all60 baseline completion tokens on each platform,
including reasoning and software, and at least3% with the largest tail assigned
zero opportunity. Miraculix subsequently suggested a10% effort threshold; retain
the already registered5%/3% choice and disclose the judgment rather than changing
it after seeing token estimates. Report proof/philosophy and outlier breakdowns.
The later5% measured-time screen refers to summed end-to-end task seconds,
not a selected subset or median-only improvement. No inference has started.

Read-only review of the pending offline tools identified three integrity gaps,
fixed before their execution: the software grader now audits the full execution
envelope, compares frozen/current fixtures and binds each response ID to its
case; the token audit verifies and retains the live container image, process
lifetime and model/tokenizer/backend properties against its reference identity;
and the activation numerator now includes signed retokenization differences
rather than clipping negatives. Both signed and positive-part sums will be
reported. Thresholds remain5%/3%; this conservative accounting correction
precedes all tokenizer observations. Eight private software assertion sets for
the conditional component test were also authored and syntax-checked before
any component inference. They have not yet been executed or validated against
trusted implementations.

### Further primary-source review and Miraculix feedback,13November

The matched-horizon study [Shorter Reasoning, Earlier Answers?](https://arxiv.org/html/2608.03401v1) finds shorter Qwen traces without a uniform same-horizon quality advantage. [Merlin’s Whisper](https://aclanthology.org/2026.acl-long.917.pdf) reports substantial prompt-based mathematical token savings, but its domain and counterfactual-authority prompt search do not validate this deployment or our quality threshold. Retain the source limitations in literature-followup-answer-concision.json. No fabricated empirical authority is added to a product instruction.

Miraculix reviews the conditional final-concision proposal again. A forced reasoning transition can move necessary solution work into the visible answer; internal/public overlap is not evidence of removable text, especially for requested proofs. Keep the requirement-preserving instruction and the already registered5%/3% actual-tokenizer opportunity gate unchanged. No convincing distinct inexpensive second candidate emerges after checking the earlier algorithm-only, Caveman and output-regulation experiments. Reject variant fishing. A phase-local native instruction would require a new verified parser/backend contract, not an assistant-prefix workaround. These are design conclusions, not new measured savings.

### SM89 boundary-grace full60 completed and rejected

The frozen candidate completes all60 measured tasks plus6 excluded warmups with148004 actual generated tokens,1368.045338 task seconds,54 normal finishes,6 final caps and zero unknown-cost tasks. The evidence audit passes. Relative to the same-platform baseline it costs3.825% more generated tokens and4.857% more task time. Relative to bounded-delimiter it costs4.997% more tokens and4.641% more time.

Independent reviews cover6 new prose answers;34 byte-identical task/answer pairs reuse previously frozen grades. Root and Astra agree on all6 new units before private mapping is opened; consensus freezes at2026-11-13T12:16:05.678579+00:00, SHA256 ee9cb3d41178d9521ffc5d2f6fe670e87ea245e108a01b040c36e155dd3ecf70. All20 software answers run through the unchanged private assertions and extraction inside the same restricted VM Python image as the references;16 pass. Whole-suite quality is41/60: proof17, software16, philosophy8; easy26, hard15. The baseline has45/60. Four paired baseline passes are lost, with no gains. Against bounded40/60, four gains coexist with three new losses; the net gain is not a safety guarantee. The full60 gate fails on both quality and cost. See data/research/ada-reasoning-sm89-20261113/boundary-candidate-quality-summary.json.

Timing limitation: small SSH status reads and a0.15s rsync of completed VM evidence, plus light local metadata/annotation work, overlap the last portion of the WSL candidate. No additional local GPU inference, tokenization, container grading or heavy CPU tests run during that timed candidate. Do not treat these arms as quiet reversed-order timing confirmation. VM software grading runs only after VM inference finishes.

### WSL boundary-grace completed; conditional concision screen activated

The WSL candidate completes all60 tasks plus6 excluded warmups:40/60 full passes,128316 all-generated tokens and2974.776996 summed task seconds. All execution and strengthened quality-binding audits pass, with zero unknown-cost tasks. Against baseline44/60 it loses four software passes and gains none, using6.593% more tokens and13.270% more time. Against bounded40/60 it exchanges three passes for three losses while using4.454% more tokens and4.277% more time. Both platform full60 gates reject boundary-grace. Preferred joined records are boundary-candidate-quality-verified-summary.json in each platform research directory. No quiet reverse confirmation is warranted.

The actual-runtime-tokenizer optional-tail audit completes at2026-11-13T12:24:49.136350+00:00. Across all60 baseline generated tokens, signed retokenized suffix opportunities are6058/120379=5.032439% WSL and12271/142551=8.608147% SM89. Assigning the largest tail zero leaves4.582195% and4.133258%. Both satisfy the frozen5%/3% activation gate. WSL only barely clears it. These are opportunities in annotated answer suffixes, not realized savings or an online detector; no answers or grades changed. Full80-answer tokenizer evidence, live runtime bindings and signed differences are retained; optional-answer-tail-token-audit.json preserves the summary/index binding.

Activate the already registered sixteen-task final-concision component screen, not the original benchmarks. Its execution addendum fixes1200seconds per arm and240seconds per request, all16 measured plus6 distinct excluded warmups, WSL baseline→concision and SM89 concision→baseline. Source, rubrics and checks freeze before model calls. Miraculix found two private-check coverage gaps before inference: direct-list mutation for clamp and a second decreasing limiter timestamp. Both are fixed before any outputs. Mandatory complexity and streaming properties also require manual source inspection. Public input domains and policy instruction are unchanged.

Before the first component call, Miraculix identifies a runner failure-path gap: response parsing outside the per-task exception handler could omit a malformed returned call. Move parsing and usage validation into that handler, preserve known cost or null, then abort without retry. Four synthetic transport tests now cover malformed choices, missing usage, nonobject response and full22-request audit with16 measured tasks. Eight trusted references pass the frozen assertions; all relevant shared offline checks pass. Freeze and transfer the corrected46-source manifest before starting either arm.

### SM89 final-concision component completed and rejected

Both arms complete all16 newly authored development tasks and6 excluded warmups, with zero unknown-cost tasks and passing execution audits. Baseline uses32866 actual generated tokens and299.319377 summed task seconds; the final-concision instruction uses68720 tokens and732.647803 seconds:109.091% more tokens and144.771% more task time. Normal finishes fall from16 to11; five candidate answers reach8192 tokens. Neither the instruction nor the task set is a benchmark holdout. No quiet reverse repeat is warranted for this rejected screen.

Blinded prose review consensus freezes at2026-11-13T12:58:20.731664+00:00, SHA256 efb42ad6b10861fe543d3915ad6a50a213b255c8d50906c8a8c25dce5e6971ee. Root and Astra retain independent initials and resolve four substantive differences before unblinding. Frozen software assertions run unchanged in the restricted VM Python container; all16 code outputs also receive source inspection against predeclared manual criteria. Baseline passes5/8 functional software checks but only4/8 complete specifications: its prefix evaluator returns the string '+' for a sole operator rather than rejecting missing operands. This is an existing assertion blind spot, recorded through the already required manual criterion, not a retroactive assertion or grading-policy change. Candidate software passes4/8; its four hard implementations have no visible answers. Astra independently confirms these code-review conclusions.

Whole-component full passes are9/16 baseline and10/16 candidate, but this net count hides two lost baseline passes (limiter and sparse polynomial), three gains and additional mandatory-criterion losses in previously failed answers. The predeclared no-new-loss quality screen fails, independently of cost. The preferred checksum-bound joined record is data/research/ada-reasoning-sm89-20261113/final-concision-component-verified-v2-summary.json. The first retained join copied stale execution-only pending-quality metadata; the separate verified record explicitly reports completed quality without changing any raw evidence or grades.

Once VM inference and grading finish,64 actual-runtime tokenizer calls diagnose the two channels across all32 measured answers. Baseline estimates:24017 reasoning plus8801 visible tokens; candidate:65586 reasoning plus3101 visible tokens. Actual API totals remain32866 and68720, with residuals48 and33 from separate-text retokenization/special boundaries. Never add these estimates to completion usage. The apparent visible-output reduction partly reflects five unfinished answers; it is not a successful answer-compression result. The fixed system instruction influences upstream reasoning and increases it substantially. Raw requests, tokenizer responses, live image/process/props identity, initial/final idle slots and source bindings are retained in results/final-concision-component-20261113/sm89-phase-diagnostic.

The WSL counterpart is still running under the original1200-second arm ceiling,240-second per-call limit and8192-token cap. Do not extend those limits after observing output or report a favorable subset if the arm remains incomplete. Light documentation, SSH status/copying and evidence analysis overlap this development timing screen; no additional local GPU inference, local container grading or heavy CPU tests run concurrently. Timing is not quiet reversed-order confirmation.

Miraculix's next-direction review finds no credible distinct inexpensive intervention that already supports50% savings at0.5pp quality loss. A learned stopper would need labels for the marginal benefit of continuation, not final-answer correctness or answer presence. A defensible next project would collect newly authored nonbenchmark tasks at fixed checkpoints, compare finalizing now against unchanged continuation, charge both branches and grading, and estimate an optimistic safe-stopping bound before training any small classifier. Errors may be corrected later, so an early wrong step is not itself a valid discard label. This is a research proposal, not a measured improvement or authorization to train on benchmark data.

Miraculix's final read-only build review finds no concrete regression in the opt-in Ada profile, mandatory patch, resume identity or packaged-profile/image-label checks. Its analysis review identifies two gaps: the join should explicitly compare paired frozen task/rubric/check snapshots, and criterion deterioration must include1→0 as well as2→1/0. Tighten only the post-inference analysis, bind packet prompts/criteria to the frozen task/rubric, and retain a separate verified-v2 summary. The unchanged underlying grades add the sorites1→0 criterion to the recorded losses; token, time, full-pass totals and rejection remain identical. Raw runs, grading policy and existing summary records are untouched.

The proposed cheap counterfactual screen would use six fresh nonbenchmark tasks, one fixed256-reasoning-token checkpoint, two excluded functional warmups and a20-minute total ceiling per platform. An optimistic free-oracle saving below50% would falsify that particular checkpoint/action pair; a positive oracle result would still not be an achieved router result or0.5pp evidence. Do not start it using unverified text-prefix reconstruction: a correct shared-prefix fork/replay contract is a prerequisite, and prior uninterrupted native continuation is not that contract. No stopper training or new original-benchmark data collection begins in this component experiment.

### WSL final-concision component hits the frozen deadline

The local baseline completes all16 measured requests and6 excluded warmups with35783 actual generated tokens and838.758319 summed measured task seconds. The candidate starts at12:52:08.250170UTC and aborts at13:11:49.195606UTC when the in-flight call reaches the original arm deadline minus its reserved finalization allowance. Total elapsed1180.945464seconds remains inside the1200-second ceiling. Eleven measured responses return, including four explicit8192-token caps; the twelfth measured request times out and four tasks are unissued. Returned measured usage is38942 tokens, a lower bound only. Total generated usage remains null with one unknown-cost request. It already exceeds the complete baseline total; no complete16 time, accuracy or saving is reported. No extra time, retry, replacement output or partial-subset ranking is allowed.

The final indexed state still has a busy server; a separately retained observation at13:13:04UTC confirms that the same slot becomes idle. Do not rewrite the historical final-slots record. All143 indexed files and frozen source snapshots verify, and the complete-acceptance audit correctly rejects this arm as incomplete. See wsl-final-concision-incomplete-summary.json and the separate post-deadline idle evidence. The abandoned comparison does not need a favorable partial quality review or a WSL tokenizer run. The completed VM diagnostic already establishes that this instruction can increase upstream reasoning; it does not prove a universal causal explanation for every WSL token.

After confirming local inference is idle, all four component transport/audit regressions pass again; AST/JSON validation passes for74 newly retained research files and git diff --check passes. Previous native/profile/build/shared-tooling checks and actual identified SM89 API/vision/coding checks remain the runtime validation; analysis-only additions require no image rebuild. No new policy passes the development gate, no production default changes, and neither50% generation savings nor0.5pp population-quality preservation is established. The original120 interval128 result remains separate and unchanged; synthetic stress results caution against treating it as a universally safe deployment policy.
