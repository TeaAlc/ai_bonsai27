# Synthetic development suite for reasoning termination

This suite contains 60 newly authored tasks, separate from the original benchmark
fixtures. It is deliberately in-sample development material. Its purpose is to
expose premature stopping, needless continuation, repairable mistakes, and failed
answers at the generation limit without consuming further original benchmark data.
No inference measurements have been collected on this suite yet.

| Designed difficulty | Mathematical proof | Software | Philosophy | Total |
|---|---:|---:|---:|---:|
| Easy | 10 | 10 | 10 | 30 |
| Hard | 10 | 10 | 10 | 30 |

Difficulty is an authored hypothesis, not a measured model success rate or a
published benchmark label. Familiar mathematical results and software concepts
are not claimed to be novel. Task statements and evaluation material were
written for this project, without importing original benchmark questions or
solutions. The hard proof section includes constructive counting arguments,
quantifier-sensitive limit proofs and refutation: a hard-looking prompt can
still have a short complete solution. The philosophy section includes underdetermined and
intentionally overbroad claims, where identifying a missing assumption is part
of a correct answer.

The fixture is `tests/reasoning-data/synthetic60.json`. Each task has a public
`prompt`, a private `evaluation`, and a diagnostic purpose. Only the prompt is
sent to the model. IDs, designed difficulty, reference sketches, private tests
and grading criteria must not be injected into inference requests. Optimizers
must not dispatch on task IDs, memorize answers, or query private grading to
choose a continuation. Synthetic examples may inform generic stopping rules;
results from these tasks never become independent generalization evidence.

## Quality and completion are separate

Twenty software cases have private executable assertions. Run generated code
only through the existing restricted `tests/coding_runner.py` container setup;
its trusted completion marker prevents an early program exit from satisfying
the harness. Checks include randomized finite reference comparisons where
practical, boundary cases and selected large-input cases. Passing these tests
is observed functional correctness, not a proof against all possible inputs.
All 20 authored reference programs pass their private assertions in the
restricted container. This validates the executable fixtures, not Bonsai's
accuracy; model evaluation remains pending. Checksums and per-program results
are retained in `data/research/synthetic-reasoning/validation.json`.

Twenty proof and twenty philosophy cases require substantive blinded review.
There is no keyword grader. For each criterion, record 0 (missing/incorrect),
1 (partial/unclear) or 2 (satisfied), along with a short explanation. Separately
record critical errors and the binary judgment "the requested task is solved".
Full credit requires every criterion satisfied and no critical error. A valid
alternative proof or philosophical position can earn full credit without
matching the reference sketch. A long answer receives no credit for length;
a short answer receives no credit for being short. Philosophical disagreement
alone is not an error. Grade reasoning coherence, use of the stipulated facts,
requested distinctions and justified handling of uncertainty.

Use two independent reviewers, blinded to policy, generation cap, latency,
reasoning trace and designed difficulty. Resolve disagreements before unblinding.
The exporter randomizes answers and binds them to SHA256 checksums; keep its
private identity key away from reviewers. Human or independently instructed
model reviewers are possible, but their identity and disagreement rate must
be reported. Model-only grading remains a fallible proxy. Missing reviews stay
unknown; never report an overall 60-task accuracy from the 20 executable cases.
Review the final visible answer. An intermediate mistake corrected before the
answer is not by itself a failure. A `stop` finish reason is not a quality grade.

## Predeclared experiment protocol

Keep model/runtime/MTP-2 fixed and use the same public requests for all policies.
Begin with baseline, bounded-delimiter128, and the selected 120-task follow-up
candidate after that cohort finishes. Do not run these requests concurrently
with the original benchmark cohort. Run and retain excluded warmups for both
difficulty levels and all three domains for every configuration and tested
budget shape. Keep original benchmark grading and synthetic grading separate.
Six separate public warmup prompts are supplied in `excluded_warmups`, one per
domain/difficulty cell. They are not part of the 60 measured tasks or their
quality denominators. Repeat warmups for each tested policy and budget shape.

