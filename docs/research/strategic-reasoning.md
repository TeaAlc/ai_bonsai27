# Adaptive reasoning with retained alternative paths

Design proposal, November 11, 2026. This extends the
[measured reasoning study](reasoning-efficiency.md). It incorporates a dedicated
brainstorming round with Miraculix (Astra, medium). **The stateful controller
below has not been implemented or measured.** The separate
[API cascade prototype](strategic-reasoning-prototype.md) implements a narrower
first step with charged independent requests. No runtime defaults or weights
change. Numeric scheduling values below are experimental starting
points, not calibrated quality thresholds.

## Recommendation

Start one unchanged baseline trajectory. Observe it cheaply. Return early only
when a separately calibrated exit rule supports that decision. Open one
alternative when there is a specific unresolved assumption and evidence that
exploring it is worth more than continuing the incumbent. Keep the other path
paused, with its complete state intact. Allocate the next short chunk to the
most useful action; do not advance every retained path on every round.

The alternatives are **continue, probe, branch, switch, return, or fall back**.
The controller must distinguish answer readiness from relative path ranking.
Being better than another incomplete path is not sufficient to answer.

The central hypothesis is that cheap exits on many requests can finance rare
search on difficult requests. Search itself is not the main source of token
savings against one baseline trajectory. It may preserve quality when an
aggressive early-exit policy would otherwise make a mistake.

```mermaid
flowchart TD
    A[One baseline path] --> B[Observe confirmed tokens from the start]
    B --> C{Completed candidate with sufficient evidence?}
    C -->|Yes: calibrated exit| D[Return required answer]
    C -->|No| E{Concrete unresolved alternative worth exploring?}
    E -->|No| F[Continue the same path]
    E -->|Yes and resources fit| G[Pause incumbent and open one challenger]
    G --> H[Check evidence and allocate one short chunk]
    H --> C
    F --> B
    H -->|Insufficient evidence or failed search| I[Resume untouched baseline]
```

## Cost feasibility before search

The user's illustrative schedule spends `3*256 + 2*128 + 256 = 1280` generated
tokens before final answers or scoring. That can be sensible for a problem
whose normal trajectory costs several thousand tokens. It is already much more
expensive than the observed mean baseline completion in the current mini suite.

The completed `compact-dev` baseline in
[`measurements.json`](../../data/research/reasoning-20261111/measurements.json)
has these per-task means across 20 measured requests:

| Quantity | Tokens |
| --- | ---: |
| Prompt, actual API usage | 106.15 |
| Completion, actual API usage | 381.35 |
| Total, actual API usage | 487.50 |
| Reasoning, server-retokenization estimate | 275.65 |
| Completion minus estimated reasoning | 105.70 |

Halving the measured total gives 243.75 tokens per task on average. With the
same prompt, only 137.60 tokens remain for **all** completions: successful and
discarded reasoning, probes, judges, and the final answer. If the non-reasoning
completion portion also stays unchanged, only about 31.90 tokens remain for
reasoning, an estimated **88.4% reasoning reduction**. The decomposition is an
estimate, includes tokenization/boundary effects, and is not an exact visible
answer token counter. The actual total-token arithmetic does not depend on it.

This is a feasibility calculation on the existing small screen, not a universal
length limit. A production distribution with longer redundant reasoning could
have much more headroom. We must also measure completion savings and latency
separately; neither silently replaces the total-token objective.

The later frozen sixty-task native baseline changes the measured distribution:
830.30 mean actual total tokens, 114.27 prompt, 716.03 completion, and 561.35
estimated reasoning tokens. Even there, halving total usage while preserving
the other costs requires about **74.0% less reasoning**, before any search
overhead. Ideal deletion of all estimated reasoning in the ten longest cases
would save only 41.1%; at least eighteen cases would need to change in that
unrealistically generous scenario. These are retrospective bounds, not a
length predictor or achieved savings. The baseline includes two capped failures
and three other incorrect answers; it is not a correct-answer efficiency
frontier. Inputs and arithmetic are checksum-bound in
[`stratified-feasibility.json`](../../data/research/strategic-20261111/stratified-feasibility.json).

