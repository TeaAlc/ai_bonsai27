# Adaptive reasoning API prototype

Implementation study, November 11, 2026. This is the first executable step from
the [strategic reasoning design](strategic-reasoning.md), not its proposed
GPU-state search implementation. Production startup, weights, medium reasoning,
MTP depth two, CUDA placement and context defaults remain unchanged.

## What is implemented

[`tools/strategic_reasoning.py`](../../tools/strategic_reasoning.py) provides four
opt-in client policies. All use ordinary independent OpenAI-compatible API
requests. A second request recomputes the original task; it does not resume,
clone or preserve a live reasoning state.

| Policy | First request | Acceptance | Rejected candidate |
| --- | --- | --- | --- |
| `verified-adaptive` (CLI default) | Budget 32 only for a recognized complete boolean task; otherwise unchanged baseline | Entire visible answer is the exact independently computed canonical `True` or `False`; unsupported tasks return the baseline | One unchanged baseline replay |
| `experimental-adaptive` | Budget 32 for all supported text request shapes | Exact witness when available; otherwise unvalidated acceptance unless cheap observable output risks fire | One unchanged baseline replay |
| `routed-short` | Budget 32 including Python; unchanged baseline for multiple date options; shorter `Answer as requested.` transition | Same explicitly unvalidated broad gate | One unchanged baseline replay |
| `routed-adaptive` | Base budget for ordinary text; twice that budget for a Python function contract; unchanged baseline for multiple `MM/DD/YYYY` options | Same explicitly unvalidated broad gate as experimental mode | One unchanged baseline replay |

The routed policy was developed **after** observing the broad 32-token dev
failure on a calendar question. It uses request text, not benchmark IDs,
families, gold answers or hidden tests. This is a development-derived heuristic,
not independent evidence that other date formats or programming tasks are safe.
Its first tested base budget is 16 (therefore 32 for Python function contracts).

The native budget transitions from reasoning to an answer; it is not a hard
completion cap. Each attempt retains explicit `reasoning_effort=medium` and
`max_tokens=4096` by default; the authorized larger-cap repeat preserves 8192
in both the first attempt and any baseline replay. The experimental transition asks for the requested answer
without unrequested explanation. It does not suppress explanations explicitly
requested by the user.

The conservative parser consumes the **entire** supported task: a boolean
expression followed by `is`, or `Evaluate: <boolean expression>`, optionally
followed by the mini suite's exact output-format instruction. It accepts only
boolean literals, parentheses, `not`, `and`, and `or`, using Python's explicit
boolean precedence through a restricted AST evaluator. It does not execute
user code. Extra instructions, additional questions, unknown syntax, previous
conversation, and system instructions make a task ineligible before the first
attempt. A correct final line following an unsupported explanation is rejected.

This checker is a small symbolic solver. Its contribution must not be described
as a generally reliable learned maturity detector. It does not verify semantic
word-problem formalization, arbitrary code, dates, or general factual answers.

The broad experimental mode checks only visible uncertainty phrases, unclosed
code fences, and the suite's explicitly requested final-line format. These
signals can trigger a replay; **their absence is not a correctness certificate**.
They are not calibrated DeepConf confidence, independent agreement, or a
0.5-percentage-point quality guarantee. A confidently wrong, well-formatted
answer can pass. Broad mode remains an experiment regardless of a small-screen
score.

## Cost and failure contract

All attempts, including discarded candidates, retain raw requests and responses.
The returned response contains `bonsai_controller` metadata with the complete
transcript, routing evidence, witness and selected attempt. Its `usage` is a
controller aggregate, not the selected response's original server counter:

```text
accepted early: P_fast + C_fast
baseline replay: P_fast + C_fast + P_baseline + C_baseline
```

Prompt cache hits never erase API prompt usage. Unknown cache/actual reasoning
counters remain null. Actual per-attempt reasoning counters take precedence;
the benchmark retokenizes only missing reasoning counters and labels mixed
actual/estimated totals. Reasoning is already included in completion usage.
The synthetic response omits the selected attempt's `timings`, because its
decode rate cannot represent the whole cascade. Raw per-attempt timings remain
in the transcript.

