# Reasoning efficiency experiment log

Updated: 2026-11-12. Delivery is due today at 18:00 Europe/Berlin (17:00 UTC),
following the latest user instruction. The earlier 19:00 deadline was lifted
before this new delivery time was set. Update after every experiment. This
file records hypotheses, changes, evidence and decisions. Documentation is in
English, following repository policy.

## Final development decision on November 12

The frozen series is concluded. Best reproduced zero-paired-loss candidate:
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

Reduce mean **actual total API tokens** (prompt plus completion, including all
rejected attempts and fallbacks) by at least 50%, reduce request time, and lose
at most 0.5 percentage points of quality, without training weights. Reasoning
usage is part of completion usage and must never be added twice.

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
