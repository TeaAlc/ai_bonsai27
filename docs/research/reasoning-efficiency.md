# Training-free reasoning efficiency study — November 11, 2026

## Result

**The requested 50% token reduction with at most 0.5pp quality loss was not
achieved.** Aggressive native budgets reduced generation and latency but
introduced observed mistakes. The compact instruction passed development with
a smaller benefit, then failed the single frozen holdout through a timeout.
No policy is accepted for a production default change. The deliverable is a
reproducible screening suite, opt-in experimental controls, measured failure
cases, and a risk-calibrated follow-up plan.

The follow-up [strategic reasoning proposal](strategic-reasoning.md) develops
the user's adaptive multi-path idea with Astra review. It specifies cheap exits,
optional targeted rescue, complete state retention and shared cost accounting;
it has no new performance measurements.

## Objective and acceptance

Reduce average token consumption by 50% and actual request latency, without
changing weights, while losing at most 0.5 percentage points of quality. The
conservative primary token metric is the ratio of summed **prompt + completion**
usage on identical tasks. Generated-token reduction is reported separately,
because it is the quantity most directly affected by shorter reasoning. Added
instructions, retries, trial answers, verifiers and routing calls belong in the
cost. A policy that saves thinking tokens but increases total cost does not pass.

The small suite is an iteration screen, not evidence of 0.5pp noninferiority.
Twenty paired tasks have five-percentage-point score steps. Equal aggregate
accuracy can hide a regression offset by a win, so paired losses are reported
separately. Even zero losses in twenty independent representative tasks gives a
one-sided 95% binomial loss-probability upper bound of about 13.9%. About 598
independent representative zero-loss tasks would be needed to put that bound
below 0.5%; this is still not a complete paired noninferiority design. Repeated
seeds on the same questions do not supply 598 independent tasks.

For long inputs, 50% total-token reduction can be impossible through decode
optimization alone: if unchanged prompt tokens exceed half of baseline total
usage, eliminating every output token still misses the goal. Cache hits reduce
prefill work, but are not a reduction in the reported prompt-token count.

## Schedule and decision rules

The requested deadline is November 11, 19:00 Europe/Berlin (18:00 UTC).
Work began around 14:01 local time. The reserved schedule is:

| Latest local time | Deliverable |
| --- | --- |
| 15:00 | Inspect local traces, official model guidance and pinned server support; research alternatives |
| 16:00 | Implement opt-in policies and a reproducible comparison of at most 20 minutes |
| 17:30 | Finish warmed development comparisons on the actual GPU |
| 18:15 | Freeze one candidate; run untouched holdout; obtain Miraculix review |
| 19:00 | Complete checks, document evidence and limitations, commit |

Do not change the default medium effort, MTP2, CUDA placement, cache types or
32,000-token context on the strength of a small screen. Prefer an opt-in policy
until the quality margin is supported. If the development screen fails, retain
the failure and report that the target was not established. Never tune on
holdout answers or count incomplete runs as successful comparisons.

## What the local traces show

The historical `results/reasoning-default-validation/` responses include repeated
answer drafting and individual word counting for approximately 70-word answers.
Completion usage varies from 230 to 2,753 tokens across those ten exchanges.
These are historical diagnostic traces, not new timing measurements. The
opportunity is to remove repeated polishing and overly exact interpretation of
approximate length requests while retaining necessary calculations and checks.

Initial one-request feasibility probes also showed that a strict five-word
thinking-step instruction could increase generation length. Those probes had no
excluded warmup and are not accepted performance comparisons. The warmed suite
below determines whether that observation transfers to useful improvements.

## Research findings and applicability

All results reported by the following papers are external results, not
measurements of Bonsai or this host. None establishes the requested quality
margin for this deployment.