Transport errors, missing usage, truncation, empty answers and missing reasoning
abort the comparison rather than silently returning a successful cost estimate.
A timed-out first attempt never automatically launches a fallback. Socket
timeouts do not prove remote cancellation; inspect `/slots` and stop the owned
experimental container if the server is still processing. The standalone CLI
uses a cooperative shared socket-time budget, not a hard remote execution cap.
The benchmark's existing process supervisor imposes its local wall-time cap.

The controller accepts a deliberately limited text request shape. Tools,
streaming, multiple choices, custom templates, extra message fields, multimodal
input and existing reasoning budgets are rejected rather than silently changed.
Unsupported API shapes and unsupported **tasks** differ: the former are errors;
the latter go directly to baseline in the conservative policy.

## Run and reproduce

Start an LLM-only container with `BONSAI_IMAGE_ENABLED=0`, preserving the standard
GPU/runtime settings. Use the normal Bonsai request shape, for example:

```bash
python3 -B tools/strategic_reasoning.py \
  --base-url http://127.0.0.1:8080 \
  --policy verified-adaptive --budget 32 < request.json > response.json
```

```json
{
  "model": "bonsai2-27b",
  "messages": [{"role": "user", "content": "Evaluate: True and not False"}],
  "reasoning_effort": "medium",
  "max_tokens": 4096,
  "temperature": 0,
  "seed": 4711,
  "cache_prompt": false
}
```

The existing paired suite supports these controllers:

```bash
./tests/run-reasoning-benchmark.sh \
  --base-url http://127.0.0.1:8080 --container bonsai2-27b \
  --candidate verified-adaptive --budget 32 --split dev \
  --output results/strategic-verified-dev
python3 -B tests/reasoning_benchmark.py \
  --audit results/strategic-verified-dev
```

For controller candidates the default budget is 32; request-policy candidates
retain their previous default of 512. The default comparison uses [60 stratified tasks](reasoning-suite.md):
20 per difficulty and six coding tasks in each tier. Fifteen family/tier
warmups per policy and two additional formal-route priming requests precede
the measured pairs, making 152 outer requests. Historical legacy-20 controller
comparisons contain 50 outer requests. Both use alternating AB/BA order. Internal baseline replays add API calls, not task pairs.
The process supervisor stops before
20 minutes. A failure is an incomplete run, not a favorable partial score.
The audit reconstructs controller decisions from raw attempts, checks original
request preservation and aggregated usage, and binds artifacts to checksums.
The default `tests/reasoning-data/stratified60.json` offers separate 60-task
dev and holdout splits. Both exclude all original 44 IDs and the 24 IDs in
the previously generated, unused `strategic-fresh.json`. Inputs are reviewed
for suite construction; no model outcomes on the new holdout are inspected.
The original 20-task follow-up plan was superseded by the user's explicit
60-task request. Do not tune on final results.

## Review and implementation order

Several focused implementation brainstorming/review rounds with Miraculix (Astra, medium)
favored one checked early attempt plus unchanged baseline replay. An intermediate
128-token retry would pay prompt and completion again without an additional
reliable checker. It is therefore absent. Review tightened whole-answer witness
acceptance, request-shape validation, candidate-specific budget defaults, and
per-attempt actual/estimated reasoning accounting.

Before the 19:00 Berlin deadline, prioritize executable checks, warmed dev
comparisons, a frozen follow-up screen if justified, evidence auditing and a
commit. A new C++ pause/clone/restore API is a later phase: it needs complete
CUDA target/recurrent/MTP/sampler state equivalence, memory accounting, image
build and actual GPU/API validation. API replay results cannot establish the
performance of that future stateful controller.

Twenty pairs provide screening resolution of five percentage points, not 0.5.
The original mini suite's inspected holdout is now development material for
this new policy. No production promotion follows from this implementation.

## Confidence instrumentation prerequisite

