# Synthetic development suite for reasoning termination

This suite contains 60 newly authored tasks, separate from the original benchmark
fixtures. It is deliberately in-sample development material. Its purpose is to
expose premature stopping, needless continuation, repairable mistakes, and failed
answers at the generation limit without consuming further original benchmark data.
The first reference cohorts have completed on WSL and an RTX 4070 Ti Super VM.
These deliberately challenging synthetic tasks are a separate development mix;
their scores must not be substituted for original-benchmark results.

| WSL reference | Full passes /60 | All generated tokens | Summed task seconds |
|---|---:|---:|---:|
| baseline | 44 | 120,379 | 2,626.268 |
| bounded-delimiter | 40 | 122,844 | 2,852.768 |
| bounded-fallback-margin12-128 | 40 | 111,713 | 2,586.686 |
| bounded-punctuation-grace | 40 | 128,316 | 2,974.777 |

| SM89 VM reference | Full passes /60 | All generated tokens | Summed task seconds |
|---|---:|---:|---:|
| baseline | 45 | 142,551 | 1,304.682 |
| bounded-delimiter | 40 | 140,960 | 1,307.375 |
| bounded-punctuation-grace | 41 | 148,004 | 1,368.045 |

Each arm retains six excluded warmups and every measured task. All execution
audits pass with known generated usage. Complete prose quality combines two
independent initial reviews and consensus frozen before policy unblinding;
exact task/answer hashes can reuse frozen grades. Reviewers had prior operational
context, so these are not fully blind or independent holdout results. Software
uses unchanged private tests in restricted containers. Normal completion is
not correctness. Separate finalized quality summaries supersede the raw
inference reports' historical pending-quality fields without rewriting them:
[WSL quality](../../data/research/synthetic-reasoning-20261113/quality-summary.json)
and [SM89 quality](../../data/research/ada-reasoning-sm89-20261113/quality-summary.json).
The [SM89 boundary-grace assessment](../../data/research/ada-reasoning-sm89-20261113/boundary-candidate-quality-summary.json)
retains the complete additional candidate review and unchanged executable checks.

Neither optimized reference preserves quality on this mix: WSL loses 6.67
percentage points and SM89 bounded loses 8.33 points. The candidate
`bounded-punctuation-grace` loses four baseline passes on SM89 while increasing
tokens and time. WSL also loses four baseline passes and increases tokens and time. No
promotion or 50% saving is established. Sequential timing is descriptive;
WSL and SM89 are different runtime/backend cohorts, not a hardware-only
comparison. The WSL reference takes more than the initial twenty-minute
screening wish; this expanded synthetic stress suite uses its explicitly
documented separate ceiling, without dropping slow tasks.

## Separate sixteen-task concision component

An actual-tokenizer audit of annotated optional answer suffixes estimates
5.03%/8.61% of baseline all-generated tokens as removable on WSL/SM89. Removing
the largest annotated suffix leaves4.58%/4.13%. These descriptive opportunities
activate a predeclared5%/3% component gate; they are not achieved savings.

The subsequent component contains16 newly authored development tasks,8 easy
and8 hard, including8 software cases. It is neither a subset nor an extension
of the original60/120 benchmark and cannot enter their leaderboard. Its fixed
instruction requests every required part once and omits unsolicited additions.
Both arms use8192 completion tokens, medium thinking, no retries or judges,
six excluded warmups and a1200-second arm ceiling. The system instruction can
change reasoning as well as visible answers.

| SM89 component arm | Full passes /16 | Generated tokens | Task seconds | Final caps |
|---|---:|---:|---:|---:|
| baseline |9|32,866|299.319|0|
| final-concision |10|68,720|732.648|5|

This screen is rejected: two previously solved tasks become failures and new
mandatory-criterion losses occur, while tokens increase109.09% and task time
144.77%. All16 tasks remain in each total. Full grading combines independent
prose reviews and frozen executable checks with mandatory manual software
criteria. Baseline software is5/8 functional but4/8 full-specification; its prefix
evaluator incorrectly accepts a sole operator, a blind spot of the unchanged
assertions caught by the predeclared manual review. Candidate software is4/8.
The [verified component summary](../../data/research/ada-reasoning-sm89-20261113/final-concision-component-verified-v2-summary.json)
retains paired quality changes and checksum bindings.

Post-run actual-runtime retokenization estimates reasoning24,017→65,586 and
visible8,801→3,101 tokens. Five capped answers partly cause the apparent visible
reduction. Separate-text tokenization leaves small boundary residuals and is
diagnostic only; API completion usage is counted once. Sequential development
timings include disclosed light operational activity and are not quiet reverse repeats.

The WSL baseline completes16 tasks at35,783 generated tokens and838.758 task
seconds. Its candidate times out within the frozen1200-second envelope:11
responses return, including four explicit caps, before the twelfth request
times out; four tasks are unissued. Known returned measured usage is38,942,
already above the full baseline total; candidate total cost remains null.
There is no full16 quality/time/token comparison or selected-subset result.
All143 indexed files verify, while the complete audit correctly rejects the
incomplete arm. The [incomplete-run summary](../../data/research/synthetic-reasoning-20261113/wsl-final-concision-incomplete-summary.json)
binds this failure and a separately retained later idle observation.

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
restricted container. This validates the executable fixtures; the separately
graded model results are reported above. Checksums and per-program results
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

The identified synthetic inference wrapper runs the full fixture and its six
excluded warmups, saving raw requests and responses for every attempt, source
snapshots, runtime identity, actual usage, task timings and GPU telemetry:

```bash
tests/run-synthetic-reasoning-benchmark.sh --policy baseline \
  --output results/synthetic-reference-example
python3 -B tests/synthetic_reasoning_benchmark.py \
  --audit results/synthetic-reference-example
```

Its default API is `http://127.0.0.1:8090` and identified container is
`bonsai-reasoning-followup-dev`; override both explicitly for another approved
LLM-only runtime. Supported frozen references are baseline, bounded-delimiter,
bounded-fallback-margin12-128, and the registered experimental
bounded-punctuation-grace controller, with medium reasoning, temperature0,
seed4711 and8192 completion tokens per attempt. The synthetic suite ceiling is
7200 seconds and the shared task-generation deadline is240 seconds. These
limits do not alter original benchmark wrappers. A returned cap is retained
and the suite continues. An unknown in-flight cost aborts the cohort; it is
never replaced with a guessed charge or a hidden retry. Auditing checks execution
integrity and accounting, not substantive correctness. Normal finish and
nonempty reasoning are separate diagnostics.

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