Use completion cap 8192 for the main comparison. A separate, declared stress
matrix may use caps 128, 256, 512, 1024, 2048 and 4096 on the same 60 tasks;
those are intentional output-cap stress tests, not replacements for the main
accuracy comparison. Reasoning-transition budgets and aggregate generated-token
caps are different controls and must be logged separately.
The current bounded-controller API accepts outer caps 4096 and 8192 only;
smaller exported caps are direct-request stress probes. Comparing a controller
at those caps requires a separately versioned, validated policy extension,
not a silent change to the frozen original-benchmark controller.
Include every retry,
stop-judge call and final-answer generation in aggregate costs. A task whose
last attempt hits its cap remains a failure, with its returned costs retained.
A timed-out call with unknown usage must stay unknown rather than be assigned
zero or a guessed cap. Never silently discard cases, rerun only failures or
change a deadline after inspecting outcomes.

Report by domain and difficulty, including:

- All generated tokens, reasoning/visible estimates, prompt/cache counters,
  per-attempt costs, task wall time, and p50/p90/p95 task distributions.
- First-attempt and any-attempt cap-hit rates; terminal cap failures;
  returned cap hits followed by a normal, quality-approved answer; unknown costs.
- Normal completion separately from quality-approved completion. Count
  premature-stop errors only after substantive quality assessment.
- Quality-approved answers per 1000 generated tokens and per minute, with
  all attempted tasks in denominators and unknown quality disclosed.
- Paired wins/losses and paired task bootstrap intervals, stratified by the
  fixed domain/difficulty cells. These are exploratory development statistics.
- Native stop triggers/checks, checkpoint positions, retry reasons and tokens
  spent after the first proposed stop. Preserve raw responses for review.

A reduction in cap failures alone is insufficient: an optimizer could emit a
short wrong answer on every task. The useful objective is more quality-approved
answers within the budget, alongside shorter easy-task latency and no new
premature-stop failures. A private post-hoc quality oracle may diagnose an
experiment; it must not make online stop decisions for the evaluated policy.

## Export and review

Validate the suite and write public requests without issuing inference:

```bash
python3 -B tools/synthetic_reasoning_suite.py \
  --requests /tmp/bonsai27/synthetic60-requests.jsonl \
  --warmup-requests /tmp/bonsai27/synthetic60-warmups.jsonl --completion-cap 8192
```

For blinded proof/philosophy reviews, supply JSONL rows with `response_id`,
`case_id` and the final visible `answer`. Response IDs must be unique; multiple
policies may answer the same case. Software cases remain with their isolated
functional grader, not in the prose-review packet.

```bash
python3 -B tools/synthetic_reasoning_suite.py \
  --review-answers /tmp/bonsai27/synthetic-answers.jsonl \
  --review-output /tmp/bonsai27/synthetic-blind-review
```

`packet.json` contains prompts, answers, private substantive rubrics and empty
review fields, without response/policy IDs, costs or difficulty labels.
`private-key.json` maps blinded IDs back to source answers and must be kept
separate. A review packet is an artifact for assessment, not a model prompt
for the evaluated Bonsai configuration.

Grade software answers with the existing restricted Python container (requires
the locally prepared `python:3.12-slim` image and Podman):

```bash
python3 -B tools/synthetic_reasoning_suite.py \
  --grade-software /tmp/bonsai27/synthetic-answers.jsonl \
  --grade-output /tmp/bonsai27/synthetic-code-grades
```

This performs no model inference. It produces per-answer checksum-bound
functional results; prose answers are omitted and remain ungraded. Markdown
fences are recorded separately from functional correctness.

## Independent design review

Miraculix (Astra medium) reviewed the authored cases before synthetic inference.
The review found no plainly false reference proof or wrong asserted numeric
answer, and identified improvements that were applied: proof-method-neutral
rubrics, removal of philosophical position bias, cyclic/backwards-edge and
modulus/large-scale shortest-path checks, input-preservation and fresh-list
checks, and duplicate/nonconsecutive-node SCC checks. Two elementary cases in
the designed-hard proof section were replaced by a finite-group counting proof
and a continuous moving-bump counterexample. Difficulty is still uncalibrated.

An observed original-suite diagnostic motivates an additional channel check:
an early native reasoning transition can cause a much longer and wrong visible
answer. Report tokens before/after the reasoning boundary where observable,
visible-answer repetition and output-format compliance separately from quality.
A smaller reasoning channel alone is never treated as an efficiency gain.