| Approach and primary source | Mechanism | Assessment for this deployment |
| --- | --- | --- |
| [DeepConf](https://arxiv.org/html/2508.15260v1), [official implementation](https://github.com/facebookresearch/deepconf) | Local confidence windows filter reasoning traces; online generation terminates low-confidence samples before confidence-weighted voting. | Valuable when replacing an expensive many-sample ensemble. Its headline savings are relative to full parallel thinking, not the existing single Bonsai trajectory. Adding multiple samples here could increase both tokens and latency. |
| [Chain of Draft](https://arxiv.org/html/2502.18600v1) | Short notes, often a five-word target per intermediate step. | Cheap client-side experiment; no additional inference calls. Strict word constraints can themselves induce counting and restarts. Test a flexible compact instruction first. |
| [TALE](https://arxiv.org/html/2412.18547v2) | Reasoning prompts with estimated token budgets; budget elasticity means excessively small budgets can backfire. | A request-local budget is already supported by the pinned server. A separate LLM budget estimator would add latency and tokens; avoid it initially. Training-based variants are outside scope. |
| [ThinkLess](https://arxiv.org/html/2505.15684v2) | Insert an earlier end-of-reasoning token and regulate final-answer formatting. | Existing server budget transition is the lowest-cost available approximation. A fixed cutoff can interrupt an essential calculation. Keep the visible-answer completion allowance intact. |
| [DEER](https://arxiv.org/abs/2504.15895) | At reasoning transitions, score a trial answer and exit when confidence is sufficient. | More adaptive than a fixed budget, but trial decodes, cache branching and confidence computation must all be charged. Needs backend integration and calibration before a quality claim. |
| [REFRAIN](https://arxiv.org/html/2510.10103v1) | Detect reflection plus semantic redundancy; adapt thresholds with a sliding-window UCB controller and answer-only likelihood. | Promising follow-up for repeated self-check loops. Lexical triggers alone are unsafe: “wait” may mark a necessary correction. Semantic scoring and controller exploration introduce overhead and distribution dependence. |
| [Answer Convergence](https://aclanthology.org/2025.emnlp-main.904/) | Stop when answers stabilize; alternatively increase end-of-reasoning probability. | Requires charging repeated answer probes. Stable wrong answers remain possible. The supervised stopping component is excluded by the no-training requirement. |
| [Concise Thoughts / Constrained-CoT](https://arxiv.org/abs/2407.19825) | Prompt-level output constraints and correct-conciseness evaluation. | Supports separating brevity from correctness. Constraints should apply to redundant notes, not remove required explanations or output fields. |
| [Sketch-of-Thought](https://arxiv.org/abs/2503.05179) | Conceptual chaining, symbolic chunks or expert lexicons, selected by a router. | Symbolic arithmetic notes are an inexpensive prompt experiment. Its trained routing component is not a drop-in training-free implementation. Avoid using benchmark family labels as a privileged production router. |
| [OTBench / Pareto frontiers](https://arxiv.org/html/2610.13570v1) | Probe truncated prefixes to construct oracle stopping frontiers and compare routing, budgets and dynamic exits. | A useful evaluation framework and warning that overthinking is model/task dependent. Oracle knowledge of the earliest correct prefix is unavailable in production. |
| [Conformal Thinking](https://arxiv.org/html/2602.03814v2) | Calibrate confidence-based upper and lower exit thresholds against a selected risk loss, with finite-sample corrections. | The closest fit to an explicit quality budget. Requires a separate labeled calibration set, correction for threshold search, and a deployment distribution compatible with calibration. Its error-risk definitions must be adapted to paired quality loss; the paper is not a universal 0.5pp guarantee. |
| [SABER](https://arxiv.org/html/2608.27963v1) | Probe neutral and adversarial reasoning branches; combine answer agreement and confidence stability before exit. | More robust than confidence alone in principle, but several short branch probes may cost more than the short Bonsai traces they replace. Needs reusable prefix state and complete probe accounting. |
| [TRACE](https://arxiv.org/html/2604.17304v1) | Aggregate induced-answer consistency and confidence trajectories across several reasoning steps. | A useful signal design for future dynamic exits. Its reported accuracy differences of 1–2 points do not meet the requested 0.5pp margin. Repeated auxiliary answer probes add work. |
| [Plan-and-Budget](https://proceedings.iclr.cc/paper_files/paper/2026/hash/ae8d4084f418bb51575c2ca6c658a05b-Abstract-Conference.html) | Decompose a query and schedule budgets over subquestions. | Potentially useful for long composite work; planning overhead is unlikely to amortize on a short boolean task. All planning calls must be included. |
| [EAGer](https://proceedings.mlr.press/v306/scalena26a.html) | Branch only at high-entropy tokens and reallocate sampling compute. | Like DeepConf, savings against full parallel sampling do not imply savings against one existing trajectory. Label-aware RLVR results are not deployment results. |
| [Sonata / Adaptive Thinking](https://machinelearning.apple.com/research/adaptive-thinking) | Predict thinking necessity from prefill hidden states using an offline-trained adapter. | Excluded from today's implementation because it requires adapter training, even though the backbone weights can remain frozen. |
| [Reasoning Economy survey](https://arxiv.org/abs/2503.24377), [Efficient Reasoning Models survey](https://arxiv.org/abs/2504.10903) | Organize shorter reasoning, model compression and faster decoding methods. | Used to broaden the search. Distillation, RL, learned stopping heads, activation steering fitted on labels and weight changes are excluded here. |

### DeepConf in more detail

DeepConf's token confidence is the **negative mean of the top-k log
probabilities**, not simply the probability of the selected token and not
Shannon entropy. Windowed confidence measures include group confidence,
bottom-ten-percent groups, lowest group and tail confidence. Offline filtering
cannot recover tokens already generated. Online filtering uses completed warmup
traces to set a threshold, stops weak samples and aggregates surviving answers.

A possible single-trajectory adaptation would request an early answer when
calibrated confidence and redundancy signals agree. It requires independent
validation, actual top-k reasoning-token probabilities and overhead accounting.
The pinned server warns of incomplete OpenAI logprobs compatibility.
Self-reported confidence and another model's thresholds are unsuitable
substitutes.

### Other latency improvements

Keep visible-answer history but avoid replaying old `reasoning_content` in
multi-turn requests, as the official model guidance recommends. Reusing an
unchanged system prefix and prompt cache can improve prefill latency. Measure
prefill and decode separately. Neither is proof that generated tokens fell.
Streaming improves time to first displayed output, not the time to a completed
answer. MTP is already enabled; speculative draft acceptance can change with
more compact reasoning, so output tokens/s and server timing counters must be
reported rather than assuming token savings translate one-for-one to latency.
The repository's prior DFlash experiments are workload-specific; do not mix a
new draft backend into the prompt-policy comparison.

## Verified model and backend behavior

The [official model card](https://huggingface.co/prism-ml/Ternary-Bonsai-2-27B-gguf)
and [known issues](https://huggingface.co/prism-ml/Ternary-Bonsai-2-27B-gguf/blob/main/KNOWN_ISSUES.md)
recommend medium effort for shorter reasoning. `low` is not reliably shorter;
`high` is invalid. Small completion limits may consume the entire allowance
before any visible answer. The suite therefore keeps medium and 4,096 output
tokens for both policies, marks truncated replies as unsuccessful and never
disables thinking.

Pinned Prism revision `f13265492743209a0fbedc2a2781af3f5f0eab13`
[server-common.cpp](https://github.com/PrismML-Eng/llama.cpp/blob/f13265492743209a0fbedc2a2781af3f5f0eab13/tools/server/server-common.cpp#L1353)
accepts top-level `reasoning_budget_tokens` (also `thinking_budget_tokens`) and
`reasoning_budget_message`. A budget nested in `chat_template_kwargs` is ignored.
The runtime binary's `--help` confirms reasoning-budget support. The opt-in
policy uses a positive budget; zero is not treated as a supported way to turn
thinking off. Source URLs and downloaded-content checksums are retained in
`data/research/reasoning-20261111/source-inventory.json`.

## Implementation and comparison protocol

`tools/reasoning_policy.py` transforms an API request read from stdin. It copies
the input, preserves existing system instructions and adds a compact reasoning
instruction. Policies are `baseline`, `compact`, `draft`, `compact-budget`, and
`budget`, `concise`, and `checked-budget`. The budget-only policies add no system prompt;
`concise` uses a shorter instruction to reduce prompt overhead.
The checked variant changes the injected transition to request result and format
verification before a concise answer. This is a development-informed experiment,
not a demonstrated quality safeguard. Budget policies use the existing top-level
backend control; the utility
does not alter weights or server defaults. It does not retry automatically.
These are experimental policies, not a list of accepted optimizations; `draft`
and `compact-budget` have no completed warmed comparison in this study.

```bash
python3 -B tools/reasoning_policy.py --policy compact < request.json > compact.json
curl --fail-with-body http://127.0.0.1:8080/v1/chat/completions \
  -H 'Content-Type: application/json' --data-binary @compact.json
```

Run LLM-only experiments with the existing prepared image:

```bash
BONSAI_IMAGE_ENABLED=0 BONSAI_CONTAINER_NAME=bonsai-reasoning-study \
  BONSAI_PORT=8090 BONSAI_BIND_ADDRESS=127.0.0.1 ./run.sh
bash tests/run-reasoning-benchmark.sh \
  --container bonsai-reasoning-study --base-url http://127.0.0.1:8090 \
  --candidate compact --split dev --output results/reasoning-study/compact-dev
```

The default comparison now contains 60 tasks per policy: 20 easy, 20 medium
and 20 hard, each with six coding tasks. The [difficulty protocol](reasoning-suite.md)
specifies five source families, MATH levels, structural rubrics, 15 excluded
family/tier warmups and separate 60-task dev/holdout splits. Request-policy
comparisons make 150 outer calls; controllers add two explicit formal warmups.
The historical measurements below used `--fixtures tests/reasoning-data/cases.json`:
20 tasks per policy, five each from GSM8K, BBH, ARC-Challenge and HumanEval,
with four warmups per policy (48 calls). These archived results are not new
60-task measurements. AB/BA order alternates, temperature is zero, seed is 4711 and
`cache_prompt` is false to avoid favoring the second policy. Cache counters are
still saved. Model, executable, image, container, arguments, CUDA capability,
raw request/response, server logs, code assertions and UTC GPU telemetry are
bound by SHA256 evidence. Run the audit with:

```bash
python3 -B tests/reasoning_benchmark.py --audit results/reasoning-study/compact-dev
```

For reproducible audits after future code changes, run the saved runner with
its saved imports (available in later runs):

```bash
python3 -B results/reasoning-study/compact-dev/source-snapshot/tests/reasoning_benchmark.py \
  --audit results/reasoning-study/compact-dev
```

This checks historical request policies and grading with the captured code.
HumanEval audit reconciles the recorded restricted-container assertion result;
it does not execute generated code again or claim a fresh inference pass.

The shell supervisor stops the owned process group at 1,190 seconds and forces
termination five seconds later. The client's cooperative deadline is 1,180
seconds through that wrapper (`--deadline-seconds` cannot exceed 1,200).
This outer ceiling covers the client process group, including hung identity
capture, HTTP trickle responses, grading and finalization. It does not guarantee
that a remote server cancels a non-streaming decode after client disconnect.
The runner checks `/slots` before starting and records final slot state; a new
comparison requires an idle server. After an interrupted run, inspect remote
work and owned coding-container cleanup before continuing. A per-request
timeout defaults to 60 seconds.
Interrupted, timed-out, truncated or source-mutated runs
remain incomplete; no successful performance claim is made from their subset.
Standard-answer mistakes still count as quality failures, not infrastructure
exclusions. A native reasoning cutoff can move unfinished work into the visible
answer; reduced reasoning-token counts alone do not establish saved compute.
Injected budget-transition text and all visible continuation tokens count in
actual API completion usage. The configured budget is not identical to the
retokenized reasoning count, which can include transition text and different
tokenization boundaries. HumanEval code executes only in the existing
restricted Python container with its trusted assertion harness. The Python grading image must
already exist locally; its identity is captured before inference. No generated
Python executes on the host. The Python runner itself creates no bytecode caches.

Selection is deterministic SHA256 ordering of dataset IDs using a fixed seed,
without inspecting model outcomes. The development split is reused while
comparing policies, so it is not an unbiased final score. Forty-four selected
cases contain separate warmup, development and holdout splits. Source revisions, full source-download
checksums and licenses are included. The builder verifies a separate pinned
`sources.json` manifest before parsing inputs or overwriting a fixture. Rebuild
from the files named in
`tests/reasoning-data/cases.json` using `tests/build-reasoning-cases.py`.
These are benchmark-derived subsets with zero-shot format instructions, not
official full benchmark scores. They do not cover vision, long-context tasks,
tool use, multilingual production traffic or unconstrained writing quality.

Reports separate actual prompt, completion and total usage. Reasoning counts
prefer actual API counters and otherwise use explicitly labeled server
retokenization estimates. They are a subset of completion usage and are never
added on top. Unknown cache/memory counters remain unknown. Wall throughput is
completion tokens divided by HTTP elapsed time; raw server decode timings stay
separate. The small-sample p95 is descriptive and unstable.
`screen_gate_passed` means
a complete paired screen, zero observed regressions, at least 50% total-token
savings and lower summed HTTP latency; it does not certify the 0.5pp margin or
authorize a production default change.

## Miraculix feedback

Miraculix reviewed the developed concept using Astra at medium reasoning. The
review recommended two principal candidates (compact notes; compact notes plus
a budget), accounting for all prompt/scoring/retry costs, and a frozen untouched
holdout. It emphasized paired regressions, the inability of a tiny suite to
prove a 0.5pp margin, and measuring latency rather than inferring it from tokens.
A second review of the implementation identified missing hard timeout coverage,
failed-request accounting, plan/grade reconciliation and source-pin verification.
The shell supervisor, explicit incomplete-run gate, failed-request records,
expanded evidence audit and separate source manifest address those findings.
The reviewer also recommended a budget-only development comparison to isolate
prompt overhead. The final feedback round identified percentage-unit ambiguity,
archived audit versioning and remote request cleanup. The final runner records
a grader version and idle boundaries. The candidate is frozen before a single
holdout comparison. No holdout responses were supplied to Miraculix.

## New measurements and decision

No paper's reported reduction is a prediction for this model. The original
`compact` development comparison completed all 48 requests: 20/20 correct for
both policies, 7,627 → 5,514 completion tokens (27.7% saved), 9,750 → 8,797 total
tokens (9.8% saved), and 135.50 → 117.10 summed HTTP seconds (13.6% saved).
The additional instruction cost 1,160 prompt tokens across the 20 measured
requests. These are warmed WSL2 RTX 5070 Ti Laptop measurements, not an
extrapolation to Linux or other GPUs.

The first budget-64 run was interrupted by a daemon restart after 43 requests.
It remains incomplete, with no accepted performance comparison. One retained
development response nevertheless exposes a concrete failure: BBH date task
120 computes October 16, 1924 correctly but emits choice C rather than A.
The unforced baseline emits A. This motivated a generic verification transition
for a separate development candidate, not a special-case answer correction.

The complete checked-budget-32 comparison retained the full 48-call evidence:
20/20 baseline versus 19/20 candidate; 7,627 → 3,219 completion tokens (57.8%
saved), 9,750 → 5,342 total tokens (45.2% saved), and 135.50 → 64.41 summed
HTTP seconds (52.5% saved). The native cutoff made BBH boolean task 6 incorrect.
This five-percentage-point observed loss rejects the candidate despite its
generation and latency improvements. The 50% total-token criterion also fails.

The complete checked-budget-128 development comparison also lost one task:
20/20 → 19/20, with HumanEval/113 failing its trusted assertions. It saved 40.0%
of completion tokens, 31.3% of total tokens, and 35.7% of HTTP time. It is rejected
for quality. The generous budget preserved the earlier short boolean/date
answers but still interrupted a needed code interpretation.

The shorter `concise` instruction also failed the full development screen: its
last HumanEval task exceeded the 60-second request timeout. The entire run is
incomplete, including an explicit failed-request row with unknown usage. Its
apparently good partial reductions are not accepted results.

The excluded compact GSM warmup answered “50%” for a percentage question whose
reference is “50”. The first strict numeric grader rejected that representation.
Before later comparisons, normalization was narrowed to permit a trailing `%`
only when the question asks about percentages. The original report and raw
artifacts are unchanged; the audit reproduces the original grading rule.
Miraculix then found that merely mentioning a percentage in a story was too
broad a unit test. Grader version 2 accepts `%` only for explicit “what/how
percentage/percent” questions. Regrading measured non-code responses from all
three complete development runs with version 2 changed no pass/fail outcomes.
`development-regrade-v2.json` records this separate check; archived reports are
not rewritten.

The selection rule was frozen before opening holdout responses: eligible
policies must complete development without paired regressions and with lower
HTTP latency; compare their total tokens, then test one candidate once. Only
`compact` qualified. The frozen holdout failed on HumanEval/163 at the 60-second
request timeout, after 43 of 48 planned requests. It is incomplete and has no
accepted token, latency or final accuracy comparison. There is no second
holdout attempt or post-holdout policy tuning in this study. The original
development benefit therefore does not establish a reliable general speedup.

The final slot check correctly reported remaining server work after client
timeout. The owned `bonsai-reasoning-study` container was stopped at 14:49 local
time, and no containers remained running. Three complete comparisons took
329.3, 247.7 and 281.0 seconds including their excluded warmups and evidence
collection. Both timeout runs also returned within six minutes; the daemon
interruption is a separate infrastructure failure.

Compact measurement metadata, report/index hashes, image/model identities,
freeze decision and cleanup are retained in
[`measurements.json`](../../data/research/reasoning-20261111/measurements.json).
The raw local evidence is under `results/reasoning-20261111/` and is excluded
from Git. These metadata preserve recorded measurements; their presence does
not imply a fresh runtime pass on another machine.

## Validation and scope

Seven new unit tests cover request preservation, native budget controls, strict
answer grading, paired totals, incomplete-run gates, source-pin rejection and
evidence reconciliation. All pass. The fixture builder reproduces the committed
selection byte for byte. Python AST parsing, shell syntax and diff whitespace
checks pass. The three complete runs pass the expanded evidence audit; both
available archived source runners also audit their own complete evidence.
All three incomplete runs are rejected by the audit.

The full offline regression invocation stops on the previously documented
`test-image-service.py::test_modes` mismatch: it expects image generation to be
disabled while shared defaults enable it. All remaining fixture programs were
then run individually. The other previously documented failure remains
`test-backend-prepare.py`, whose temporary repository lacks
`data/image/model_cache.py`. Across the regression list, 36 fixture programs
passed and those two failed. Shared native/package/configuration/evidence/
comparison and worker-supervision checks passed. No unrelated default or fixture
was changed to hide these failures. Logs are retained with the local evidence.

There are no runtime, image, weight, GPU placement or default-setting changes.
Experiments used the existing image
`sha256:38466d302ebaf04761d38df0c3a7bd700642e836778ca2c634f83e55692241af`;
no new image build, publication or release tag is claimed.

## Next stage if today's screen misses the target

1. Collect a separate representative calibration set, including long reasoning,
   option mapping, code, multilingual prompts and the historical drafting loop.
   Keep task-level dependence separate from repeated seeds. Predeclare paired
   regression loss, latency and total cost, then reserve a final evaluation set.
2. Instrument the pinned backend to expose normalized top-k reasoning-token
   probabilities and cheap rolling-window summaries. Check these against a
   small reference implementation. Measure the overhead with confidence logging
   enabled and disabled before interpreting savings. This requires a new image
   build and actual CUDA API validation; it is not part of today's client utility.
3. Add a single-trajectory early-answer transition at semantic checkpoints, with
   a minimum useful reasoning prefix, answer-consistency evidence and a maximum
   budget. Preserve branch state so probes do not repeatedly prefill the prompt.
   Confidence alone cannot distinguish confident mistakes. Redundancy alone can
   confuse a necessary correction with wasted work.
4. Calibrate thresholds using a risk-control procedure inspired by Conformal
   Thinking, including finite-sample correction for threshold search. Charge all
   answer probes, confidence scoring and fallback work. Do not use gold answers
   to select exits at serving time. No weights or stopping adapters are trained.
5. Evaluate the frozen controller on untouched tasks and production-shaped
   prompts. Accept only if paired quality loss is supported within 0.5pp and
   complete-request latency improves. A 50% reduction in reasoning alone does
   not meet a 50% total-token objective. If no feasible operating point exists,
   report that tradeoff rather than claim a guarantee.