Review of the pinned Prism `server-context.cpp` found a concrete limitation:
the ordinary token path calls `populate_token_probs`, but the speculative
accepted-token loop creates a token with `prob = 1.0f` and leaves
`result.probs` as a `TODO`. See the
[pinned implementation](https://github.com/PrismML-Eng/llama.cpp/blob/f13265492743209a0fbedc2a2781af3f5f0eab13/tools/server/server-context.cpp#L3930).

Consequently an OpenAI `logprobs` response must be audited for complete actual
top-k coverage before it can support a DeepConf-style observer under the
required MTP configuration. An empty top-k array, missing token probability,
or placeholder probability is unknown evidence, never perfect confidence.
Disabling MTP would change the runtime comparison and needs its own explicit
experimental configuration; the prototype does not do so.

The identified six-request API diagnostic (two excluded configuration warmups,
then two requests per configuration) confirmed this on the actual GPU: every
logprob-enabled completion had 118 probability entries, but only **one** had
20 real top-k values; 117 had empty lists. Coverage was 0.85%, so the new
`tools/reasoning_confidence.py` observer correctly returned a null confidence
score. This small diagnostic establishes the coverage gap for this tested
request, not general overhead or a model-quality result. Reproduce using
`tests/probe-reasoning-confidence.py --base-url ... --container ... --output ...`.

The optional native patch subsequently restored full coverage on that request.
Its three-path control also matched all 106 running target distributions
exactly against ordinary decoding. The stricter full-prefix reference check
failed identically in both arms; those failures remain recorded. See the
[implemented hook and controls](mtp-confidence-gap.md). The passive observer
now computes local windows and checks raw-byte reasoning boundaries. It still
does not supply a calibrated exit or pruning gate.

## Recorded development findings

These are development comparisons on the historical **20-task** fixture, not
results from the new 60-task suite. Positive reductions mean savings; each row
uses its own warmed baseline. Timing is summed complete HTTP/controller time,
not kernel-only latency or the wall time of the entire benchmark process.

| Candidate | Baseline / candidate correct | Actual total tokens | Total-token reduction | Request-time reduction |
| --- | --- | --- | ---: | ---: |
| Verified 32, warmed repeat | 20 / 20 | 9,750 / 9,876 | -1.29% | -2.18% |
| Experimental 32 | 20 / 19 | 9,750 / 4,643 | 52.38% | 61.17% |
| Experimental 16 | 20 / 17 | 9,750 / 4,185 | 57.08% | 66.47% |
| Routed 16, Python 32 | 20 / 18 | 9,750 / 4,664 | 52.16% | 61.35% |
| Routed short 32 | 20 / 20 | 9,750 / 5,432 | 44.29% | 53.41% |

Reducing the budget to 16 introduced two GSM8K losses as well as the calendar
loss. Routing calendar options to baseline recovered that loss, but did not
recover the two word problems. The single tested short-transition policy
preserved the observed 20 answers and reduced time, while missing the 50%
**total-token** target. Its completion-token reduction was 56.61%; substituting
that number for the total-token objective would incorrectly claim success.
This is a combined routing/budget/transition policy, not an isolated ablation.

Routed short 32 was therefore frozen for one new 60-task development screen.
The recorded plan permits a new 60-task holdout only after a complete run with
zero paired losses, at least 50% actual total-token savings and lower request
time. A failed screen does not authorize further outcome-tuned variants.

The first broad 32-token cascade completed the 20-task development screen:
20/20 baseline answers versus 19/20 candidate answers. Aggregate actual API
usage fell from 9,750 to 4,643 tokens (52.38%), including the extra prompt and
completion for a rejected boolean attempt. Summed request/controller time fell
from 136.59 to 53.04 seconds (61.17%). The lost task was a calendar question;
the calendar warmup also regressed. These results **fail the quality goal**.
The identified raw run is `results/strategic-20261111/experimental32-dev`.

A repeat of the conservative 32-token policy with an explicit excluded formal
warmup returned 20/20 answers in both conditions, but consumed 9,876 rather than
9,750 total tokens (+1.29%) and took 138.85 rather than 135.89 summed request
seconds (+2.18%). It returned two checked early answers, replayed one rejected
answer, and sent the other 17 tasks directly to baseline. Conservative
verification alone did not produce the requested savings on this workload.
The earlier `verified32-dev` diagnostic lacked this explicit formal-route
warmup and is retained separately, not used as a warmed acceptance comparison.

The initial synthetic formal warmup omitted the suite's last-line instruction.
Its baseline answered correctly with explanatory text after the value, so the
last-line grader marked that **warmup** incorrect. It remains excluded from
measured quality and timing; raw output is retained. This formatting artifact
must not be represented as a baseline semantic error or hidden by deleting the
request. Real task errors and ordinary benchmark warmup regressions remain
visible separately.

The [MTP coverage defect report](mtp-confidence-gap.md) gives a reproducible
diagnostic, implemented observation patch and remaining acceptance checks. Miraculix's review
prioritized complete evidence and honest rejection over an unvalidated state
clone implementation. Probability calibration remains the next prerequisite;
instrumentation has no immediate token-saving claim.

## Expanded screen outcome

The frozen sixty-task routed-short32 development attempt ended after 798.32
seconds with an incomplete-attempt exception, before all planned requests
finished. It retained 23 complete measured pairs, with four paired losses and
one win. The baseline itself also hit the 4096-token cap on one coding task.
Three candidate coding losses failed original assertions or execution; the
number-theory loss returned 3 where the published answer is 2. These are not
merely final-line formatting differences.

A further candidate attempt reached its cap during an overlong visible answer
after the short reasoning transition. Its raw
response is retained, but the aborted outer controller row has unknown
aggregate usage. No complete-suite reduction is computed, and this run cannot
be called a successful sixty-task benchmark. It blocks holdout promotion.
The fixture and policies were not tuned further on these outcomes.

The user then authorized the separate native MTP probability hook. This
observation work does not reopen the failed policy gate. Single-configuration
suite mode was added to keep all 60 tasks available within an independent
20-minute ceiling per configuration; paired mode remains available.

## Separate exploratory 128-token amendment

After the instrumentation study, a new explicitly exploratory plan allowed one
existing routed-short policy run with budget 128. This departed from the earlier
frozen tuning plan after development outcomes were known. It allowed no further
budget tuning, holdout opening or production promotion before the deadline.

The invocation ended incomplete after 290.25 seconds: 16 excluded warmups,
23 complete measured responses and one capped measured attempt. On the same
23 task IDs, baseline scored 22/23 and the candidate 21/23. Two paired losses
were HumanEval/130 (IndexError) and HumanEval/59 (assertion failure); the win
was HumanEval/39, which had hit the baseline completion cap. Fewer losses than
the 32-token candidate on this known prefix is an adaptive development finding,
not an independent confirmation.

MATH intermediate_algebra/345 again exhausted 4096 completion tokens. Its raw
attempt used 142 prompt plus 4096 completion tokens, or 4238 total. The model
continued working in the visible answer after the short reasoning transition:
a reasoning budget alone does not bound total answer cost. The controller
stopped without starting an overlapping fallback. The outer aggregate remains
unknown, so no complete-suite token or time reduction is reported.

The retained evidence matches the v2 baseline image, container, executable,
arguments, models, fixtures and grader fingerprint. Indexed hashes and source
snapshots were checked, and successful controller attempts replayed. Miraculix
(Astra medium) reviewed the final negative result: no promotion, further tuning
or confidence pruning; keep holdout outcomes unseen. The requested 50% total
token reduction with at most 0.5 percentage points quality loss is unestablished.
See `data/research/strategic-20261111/exploratory128-plan.json` and the bound
measurement record; raw evidence is under
`results/strategic-20261111/stratified60-routed-short128-dev/`.

## Subsequent 8192-token development series and feedback probes

The user subsequently lifted the deadline, authorized more experiments and
raised the completion cap to 8192. These are new exploratory development runs,
not a reopening of holdout or a successful production policy. The earlier
4096-token measurements above remain unchanged. The English
[experiment journal](../../RESEARCH.md) records every subsequent experiment,
preregistration amendment, actual token ledger and failure.

On all 60 Dev tasks, the matched 8192 baseline produced 56 correct answers and
59 normal completions, using 55,781 actual prompt-plus-completion tokens. The
32-token routed screen used 29,858 tokens but scored 52/60; routed128 used 33,120
and scored 54/60. An empty-transition delimiter128 ablation produced 60 normal
completions and 54 correct with 32,058 tokens. These tradeoffs fail the requested
quality/savings gate. The delimiter run also exposed visible analysis and two
Python blocks in two failed coding answers; original extraction and grades
remain unchanged. See the journal for sequential-timing limitations and hashes.

Passive review tools do not send requests or regrade code:

```bash
python3 -B tools/reasoning_diagnostics.py --help
python3 -B tools/compare_reasoning_runs.py --help
```

Auxiliary no-thinking probes are separate diagnostics, not replacements for
any of the60 tasks. `tests/probe-reasoning-judge-panel.py` compares fixed binary
prompts on independent generated prefixes. Its `--success-probe-run` mode
compares task-only and first 256-Unicode-character probability predictions on
checksum-verified observed first attempts; benchmark labels are never included
in judge prompts, and no routing threshold is fitted by that tool.

`tests/probe-reasoning-repair.py` compares unchanged, generic-check and specific
append-only notes on six matched synthetic correct/wrong pairs plus three
unchecked hypotheses. Specific charges a fixed fewshot detector, conditional
brief critic and its continuation. All arms run on correct prefixes too;
paired improvements and damage are reported separately. Critique format
validity does not establish that its claim is true. The synthetic graders are
independent of the original benchmark graders, which are unchanged.

```bash
timeout --signal=TERM --kill-after=5s 1190s \
  python3 -B tests/probe-reasoning-repair.py \
  --base-url http://127.0.0.1:8090 \
  --container bonsai-mtp-probabilities-v2 \
  --native-prefill \
  --output results/repair-example
```

Run only against the identified idle LLM-only server, with no concurrent GPU
benchmark. The driver retains excluded family/shape warmups, raw requests and
responses, source snapshots, runtime identity, actual costs and unknown issued
requests. `--native-prefill` uses the pinned backend's explicit assistant
`reasoning_content` continuation with `add_generation_prompt=false`. Without
that flag, it uses user-JSON replay: these are different experimental protocols.
The small adapter `tools/reasoning_trace.py` preserves the prefix and task,
appends a maximum 15-word unverified note, and rejects closed spans instead of
rewriting them. Neither mode promises live KV resumption, identical token
prefixes, safe state forks or net production savings. Newly returned reasoning
may be empty after a supplied prefix; strict diagnostic passes and visible
answer-contract correctness remain separate reported fields.

The completed native-prefill screen returned new reasoning in all 45 measured
continuations. Unchanged scored 10/15 with 1,741 actual tokens, generic checking
8/15 with 1,882, and specific notes 13/15 with 6,707 including detector and
critic costs. Specific gained three cases and damaged none; one erroneous
prefix already self-corrected without a note. This small paired synthetic test
validates the integration and recovery mechanism, not production efficiency.

The separate 60-task success-score probe cost 17,084 tokens for task-only
predictions and 25,178 with the prefix, before generating any answers. Fixed
score AUROCs were 0.602 and 0.574, respectively, with only six observed failures.
Scores were almost exclusively zero or ten. No score threshold is deployed;
real-path pruning and general quality preservation remain unvalidated.

The final one-factor full60 ablation added only the existing compact instruction
to delimiter128. It scored 51/60 with 34,833 tokens and one capped answer,
compared with 54/60 and 32,058 for delimiter128. The combination is rejected.
The capped output contained 443 reasoning characters but 29,433 visible-answer
characters: hidden-reasoning control alone does not prevent runaway output.
No full benchmark or holdout is opened and no policy is promoted.