The earlier twenty-task data give a separate idealized bound: removing **every**
estimated reasoning token from only the five longest reasoning cases saves at
most 32.3% of total usage; doing so for the ten longest saves at most 44.9%.
Even deleting all estimated reasoning from the twelve longest cases is
insufficient; at least 13 cases would have to be affected in the idealized
scenario. Seven individual cases
already have an estimated unchanged prompt/non-reasoning floor above half of
their own total. Thus a blanket per-request half-cost cap is unsuitable, and
trimming only a few extreme loops cannot meet the aggregate target here.
These generous bounds assume zero quality loss and zero controller overhead;
they are not achieved savings. The checksum-bound inputs and calculations are
retained in
[`strategic-feasibility.json`](../../data/research/reasoning-20261111/strategic-feasibility.json).

For a simple illustrative population with identical baseline costs, let `q` be
the early-success fraction, `r` its relative complete cost and `h` the extra cost
before a full fallback. Then:

```text
expected cost / baseline cost = q*r + (1-q)*(1+h)
```

With `r=0.30` and `h=0.10`, at least 75% early successes are needed to halve cost.
This is algebra, not a forecast. Real reporting must use sums of actual costs
on all tasks, because easy and difficult baseline costs differ. No request can
observe its counterfactual full-baseline length at serving time.

## Research that directly informs the design

These are external methods, not measured improvements on this deployment:

