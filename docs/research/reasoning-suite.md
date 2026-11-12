# Sixty-task reasoning screen

The default paired benchmark contains **60 measured tasks per policy**: 20 easy,
20 medium and 20 hard. Each tier has **six coding tasks**, for 18 coding tasks
in every complete comparison. These replace the original 20-task default;
archived 20-task evidence retains its original fixtures and counts.

| Source family | Easy | Medium | Hard | Grading |
| --- | ---: | ---: | ---: | --- |
| HumanEval | 6 | 6 | 6 | Original assertions in the existing restricted Python container |
| MATH-500 integer-answer subset | 6 | 6 | 6 | Exact complete final-line integer |
| GSM8K | 2 | 2 | 2 | Numeric final answer |
| BIG-Bench Hard | 4 | 4 | 4 | Boolean or date-choice final answer |
| ARC-Challenge | 2 | 2 | 2 | Final choice label |
| **Measured tasks** | **20** | **20** | **20** | **60 per policy** |

Difficulty is **relative within each family**. MATH uses its published levels:
three level-1 and three level-2 tasks in the easy tier; six level-3 tasks in the
middle; three level-4 and three level-5 tasks in the hard tier. The
[pinned MATH-500 dataset](https://huggingface.co/datasets/HuggingFaceH4/MATH-500/tree/6e4ed1a2a79af7d8630a6b768ec859cb5af4d3be)
contains the original `level` field. Only published answer fields matching
`-?[0-9]+` are eligible, to avoid pretending a new symbolic-equivalence grader
has been validated. This is an explicitly restricted subset, not a full
MATH-500 score.

HumanEval uses a reviewed, input-only rubric: direct transformations and local
aggregation; composed conditions, parsing and state; higher algorithmic or
invariant requirements. The last tier is relative to this corpus, not a claim
of competition-level coding. Reference implementations, hidden tests, observed
correctness, reasoning traces and model token counts do not determine tiers.
Original test assertions are used only for answer grading.

The review also found limits in that rubric: HumanEval/41 has a short closed-form
solution and HumanEval/147 permits direct bounded enumeration, so their hard
labels are debatable. HumanEval/149 contains conflicting prose about list
lengths, and HumanEval/64 includes an upstream `FIX` note. Original prompts are
retained verbatim. These limitations were recorded during the frozen run;
tasks are not replaced after observing results. The suite meets the declared
counts, but its coding tiers are not externally certified difficulty labels.
Use a corpus with published coding difficulty for stronger difficulty claims.

The other families use explicit input-structure proxies, recorded per task.
GSM8K counts quantities and relation terms. BBH counts boolean operations,
parentheses and temporal relations. ARC counts causal terms and clauses in the
question stem. Family-relative score thirds define their tiers; deterministic
hashes break ties. These are weaker proxies than published difficulty labels.
A longer prompt is not assumed to be harder, and these tiers do not certify
that this particular LLM will find every hard task harder than every easy one.
Each selected task retains `difficulty`, `difficulty_method`,
`difficulty_reason` and, where applicable, its features or published level.

## Frozen selection and evidence

`tests/reasoning-data/stratified60.json` contains separate **60-task dev and
60-task holdout splits** plus 15 shared excluded warmups. A run selects one
split, so it never silently measures 120 tasks per policy. Both splits exclude
all IDs in the original 44-case fixture and the previously generated, unused
24-case follow-up fixture. SHA256(seed:id) determines selection within the
frozen tier/family pools. Published MATH levels remain balanced as above.
Inputs may be reviewed for suite construction; holdout model outcomes must
remain unseen until policy selection. Suite construction must not produce
controller rules from holdout tasks.

Both configurations receive an excluded warmup for every family/tier before
measurement. There are 120 measured outer calls plus 30 ordinary warmup calls;
controllers add two excluded formal-route priming calls, making 152. Internal
baseline replays add API calls and **all their prompt/completion usage counts**.
Measured task order interleaves the three tiers. AB/BA policy order alternates.

```bash
./tests/run-reasoning-benchmark.sh \
  --base-url http://127.0.0.1:8090 --container bonsai-strategic-study \
  --candidate verified-adaptive --budget 32 --split dev \
  --output results/stratified-verified-dev
python3 -B tests/reasoning_benchmark.py --audit results/stratified-verified-dev
```

For one configuration per 20-minute run, use `--single-policy baseline` or a
named candidate instead of `--candidate`. This makes 75 outer calls including
15 excluded warmups (76 for a controller with formal priming), with exactly 60
measured tasks. It reports one configuration and no paired acceptance result.
Cross-run comparisons need matching model/runtime identities and protocol;
separate runs lose the interleaved AB/BA timing control. The request timeout
defaults to 90 seconds; the overall deadline still takes precedence.

For the separately authorized 8192-token repeat, pass `--max-tokens 8192
--request-timeout 240` to both baseline and candidate invocations. The default
completion cap remains 4096. This cap includes reasoning and visible answer;
`--budget` separately controls the candidate's early reasoning transition.
Compare only configurations with the same recorded cap. Old reports without
`max_tokens` retain their original 4096 contract.

The opt-in `--single-policy caveman` tests a fixed, Caveman-inspired instruction
for internal reasoning only. It preserves final-answer requirements and adds
no native reasoning budget, router or fallback. Use the same cap and runtime
as its baseline and count the added system instruction in actual API usage.
The upstream response-style skill's reported savings are not evidence of
thinking-token savings. See the frozen November 12 plan and results in
[RESEARCH.md](../../RESEARCH.md).

A fully returned first controller attempt that hits its length cap can now be
counted as a failed task while the remaining fixed suite proceeds, provided
every issued attempt has a saved response and the server is confirmed idle.
Actual raw attempt usage is charged; no fallback follows this truncation.
Transport errors or unknown costs still stop the invocation. Any incomplete
answer keeps acceptance status incomplete, even if all 60 tasks are retained.

For observation without changing generation, add `--observe-confidence` to
`--single-policy baseline`. It requests real target top-20 log probabilities
and saves passive window statistics; the patched Blackwell backend is required
for complete MTP coverage. The flag is rejected for candidate policies. This
mode never enables pruning or alters the selected completion cap. See the
[instrumentation protocol](mtp-confidence-gap.md) for the fixed exploratory
score and its missing-data limits.

The actual native baseline on November 11 retained all 60 measured responses
and 15 excluded warmups in **830.94 seconds**. It scored 55/60 (easy 19/20,
medium 20/20, hard 16/20), used 49,818 actual measured API tokens and spent
739.53 summed measured request seconds. HumanEval/39 and
MATH intermediate_algebra/345 reached the 4096-token cap; they count as
failures. The report therefore remains `incomplete`, rather than passing the
normal-completion acceptance audit. This demonstrates a full retained
sixty-task execution under twenty minutes, not a successful optimization.

The repeated v2 baseline and passive observer also retained all 60 tasks in
830.52 and 919.46 seconds including their excluded warmups. Both scored 55/60
and consumed 49,818 measured API tokens; two caps keep both incomplete. These
are separate invocations under twenty minutes each, not a combined two-arm
comparison under twenty minutes. All 75 outputs and usage counters matched;
see the [completed passive analysis](mtp-confidence-gap.md#completed-v2-passive-development-results).

The runner defaults to this 60-task fixture. `--split holdout` selects the
separate 60-task holdout. Use `--fixtures tests/reasoning-data/cases.json`
explicitly to reproduce a historical 20-task experiment. Rebuild the new
selection from the checksum-verified downloaded sources:

```bash
python3 -B tests/build-reasoning-strata.py /tmp/bonsai27/reasoning-research \
  --exclude-fixtures tests/reasoning-data/cases.json \
  --exclude-fixtures tests/reasoning-data/strategic-fresh.json
```

All comparisons retain medium thinking and a matched completion cap (4096 by
default, optionally 8192 for the separately authorized repeat). The
hard process supervisor stops at 19m50s and force-stops five seconds later;
client finalization starts earlier. This bounds local execution, not remote
cancellation. Larger difficult tasks can still cause an incomplete comparison.
Do not remove slow or incorrect cases after observation or report partial
results as a successful 60-task run. The report includes aggregate and
per-difficulty paired quality, actual total tokens and request/controller time.
Warmup results remain visible but excluded from those totals.
For an incomplete run, the report's `score_percent` uses the planned task
count, so it is a conservative completion-adjusted score, not accuracy on the
observed subset. Use explicit correct/observed counts when discussing partial
results, retain missing tasks, and never treat that subset as a full-suite
quality or savings comparison.

The integer grader accepts a full final-line signed decimal integer, including
`+7` and leading zeros; it does not accept expressions, floating point, commas,
LaTeX boxing, prose or a convenient number extracted from reasoning. Formatting
mistakes count against the shared output contract, so recorded failures need
manual review before attributing them to semantic reasoning quality.

One loss in 60 pairs is 1.67 percentage points. Zero observed losses still do
not prove a 0.5-point population margin: under the simple independent binomial
model, the one-sided 95% upper bound on the loss probability is about 4.87%.
The suite supports development decisions, not that statistical guarantee.

## Prospective sampler and bounded-first profiles

The November 12 follow-up freezes five additional `--single-policy` arms in
`data/research/strategic-20261112/prospective-profiles-plan.json`:

| Policy | Intervention |
| --- | --- |
| `official-sampling` | Official Thinking sampler, without an added reasoning budget |
| `dry-greedy` | Greedy baseline with fixed DRY sequence-repetition settings |
| `bounded-delimiter` | Routed delimiter budget 128, eligible first completion cap 512, at most one original baseline replay |
| `bounded-format` | Same bounded policy plus the explicitly requested single Python block contract |
| `official-delimiter` | Official sampler plus routed delimiter budget 128; original greedy fallback |

Pass `--budget 128 --max-tokens 8192 --request-timeout 240` explicitly for this
series. The two sampling-only profiles ignore the candidate reasoning budget.
Date-choice routing bypasses the bounded first-attempt cap and reasoning budget;
`official-delimiter` still applies the official sampler to those first attempts.
These are frozen input rules, not validated difficulty estimates.

A bounded profile can recover a fully returned, consistently costed length cap
with exactly one unchanged baseline request. Every attempt is charged. Before
that retry the harness saves and checks `before-retry-slots.json`; unknown
transport usage never permits a retry. A selected capped answer is still a
failed task. The format guard checks the public request only; it does not use
reference answers, hidden assertions, or a different code extractor.

`tools/reasoning_leaderboard.py` audits candidates through the strict comparison
tool, excludes incomplete-cost runs, and orders fully costed sixty-task screens
by paired losses, actual prompt+completion tokens, then API/controller seconds.
It keeps baseline separate and records excluded warmup costs. Aggregate Pareto
flags answer a different descriptive question from the paired-loss ranking.
Use the frozen candidate list; repeated seeds/configurations cannot fill extra
places. A ranked result is not a quality acceptance or production recommendation.

The independent synthetic `tests/probe-reasoning-control.py` investigates the
native in-flight control hook. It is not a benchmark policy and establishes no
savings. Its evidence must distinguish arming, issuing a control request, a
positive native transition, complete final usage and unchanged ordinary
streaming. An ACK without native transition evidence is inconclusive.

`bounded-continuation` retains the bounded first request, then tries to continue
a fully returned capped assistant prefix within the remaining completion
allowance. That second call pays a new prefill; it does not resume retained GPU
KV state. Every attempt is charged. The separate synthetic Unicode gate failed,
so the development screen cannot establish safe general use of this policy.

`marker-penalty` makes one original greedy request with a fixed -0.5 logit bias
on fourteen exact single-token variants of eight hesitation words. Its six
paired synthetic cases passed before the sixty-task screen was frozen. It
does not retry capped answers or change graders. This API bias affects all
output phases; the optional native prototype instead restricts it to reasoning.

The optional `reasoning-controls` native source patch is separate from these
API policies. `reasoning_end_margin` defaults to -1 (disabled), accepts -1 to
20, and requires a single-token template end tag. Nonnegative values compare
the raw best-continuation/end-tag logit difference after accepted punctuation
and whitespace. `reasoning_end_min_tokens` defaults to 64 and counts accepted
reasoning-prefix tokens as well as generated reasoning. The boundary heuristic
is approximate, including in code and abbreviations. `reasoning_marker_penalty`
defaults to zero and accepts 0 to 2; it subtracts a logit penalty only while the
reasoning sampler is counting. Both controls require host sampling and template
tags. Manual forced transitions keep their existing precedence.

Diagnostics count accepted reasoning tokens, marker tokens and token positions
after punctuation, including prefill. They do not count actual margin-triggered
stops, decoded tokens, or saved tokens. The pinned-vocabulary test simulates
sampler clone/copy/replay; it is not a full server/MTP replay test. Real API
gates distinguish the covered rollback path from an unobserved full recurrent
checkpoint restore. The preserved real gate has 24 semantic case passes and a
positive forced end-tag transition, but its strict checkpoint-replay criterion
failed. A checksum-bound supplement supports exploratory development only.
The new-image baseline contains all sixty costed tasks, but one capped answer
prevents strict normal-completion acceptance. Neither limitation is waived.


The separately frozen `algorithm-only` profile adds a public-code-contract
instruction to plan algorithms and edge cases without drafting the complete
implementation in reasoning. The requested full implementation still belongs
in the final answer. It makes exactly one original-cap request.
`bounded-algorithm` combines that instruction with the bounded delimiter policy
and its unchanged original-request fallback; non-code tasks still use the
bounded policy. The public contract detector does not read case identifiers,
reference solutions or benchmark grades.

`bounded-room1024` changes only the first eligible completion cap from 512 to 1024.
Reasoning budget 128, routing, risk checks, public witnesses and the single
original 8192-token fallback remain fixed. This is a prospective answer-headroom
ablation, not an assertion that longer answers are more accurate. All wrappers
have independently replayed all-attempt records and source snapshots.

`tools/reasoning_mechanisms.py --run RUN --output OUTSIDE_RUN.json` produces
passive first/fallback cost and cap diagnostics after checksum verification.
Characters, code fences and native accepted-position counters are mechanism
observations, not semantic grades or saved-token counters.