| Primary source | Relevant mechanism and limitation |
| --- | --- |
| [Parallel-Probe, February 2026](https://arxiv.org/html/2602.03845v1), [code](https://github.com/zhengkid/Parallel-Probe) | Training-free control of width and depth using periodic intermediate answers, stable consensus and deviation-based pruning. Its savings are against majority-voting parallel thinking. Our narrow search borrows the control problem, but would not discard a dissenting path merely for disagreeing with correlated siblings. |
| [BOSS, October 2026](https://arxiv.org/html/2610.26383v1) | A shared prompt-plus-completion ledger governs returning, generating candidates, and adjudicating existing answers. Generation and judging compete for remaining budget. Its fixed-cap results are not proof of minimum mean cost or a 0.5pp quality bound for Bonsai. |
| [First Finish Search](https://arxiv.org/html/2505.18149v1) | Training-free parallel sampling that returns the first completed trajectory. Useful as a latency-oriented comparison, but launching several samples costs tokens and fastest completion is not a correctness certificate. |
| [DISC](https://disc-search.github.io/) | Adaptive decomposition changes reasoning segment sizes and prioritizes uncertain parts. A motivation for local assumption-level branching rather than restarting every solution from the beginning. Its search results do not establish our single-baseline target. |
| [CODA](https://arxiv.org/html/2603.08659v1) | Difficulty-dependent compute allocation is relevant conceptually, but this method uses group-based reinforcement learning. Excluded as a deployable technique under the no-weight-training requirement. |

The original study documents the confidence and early-exit references, including
[DeepConf](https://arxiv.org/abs/2508.15260),
[DEER](https://arxiv.org/abs/2504.15895) and
[Conformal Thinking](https://arxiv.org/abs/2602.03814).
They motivate candidate signals and calibration; none supplies a universal
probability that a Bonsai prefix is correct. No additional learned verifier,
router, embedding model or stopping head is assumed here.

## Controller state and actions

For each request retain the incumbent path, optional challenger, best completed
candidate, shared ancestry, exact costs and deadline. Maintain an untouched
continuation state for the main path until a calibrated decision commits to a
different answer. Observational checkpoints must not inject prompts into it.

Each path records its parent checkpoint, unresolved assumption, confirmed token
position, complete backend state, candidate answer if available, verification
results, last progress event, confidence summaries, and resources consumed.
An answer probe runs from a disposable copy. A probe that has been forced into
answer mode must not replace the original thinking state after a failed check.

| Action | When to consider it | What must be charged |
| --- | --- | --- |
| Continue one path | New useful work is occurring, or neither exit nor branch is justified | Confirmed new reasoning and actual compute |
| Probe an answer | There is an answer candidate or a semantic completion point, and a probe could change the next decision | Probe tokens, transition tokens, forward work and state copies |
| Open one challenger | A concrete alternative exists and a calibrated gate favors it over spending the same budget on the incumbent | Alternative instructions, new tokens, replay if required, extra state |
| Switch | New evidence favors the paused path enough to justify restore and another chunk | Restore, any recomputation, new tokens |
| Return | A completed candidate satisfies the exit and output-contract gates | The complete final response, including any required explanation |
| Resume baseline | Evidence is insufficient, search fails, or the controller is out of its calibrated domain | All exploration already spent plus the remaining baseline work |

Do not force a baseline that is naturally finishing to consume its remaining
chunk. Do not interpret an observation checkpoint as `reasoning_budget_tokens`:
the existing native budget changes generation by asking for an answer; a true
pause must preserve unfinished reasoning without that transition.

## Initial scheduling policy

The following is a deliberately small first experimental configuration:

| Parameter | Starting proposal | Adaptation |
| --- | --- | --- |
| Initial width | One path | Increase to two only through the branch gate |
| Retained width | At most two reasoning paths | Includes the fallback state; reserve state for a disposable probe separately |
| Passive observation | From the first confirmed token | Detect directly checkable candidate/contract events without an extra model call |
| Scheduled reconsideration | At 64 confirmed reasoning tokens, then 128 and 256 | These are fallback scheduling points; never delay a supported earlier exit until 64 |
| Chunk sizes | 32, 64, 128 or 256 tokens | Smaller near a disputed decision or possible completion; larger during useful uninterrupted work |
| Semantic alignment | Prefer the next completed step within 16 additional tokens | At the hard resource limit, pause safely even in mid-step; never exceed the ledger to seek a boundary |
| Challenger seed length | One 64-token chunk | Extend only if useful; no compulsory equal-length round |
| Answer probes | At most two before fallback in the first experiment | At most 32 generated tokens each for short-answer tasks; otherwise disable this probe form |
| Switching stages | First experiment: choose once after the challenger seed; later variant: at most two additional path changes | Every physical restore, including initial challenger evaluation and final fallback, is charged; fallback disables further search |
| Third reasoning path | Disabled | Evaluate later only if two-path rescue has demonstrated value |
| Answer allowance | Retain the benchmark's 4096-token per-response completion cap | Internal scheduling limits do not permit truncating required output; aggregate request cost is separate |

Waiting for 64 reasoning tokens on every task would already exceed the estimated
31.90-token mean reasoning allowance above, before any probes. Event-driven
recognition before the first scheduled checkpoint is therefore essential to the
50%-total hypothesis on this suite. The event detector itself must be profiled.

The numbers are scheduling hypotheses, not instructions to shorten all answers.
A 32-token answer probe is inappropriate for a function implementation or a long
requested explanation. Such requests need output-aware scheduling; a failing
short probe cannot be counted as a complete valid answer. Required checks and
answer content take priority over apparent savings.

An easy request can finish naturally before 64 tokens, or pass an early-answer
gate on a directly available, checkable candidate without a probe or challenger.
If a candidate needs a short probe, that cost remains included. A productive
request can keep extending
the same trajectory in 128/256-token chunks. An uncertain request gets one
focused challenger, while the incumbent stays paused. Only the chosen path is
extended next. A failed challenger triggers a return to the preserved baseline,
not a fresh uncharged baseline request.

Growing chunks reduces scheduling overhead; shrinking them near a real decision
reduces wasted work. Repeated low-confidence windows alone do not justify smaller
chunks forever. Charge every switch and use hysteresis: require new evidence
and a meaningful expected advantage before switching, then let at least one
chunk finish. Retention is not an obligation to spend more on a path.

An illustrative **later switching variant**, not a measured or recommended
fixed schedule, makes the user's proposal concrete:

| Event | Action | Aggregate reasoning generated so far |
| --- | --- | ---: |
| No supported candidate yet | Advance A by 64, then another 64 while it makes progress | 128 |
| A exposes a specific unresolved premise | Keep A at 128; construct B from an available earlier checkpoint and advance B by 64 | 192 |
| B is inconclusive; A has a more useful next step | Restore A and advance it by 64 | 256 |
| New evidence changes which assumption is plausible | Restore B and advance it by 128 | 384 |
| B now has an answer candidate | Verify that claim; exit only if the separate exit gate passes | At least 384, plus any generated check/answer tokens |

The two post-seed changes here are B-to-A and A-to-B. If new evidence never
appears, keep the productive path rather than follow the example mechanically.
Any alternative-prompt tokens, rebuilt prefix, probes and final answer are
additional cost. With the currently observed mean baseline completion this
example is already too expensive to be a general savings policy. It could be
worth testing only where calibrated evidence predicts a long expensive path
or rescues an otherwise unreliable early exit. No such predictor is currently
validated. The first experiment uses only the once-after-seed selection; the
two-switch variant must earn its complexity in a separate comparison.

## Which evidence selects the next action?

Use evidence in layers rather than an arbitrary weighted truth score:

1. **Output contract.** Are requested fields present? Does the selected option
   label match the result the solution itself computed? Is generated code
   syntactically valid? These checks detect specific errors, not general truth.
2. **Task-derived verification.** Check a calculation by substitution, a date by
   an appropriate calendar library, or code against supplied examples. Only
   constraints available in the request may inform runtime selection. Hidden
   benchmark tests and gold answers are evaluation-only. Untrusted code keeps
   the repository's restricted execution environment.
3. **Specific contradiction.** Ask whether one disputed assumption survives a
   counterexample or an alternative derivation. Prefer a targeted check over
   “rate this reasoning from 1 to 10.” A failed partial test can refute a
   candidate; passing examples cannot certify arbitrary code or a whole proof.
4. **Answer stability and diversity.** Record whether distinct methods agree,
   whether a candidate changes after relevant work, and whether two candidates
   merely inherit the same premise. Agreement is supporting evidence, not an
   independent-sample confidence bound.
5. **Cheap model signals.** Track normalized top-k probability summaries,
   window trends, repetitive structure, unresolved corrections and progress.
   These inform continuation/branch scheduling only after calibration. A
   temporary confidence decrease can mark a useful discovery rather than an
   unpromising path. Mathematical notation, rare names and verbosity confound
   naive likelihood comparisons.

For the cheapest maturity decision, look for a **specific witness**, not a
universal confidence score: for example a candidate for a directly parseable
arithmetic expression that a restricted evaluator can independently verify,
or an output-schema obligation that can be checked exactly. Only checks that
cover the relevant requested claim can support that claim. Format compliance,
valid code syntax or matching a few examples alone cannot certify correctness.
If a complete answer candidate is already present and satisfies the calibrated
exit gate, reuse it; do not generate it a second time solely for scoring.
Open-ended semantic adequacy often has no such cheap witness and must stay on
the baseline unless another exit rule has been validated.

The natural end-of-reasoning token's probability, when available from the
existing target-model forward pass, is a candidate passive signal. It is not
the probability that the task has been solved. Validate it with actual early
answers before using it to exit. Computing full top-k summaries, sorting logits,
transferring them to the host or serializing them can be expensive; prefer small
backend summaries and measure the overhead. If additional forward passes are
needed to score accepted MTP tokens, charge them rather than calling the signal
free. Fix whether probabilities are taken before or after sampling transforms
and calibrate on exactly that definition.

For an initial confidence instrumentation experiment, collect the statistic
defined in the original study with `k=20`, plus short 32-token and longer
128-token windows, only where sufficient confirmed tokens exist. These are
measurement settings, not validated stop thresholds. Compare a path with
calibration examples at similar progress points and output regimes, rather
than rank a 64-token challenger against a 512-token derivation by one raw mean.
Look for persistent changes across windows; do not react to one unusual token.
Early witness-based exits do not wait for these windows. Token n-gram repetition
is a cheap redundancy flag, but semantic equivalence is a harder question; an
extra LLM equivalence judgment must be explicitly costed.

“I am confident” is not an early-exit gate. Neither is high likelihood by itself.
Raw sequence log probability unfairly penalizes long paths; a short confident
mistake may beat a correct derivation under that score. Normalize and calibrate
signals against the actual action, not against a general claim of correctness.

A main trajectory at temperature zero and a clone with the same state need not
diverge. A challenger must explore a named alternative, or use a separately
evaluated sampling configuration. Different seeds do not matter for a fully
greedy continuation. Branch at the earliest disputed assumption; spawning two
descendants after a wrong assumption mostly repeats that error. Shared ancestry
must be logged, and correlated siblings must not become independent votes.

Branch only from an actually available state checkpoint. If the disputed premise
precedes the oldest retained checkpoint, either charge its complete rebuild or
decline to branch. Token history is not a retained GPU state. Two retained
reasoning states mean **the unchanged main trajectory and one challenger**;
recursive branching from a new incumbent is disabled in the first experiment.
Any earlier checkpoint retained to enable a fork is another GPU allocation and
belongs in the capacity ledger until it is released.

Do not destroy the weaker path simply because its current score is lower.
Pause it. Destructive pruning needs a concrete disqualifying result, or a
separately calibrated dominance rule. If the fallback path still has to be
retained, opening another branch requires spare GPU state; it cannot silently
evict the fallback or spill it to CPU.

## Separate the decision gates

**Exit gate:** Is returning this completed candidate now supported within the
allowed regression risk? A format pass alone is insufficient. Unknown or
out-of-domain evidence means no optimization-induced exit.

**Branch gate:** Is there a concrete alternative and evidence that investigating
it is preferable to continuing the incumbent? A low confidence value without a
useful alternative is not enough. Branching also needs cost and GPU capacity.

**Allocation gate:** Which path, probe or check offers the largest plausible
improvement per incremental cost? Conceptually:

```text
action value = expected improvement in final correctness
               - token_price * incremental tokens
               - latency_price * incremental time
```

The expectation is unknown initially. Obtain conservative action-conditioned
estimates from a separate calibration set with actual counterfactual rollouts.
Use a few predeclared evidence buckets and threshold choices; do not train a
reward model or invent numerical success probabilities from logprobs. Sparse
or unobserved states use the baseline action. Include switching and probe cost
in the action comparison. The formula is an objective, not an implemented
optimal policy or a bandit guarantee for correlated nonstationary paths.

**Budget gate:** Before an action, reserve its worst-case token cost, bounded
runtime and required answer/fallback capacity. A soft target for mean savings
is distinct from a hard emergency limit. A 50% mean target does not require
every hard request to cost half its baseline. Conversely, restoring the
baseline after failed exploration can exceed baseline cost; account for that
explicitly. If a quality-preserving fallback and a strict hard savings cap
cannot both fit, record the conflict rather than claim both guarantees.

**Pruning/switch gate:** A wrong parse or verified contradiction may reject the
specific candidate. Other pruning requires calibrated evidence and preserves
the fallback contract. Switching compares incremental opportunities and is
subject to hysteresis; never alternate just because noisy scores trade places.

These gates are calibrated and evaluated as one policy. Separately safe-looking
decisions do not automatically make their adaptive composition safe.

## Backend requirements verified against the pinned source

The local deployment is a hybrid-attention model with recurrent state and MTP,
not a plain text-prefix tree. The current measured runtime exposes one slot.
The pinned source is Prism
`f13265492743209a0fbedc2a2781af3f5f0eab13`:

- [`SLOT_SAVE`/`SLOT_RESTORE`](https://github.com/PrismML-Eng/llama.cpp/blob/f13265492743209a0fbedc2a2781af3f5f0eab13/tools/server/server-context.cpp#L2467)
  defer busy slots and serialize/load target-model sequence state and tokens.
  This is not a live pause/resume contract for an unfinished request, nor a
  complete snapshot of all request/sampler/MTP state.
- [Internal checkpoints](https://github.com/PrismML-Eng/llama.cpp/blob/f13265492743209a0fbedc2a2781af3f5f0eab13/tools/server/server-context.cpp#L2247)
  contain target/draft partial state and speculative state. Their existence
  does not establish a complete externally resumable branch implementation.
- Slot context size is obtained with `llama_n_ctx_seq` in initialization.
  Increasing parallel slots requires verifying actual context capacity per
  sequence and memory allocation, rather than assuming each keeps 32000 tokens.

A proper private backend extension would expose **pause, clone, advance,
answer-probe, restore and release** operations on opaque request-owned handles.
Keep these operations private behind the supervisor; public clients receive a
single ordinary answer. It must snapshot:

- Main-model KV, recurrent state, positions and tokens.
- Draft/MTP state, accepted position and any required speculative buffers.
- Sampler RNG, repetition history, grammar, reasoning parser/mode, budget
  counters, stop conditions and pending final token/logits as required.
- Controller accounting, ancestry and the distinction between thinking and
  disposable answer-probe state.

Pause only at confirmed target-token boundaries after reconciling draft work.
Tokens proposed and rejected by MTP are not committed semantic path tokens.
They still consume compute and must be reflected in telemetry and wall time.
Restoring a probe must not contaminate a reasoning path. Cancellation must
acknowledge that all owned backend work has stopped; closing a client socket
alone was insufficient in the previous study.

All retained KV, recurrent and draft states remain on CUDA0. No CPU/disk spill
is introduced. Preflight enough VRAM for the fallback, challenger, probe state
and working buffers, or disable branching and use the single path. A GPU-local
copy can itself be expensive. Shared prefix ownership must be immutable or
copy-on-write, with correct recurrent-state isolation. Do not promise a 2x/3x
memory factor without measuring actual state representation.

The existing REST API can replay a partial prefix only as a **costed feasibility
prototype**, after verifying exact template/token boundaries. Repeated chat
messages or saved reasoning strings do not provide exact state continuation.
This prototype cannot establish the latency of the proposed stateful controller.

## Three ledgers, one complete request

1. **API token usage:** actual prompt and completion counters from all calls.
   Replayed prompts, judges and discarded answers remain included. A cache hit
   may reduce compute; it does not erase reported prompt tokens.
2. **Backend work:** unique and replayed prefill tokens, committed generated
   tokens per path, discarded probes, scored-only forwards, MTP attempts and
   acceptance, copies/restores, GPU memory and controller time. Score-only
   forwards with no generated tokens still count as work.
3. **User latency:** end-to-end time to a complete usable response, including
   queueing, probing, selection, cleanup and fallback; report server timing,
   median/p95 and timeouts separately.

For an internal implementation that prefills once, report that fact and count
every generated branch/probe token in aggregate completion usage. Define and
version this accounting before comparison. Do not hide extra internal work
because the public response contains only the chosen answer. Only the final
usable answer is streamed publicly; early speculative answer bytes cannot be
retracted safely. Existing declared reasoning-output behavior needs an explicit
compatibility decision before implementation.

On one GPU, two active sequences may improve batching or slow each other down.
Compare serial scheduling with two-sequence batching only after checking VRAM
and effective context. Neither token savings nor concurrent launch proves a
latency improvement.

## Quality risk and evaluation

Let `L=1` when the baseline answer is correct and the controller answer is
incorrect. A conservative target is `E[L] <= 0.005`, which does not offset a
regression with an unrelated win. If optimization changes answers on a fraction
`r` of requests and its conditional paired-regression probability is `e`, then
`r*e <= 0.005` is the population accounting requirement, not a confidence
estimate. For example, changing 20% permits at most 2.5% conditional regression
under those assumptions. Unknown `r` and `e` still require estimation with
uncertainty. Repeated exit opportunities need whole-policy evaluation, not a
fresh 0.5% allowance at every checkpoint.

Whether the baseline would have answered differently is counterfactual at
serving time. For operational monitoring, use the observable fraction of
**intervened requests**, with the corresponding conditional regression risk;
the decomposition applies if all non-intervened continuations are equivalent
to baseline. For final validation estimate the joint loss directly on all
paired tasks. Multiplying two uncertain point estimates is not a risk bound.

The baseline fallback is quality-preserving only if continuation equivalence
has been established: same inputs, model, confirmed state and applicable
sampler state. Numerical differences from batching and speculative execution
must be tested. A fallback after a forced-answer intervention is not the
unchanged baseline. Selection can still favor a confidently wrong challenger;
keeping a correct path in memory does not guarantee selecting it.

The previous dev and inspected holdout cases are now development evidence for
this new design. They cannot certify its final quality. Keep the mini suite for
fast regression screens, then reserve a new untouched evaluation sample.
Calibration needs labels, but they are used only offline to choose controller
thresholds. No gold answers, benchmark IDs, hidden tests or future continuation
outcomes enter serving-time decisions.

For a 20-minute screen, compare baseline with **one frozen controller** on the
existing 20 dev tasks, with the suite's excluded family/policy warmups. All
internal exploration, verification, telemetry and fallback must fit the
supervised run deadline; fewer tasks or an incomplete run must not be reported
as a successful 20-task comparison. Do not run a large parameter sweep inside
one nominal comparison. Preserve medium reasoning, MTP2, q8_0 caches, 32000
context and the 4096 completion-cap contract. A long required response can
exhaust the screen deadline; that is a failure to complete, not an excuse to
truncate it or remove the case.

Record each decision with the available evidence, action, all cost ledgers,
candidate/parent hashes, state identity, checker provenance and final outcome.
At minimum compare:

- Observation-only baseline versus ordinary baseline: instrumentation overhead
  and continuation equivalence.
- Adaptive early exit without branching versus baseline: whether easy exits
  supply the expected savings.
- The same exit policy with one optional challenger: whether rescue recovers
  losses sufficiently to justify its complete cost.

An offline replay may simulate choices only where the corresponding prefix,
probe and continuation were actually collected. Missing branches are missing
data. The eventual correct final answer does not show what an earlier forced
answer would have been. An oracle upper bound can guide research but must be
labeled separately and never used as an achieved controller result.

The small screen can reject obvious regressions; it cannot establish 0.5pp.
Select thresholds on separate calibration data with correction for policy
search, then evaluate the frozen complete policy on fresh representative tasks.
An untouched final sample evaluating one already frozen policy does not itself
require a multiple-policy correction merely because calibration happened
earlier. Reusing that final sample to select or retune policies would invalidate
its role and require a different analysis or new sample.
About 598 independent zero-loss pairs are needed even for the simple one-sided
95% binomial upper bound below 0.5%; this ignores the additional issues of
adaptive selection and distribution shift. Repeated seeds are not independent
new tasks. Track task-family and open-ended quality separately where exact
answer grading does not represent user value.

## Development order and decision points

1. **Feasibility first:** retain the calculations above, profile longer natural
   requests separately, and ask whether the workload has enough removable cost.
   On saved dev traces inspect when a directly extractable, request-relevant
   candidate and adequate witness first exist. This is a cheap feasibility
   filter, not an achieved early exit or counterfactual latency measurement.
   Do not restrict the acceptance sample to expensive successes.
2. **Exit-only proof:** implement passive candidate detection for a narrow
   explicitly supported answer contract before building general search. Try a
   targeted refutation or deterministic label/constraint check before another
   derivation. Validate instrumentation overhead, final answer completeness and
   actual early-return behavior. If it cannot save enough, do not assume adding
   search will create the missing cost headroom.
3. **Backend proof:** implement the private state contract in an isolated
   experimental backend. Verify uninterrupted versus pause/resume output,
   branch/probe isolation, MTP restoration, cancellation and GPU-only memory.
   Build through `image_build.sh`; run actual LLM-only CUDA/API checks before
   making performance claims. Fail closed to the baseline on capacity issues.
4. **Identification:** collect a small separate set of genuine checkpoints,
   counterfactual early answers, targeted alternatives and checks. Measure
   probability-summary and snapshot overhead. Use those observations to decide
   whether to pursue exit-only first; do not assume search adds value.
5. **Calibration:** start with one-path exits, then add one challenger and a
   single selection after its seed. Test the bounded-switch variant separately.
   Fix a few evidence buckets and total budgets; reject unsupported
   states. No third path, broad beam, generic multi-agent debate or repeated
   LLM jury until the narrower version is useful.
6. **Frozen screen and fresh validation:** evaluate all requests and failures,
   charge fallbacks, and keep the final quality claim separate from the mini
   screen. Reject if cost falls only by truncating required answers, if the
   correct path is often retained but not selected, or if restore/verification
   overhead erases latency savings.

This follow-up design and its two Astra review passes were completed before
the original 19:00 deadline. Exact stateful branching is a backend feature with
separate CUDA and quality validation requirements; it is not declared
implemented by a documentation change or REST wrapper. The original study and
the separately identified API-prototype experiments are distinct from stateful
search measurements.

## Astra review incorporated

Miraculix independently recommended a one-path default, a concrete assumption
before branching, a paused second path, and cheap task-derived checks before
LLM adjudication. The review emphasized correlated branches, whole-policy
calibration, fallback selection bias, complete recurrent/MTP snapshots and the
cost of failed exploration. A second critical pass caught the conflict between
a 64-token first checkpoint and the estimated 31.90-token allowance, and the
missing-state risk when branching before the oldest retained checkpoint. This
led to passive observation from the first token, directly verified candidates,
an exit-only feasibility stage and explicit checkpoint availability rules.

The recommended next experiment is therefore **early exit plus optional
targeted rescue**, compared with early exit alone and the unchanged baseline.
It is a plausible research direction, not a promise that the requested joint
50%/0.5pp operating point exists for this model and workload.


## Final implementation decision before the November 11 deadline

Miraculix's final Astra-medium review recommends completing the passive v2
study before adding another active policy. The first full passive run's weak
first-window association does not support pruning, and the conservative
verified cascade has not saved aggregate tokens. The next defensible controller
extension is a prompt-only entry gate for independently verifiable early
answers, calibrated on separate development data. It must charge the probe,
any original-baseline replay, observation and verification work. Measure paired
baseline-correct/policy-wrong events on fresh tasks; accepted-answer accuracy
alone cannot establish the quality requirement. An early window's correlation
with a later full-baseline answer does not show that a short answer is safe.

This is a next experiment, not a deployed optimization. The implemented native
hook and passive observer provide missing measurements. Stateful chunk
continuation, GPU checkpoint/restore and retained alternative paths remain
separate backend work, and must demonstrate useful savings before increasing
search width. The requested 50% total-token and 0.5-point quality operating
point remains unestablished.
