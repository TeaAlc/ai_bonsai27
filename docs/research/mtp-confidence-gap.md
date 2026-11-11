# MTP probability coverage prerequisite

November 11, 2026. An optional, checksum-pinned Blackwell source patch now
provides pre-sampling target probabilities with `draft-mtp`, `n_max=2`. It was
compiled in the pinned CUDA container, included through `image_build.sh`, and
tested on the actual SM120 GPU. The first revision closes the MTP-specific
missing-top-k defect; a broader run found an additional UTF-8 recording gap. It
does not implement calibrated branch pruning or save generated tokens.

## Reproduction and observed behavior

Use an idle LLM-only Bonsai container with the normal CUDA0 placement, medium
reasoning, MTP2, q8_0 main/draft caches, Flash Attention and 32,000 context.
Run the identified diagnostic:

```bash
PYTHONPATH=tools python3 -B tests/probe-reasoning-confidence.py \
  --base-url http://127.0.0.1:8090 --container bonsai-strategic-study \
  --output results/confidence-mtp-reproduction
```

It warms both configurations, then collects two ordinary and two
`logprobs=true, top_logprobs=20` requests with identical inputs. The original
identified run is `results/strategic-20261111/confidence-mtp`; retained report
hashes and identities are in
[`measurements.json`](../../data/research/strategic-20261111/measurements.json).
For the tested `17 * 19` request, each completion had 118 API completion tokens.
Every enabled response contained 118 logprob entries, but 117 entries had empty
top-k lists. Only one token had 20 actual values. Correctness and token counts
were unchanged in this small diagnostic; this does not establish general
instrumentation overhead or model quality.

`tools/reasoning_confidence.py` requires finite, plausible top-k probabilities
for every completion token and matching API counts. It returns a null aggregate
score on missing coverage. Even a complete mean negative top-k log probability
would be an uncalibrated statistic, not a probability that an answer is correct
or ready to return. Candidate vocabulary IDs must be unique and the reported
top-k log probabilities must be sorted; decoded token strings are insufficient
to establish uniqueness.

The passive observer now also reports complete overlapping windows of 32,
128 and 512 tokens: first, last, minimum and bottom-ten-percent mean. These
shorter sizes are exploratory adaptations for this deployment, not the
paper's calibrated settings. Windows longer than the trace remain null.
Reasoning-only statistics require an exact match between raw token bytes,
`reasoning_content`, a token boundary and the pinned `</think>` marker;
unknown or partial-token boundaries disable that subset. The final answer and
control tokens are excluded only when this check succeeds. Run the observer
offline on a saved response:

```bash
python3 -B tools/reasoning_confidence.py < response.json > confidence.json
```

For a frozen, passive development run, use the sixty-task benchmark's
`--single-policy baseline --observe-confidence` flags. Only the logprob request
flags change; generation limits and stopping remain identical. Every response
has a checksum-bound `confidence.json`, recomputed during a successful run's
audit. A truncated generation still leaves the benchmark incomplete, even if
all sixty requests returned. The separate
`tests/summarize-reasoning-confidence.py` analysis retains that failed status,
checks paired requests and outputs, and reports the fixed-direction AUROC and
missingness without converting the run into an acceptance result.

The preregistered main score is the first complete 32-token reasoning window,
with higher scores predicting correctness. Ties count one half; AUROC remains
null when either outcome class is absent. Warmups are excluded. Availability
requires later complete coverage and a closed, exact reasoning boundary:
this selects a subset retrospectively and cannot validate an online stopping
decision. No thresholds, path pruning or holdout promotion follow this study.

These statistics follow the negative mean top-k log-probability construction
in [DeepConf](https://arxiv.org/html/2508.15260v1), with higher scores interpreted
as greater concentration in that paper. They are not Shannon entropy, an
answer-correctness probability, or an activated stopping rule. Raw pre-sampling
scores exclude request sampling transformations and must not be mixed with
post-sampling calibration data.

## Source diagnosis

The pinned Blackwell runtime uses Prism revision
`f13265492743209a0fbedc2a2781af3f5f0eab13`.
Its [ordinary token path](https://github.com/PrismML-Eng/llama.cpp/blob/f13265492743209a0fbedc2a2781af3f5f0eab13/tools/server/server-context.cpp#L3813)
calls `populate_token_probs` when probabilities are requested. The
[speculative accepted-token loop](https://github.com/PrismML-Eng/llama.cpp/blob/f13265492743209a0fbedc2a2781af3f5f0eab13/tools/server/server-context.cpp#L3930)
sets `result.prob = 1.0f` and leaves `result.probs` as a TODO. The target
verification batch indices are cleared earlier, immediately after sampling.

Those source observations explain the measured missing coverage. The analysis
does not establish a safe one-line fix: accepted tokens must be aligned to
their own target logits, including partial acceptance, rollback and replay.
The last sampler candidate list cannot simply be reused for all accepted
tokens. Draft-token probabilities and placeholders must never masquerade as
target probabilities.

The instrumentation lives inside the server's target-verification path. An
HTTP proxy can consume the resulting records but cannot reconstruct target
logits that the server never reported. The draft model remains responsible for
proposals; confidence uses the target model's distributions for accepted,
counted tokens only.

```mermaid
flowchart LR
    A[MTP proposes draft tokens] --> B[Target model verifies batch on CUDA0]
    B --> C[Accept or reject and resolve replay]
    C --> D[Copy each emitted token's own target top 20]
    D --> E[Record raw token ID and bytes before text buffering]
    E --> F[Nonstream API response]
    F --> G[Passive client windows and cost ledger]
```

## Implemented patch and reproducible build

`tools/blackwell-mtp-probabilities-utf8.patch` is the current combined revision;
the original `tools/blackwell-mtp-probabilities.patch` remains separately pinned
for historical build verification. Each modifies only the extracted working
copy of the pinned server source. The original archive and published runtime
bundles remain unchanged. Before/after source hashes, the patch hash and the
exact allowlist declaration are checked before compilation. `build.json`
records the applied patch and actual compiler helper hashes; its inventory
binds the resulting executable. Legacy unpatched runtime receipts remain
accepted. Resume mode compares the complete profile, selected patches and
frozen compiler helpers before touching source or reusing objects. Missing
mode receipts and patched/unpatched transitions are rejected. The first fresh
validation build predates the resume receipt and is not resumable.

```bash
mkdir -p results/native-build-tmp results/image-build-tmp
TMPDIR="$PWD/results/native-build-tmp" ./tools/build-blackwell-backend.sh --mtp-probabilities
TMPDIR="$PWD/results/image-build-tmp" ./image_build.sh --blackwell-source
BONSAI_IMAGE_ENABLED=0 ./run.sh
```

Use disk-backed temporary directories with enough space for backend snapshots
and image layers. The opt-in flag is supported only for the pinned Blackwell
source profile. No Ada runtime validation or automatic patching is claimed.

The current revision records raw tokens before UTF-8 text buffering and removes
the stop-string heuristic that retokenized and trimmed probability records.
The non-streaming probability array describes every counted generation token,
including incomplete UTF-8 fragments and suppressed stop/control bytes. Its
concatenated bytes need not equal the visible response. Visible text filtering
and token accounting retain their existing behavior. Probability streams are
explicitly rejected because the upstream streaming serializer can omit or
combine buffered records; ordinary streaming remains supported. The two patch
revisions cannot be combined, and resume mode rejects revision transitions.

The hook saves each verification prediction-row index, then materializes its
probabilities after deciding that no checkpoint replay is needed, before
subsequent state changes or decode calls. A replay returns without emitting
records; its later confirmed pass builds new records. The final target bonus
token is included. The existing helper computes full-vocabulary softmax and
looks up the selected token even outside the returned top-k. The sampler
copies raw logits before applying its chain, so these are target model
probabilities before grammar, bias, penalties, temperature or truncation.

Post-sampling reports are explicitly rejected when speculative types were
configured. This conservative guard also rejects configurations containing
only `NONE` or unavailable speculative implementations; this is a documented
compatibility restriction for that optional request shape. Ordinary requests
and pre-sampling reports are unaffected. Nonzero verification sub-batch
offsets fail closed for reporting; this patch does not repair the upstream
speculative sampler's sub-batch indexing.

## Actual CUDA coverage result

The repeated identified diagnostic used built development image
`sha256:42194585cab253c605a3d612459a21efc5df05786c49c8a019e3a246ddcfbe31`
(version 1.8.0, dirty source snapshot) with the required MTP2/CUDA0/32000 defaults.
In `confidence-mtp-before`, every enabled response had 1/118 valid top-20
entries. In `confidence-mtp-after-ready`, every enabled response had 118/118.
Within each run, all six responses had identical visible and reasoning text
and identical API usage: 29 prompt, 118 completion, 147 total tokens. Warmups
were excluded. Measured enabled requests took 2.451 and 2.394 seconds; disabled
requests took 2.225 and 2.274 seconds. This tiny two-repeat diagnostic indicates
additional observation overhead; it does not establish general throughput or
model quality. A premature startup-only attempt received HTTP 503 before the
identified run and is excluded from measurement.

## Alignment controls on the actual GPU

`tests/probe-mtp-alignment.py` checks three fixed native completion paths:
greedy, stochastic (temperature 1.2), and a strongly biased token outside the
raw top-20. Every emitted token ID must match its probability entry. Trace
logs establish actual speculative positions, accepted draft tokens and
correction groups. Selected positions are compared with independent
one-token predictions from their entire prefixes. Raw requests, responses,
server trace, image/model identity and source copies are checksum-bound.

The original absolute log-probability tolerance of 0.1 **failed** and remains
unchanged. In the complete run, the forced path exceeded that tolerance for
common top-20 entries at positions 1, 6 and 47, with maxima 0.100195, 0.143445
and 0.572972. The largest selected-token difference across all tested paths
was 0.070309. `GGML_CUDA_BATCH_INVARIANT=1` did not remove the first discrepancy.
That diagnostic setting is not a runtime-default change.

An explicit **ordinary-decoding control** used the same built executable and
arguments except `--spec-type none`. Its probability-reference discrepancies
were identical. Appending another `--spec-type none` to the entrypoint did not
disable the already configured MTP implementation; that failed setup is
retained separately. The valid control directly launched the already
CUDA-validated binary with the established library path. Its arguments and
absence of speculative counters are recorded.

The more direct running-distribution comparison passed: all 106 emitted token
IDs and complete probability records, including every top-20 list, were
exactly equal between MTP and ordinary decoding. The paths contained 48, 10
and 48 tokens, with 20, 1 and 29 accepted draft tokens in the MTP arm. Four
trace-derived speculative positions checked a selected token outside top-20.
This is strong independent alignment evidence on these three paths. The
reference discrepancy also exists without the new hook; its precise numerical
cause remains unproven. It does not turn the prefix-reference test into a pass.

```bash
python3 -B tests/compare-mtp-probabilities.py \
  --mtp results/strategic-20261111/mtp-alignment-complete \
  --ordinary results/strategic-20261111/mtp-alignment-no-mtp \
  --output results/strategic-20261111/mtp-running-comparison.json
```

The comparator verifies evidence checksums, matching image/model identities,
controlled server arguments, identical requests, accepted drafts in the MTP
arm, and exact running probabilities. Miraculix's final Astra-medium review
supported this interpretation and kept calibration and full-policy quality as
separate requirements. No checkpoint-restore trace was observed; replay and
multi-slot coverage remain unestablished. These alignment results belong to
the first instrumentation revision.

The existing actual `test-api.py`, `test-vision.py` and `test-coding.py` checks
also passed on this image. Their recorded functional contract is separate from
the thinking benchmark and does not establish the quality margin.

## Acceptance checks and remaining coverage

Keep instrumentation separate from controller tuning. The following contract
also lists checks beyond the initial complete-coverage diagnostic. Describe a
branch as runtime-tested only when retained logs or counters establish that it
ran; successful generic generation alone is insufficient.

1. Define pre-sampling target probabilities as the first supported observable.
   Preserve each emitted token's verification-logit index until its probability
   summary is captured, before a new decode can overwrite the logits. Never
   retain a raw pointer beyond its valid lifetime.
2. Cover complete acceptance, rejection at every MTP position, and recurrent
   checkpoint replay. Rejected draft tokens must not appear as emitted target
   tokens. Record the target token ID and position alongside every summary.
   Handle sampled tokens outside the requested top-k without reporting a
   default probability of one.
3. Test ordinary decoding and MTP with probability reporting enabled/disabled,
   initially using fixed greedy requests. Compare complete emitted token IDs,
   finish reasons and usage for continuation equivalence. Include two slots,
   early EOS, UTF-8 token pieces and streaming boundaries. Match logprob entries
   to emitted tokens explicitly rather than relying on array lengths alone.
4. Add tests for partial replay, cancellation and a new request reusing a slot,
   so stale logit indices cannot cross requests. Post-sampling probabilities
   need per-token sampler evidence or an explicit unsupported response; copying
   the final token's distribution is invalid.
5. On the actual CUDA runtime retain raw requests, responses, executable/image
   identity and server logs. Warm each tested configuration and shape before
   repeated timings. Report decode throughput, complete request latency, GPU
   memory and all extra forward work or host transfers. Zero token savings is
   the expected observation-only baseline.

Only after these checks should a separate calibration study ask whether short
and long confidence windows predict useful continuation, branch selection or
safe early answers. Complete probability coverage does not remove the observed
quality losses from premature reasoning termination.

## First full passive development run

The first revision retained all 60 measured tasks and 15 excluded warmups.
All 75 visible answers, reasoning texts, usage counters and finish reasons
matched the preceding baseline. Both runs remain incomplete because two
responses reached the fixed 4096-token cap; measured accuracy was 55/60.
Only 48/60 responses had complete probability coverage. UTF-8 fragment tokens
were lost by the original text-buffer-dependent recorder. Only 46/60 had an
exact closed reasoning boundary and a first-32 score: 43 correct, 3 incorrect.
The preregistered higher-is-correct AUROC was 0.596899. Missingness and all
family/tier/length breakdowns are retained in the checksum-bound analysis.
This weak, selectively available association does not justify pruning.

Measured request time summed to 739.535 seconds without observation and
775.423 seconds with it, approximately 4.85% more. These sequential runs
are descriptive instrumentation overhead, not randomized timing evidence.
The v2 correction and repeated experiment have their own preregistered plan;
none of these development outcomes promote a policy to the unseen holdout.

## UTF-8-complete revision: actual build and functional results

The combined v2 patch SHA256 is
`290a9dca9ff3d821b1f87f0dee7f1e8b9581f78f1b7044a2bf1e2ac4ebba56ee`.
Its fresh native build passed source/runtime verification with inventory hash
`6b04bf0d13a3e962d5f0cdcf7906ceaada1414edf7c06b5587f92e28dd71444c`.
`image_build.sh --blackwell-source` produced image
`sha256:14864c1b5bbd59b279e26fd27b3508b01aa187c4a7eada8c732f6467b92bc18f`.
The runtime retains CUDA0/MTP2/32,000 context and CPU BF16 vision placement.
Build logs and receipts are bound in the research metadata.

`tests/probe-mtp-streaming.py` checks ASCII, the forced multi-token character
`𠮷`, a one-token cut inside that UTF-8 character, a stop inside a token and
a stop across tokens. All non-streaming probability records matched actual
counted token IDs in order, with 20 candidates per token and no duplicate
recording. Enabling reports preserved visible text, tokens, counts and stop
type. Stop bytes remained available in the raw records. Probability streams
were explicitly rejected for native and OpenAI chat requests. Ordinary full
ASCII/Unicode/stop streams matched visible text; chat streaming matched text,
reasoning and usage. Cancellation and subsequent slot reuse passed.

The strict combined probe nevertheless remains **failed**: ordinary native
streaming suppresses an incomplete final UTF-8 fragment, whereas a complete
response renders its replacement character. The first strict attempt and the
subsequent complete diagnostic are both retained. A separate actual v1-image
control reproduced the same token, count, replacement character and empty
stream text. This establishes an unchanged pre-existing difference; it does
not turn that strict check into a pass. The v2 non-streaming raw-record
contract passed independently. Replay and multi-slot coverage remain open.


The actual v2 `test-api.py`, `test-vision.py` and `test-coding.py` checks all
passed. They include the 32,000-token runtime properties, long-context marker
recall, CPU-vision input and generated code checked in the restricted Python
container. This is functional API evidence, not a full related-8k QA audit.

The repeated v2 baseline retained all 75 calls in 830.52 seconds, including the
15 excluded warmups. Its 60 measured tasks again scored 55/60 and used 49,818
actual API tokens, with 740.010 summed measured request seconds. The same two
4096-token caps keep its acceptance status incomplete. It is the frozen
same-image reference for the v2 passive run.


## Completed v2 passive development results

Both same-image runs retained all 60 measured tasks and 15 excluded warmups.
The passive run took **919.46 seconds** including warmups, versus **830.52** for
the baseline. All 75 visible answers, reasoning texts, finish reasons and usage
counters matched. Both measured totals remain **55/60 correct, 49,818 actual
API tokens**, with 33,681 estimated reasoning tokens already included in
completion usage. The two capped responses keep both reports `incomplete`;
retaining the whole plan does not mean the acceptance audit passed.

V2 provided complete counted-token probability coverage for **60/60** measured
tasks. Exact closed reasoning boundaries and the primary first-32 score were
available for **58/60**: 55 correct, 3 incorrect. Both truncated hard tasks lack
that score. Fixed-direction AUROC was **0.569697**, versus 0.596899 on the
smaller, selectively available v1 subset. Do not interpret this change as a
controlled calibration improvement or fit a stopping threshold to it. On the
hard tier the available-score AUROC was 0.4375; the medium tier had no wrong
answers, so its AUROC is null. Full family/tier/length missingness is retained.
This weak association does not support active pruning.

Summed measured request time increased from **740.010 to 810.218 seconds**
(**9.49%**). Decode throughput was 59.686 versus 55.224 target tokens/second;
these are distinct from full-request throughput. The runs are sequential,
not randomized timing repetitions, so the difference is descriptive and is
not entirely attributable to instrumentation. Whole-run device-wide telemetry,
including warmups, recorded peak GPU memory of 10,248 versus 10,399 MiB and
median temperatures of 76 versus 79 Celsius. These counters include other
host GPU activity and cannot attribute memory or thermal effects to this
process. No separate state-copy/search work occurred.

The checksum-bound `confidence-native-analysis-v2.json` and
`confidence-native-telemetry-v2.json` under the local evidence root are indexed
in the committed research metadata. The analysis checks both complete frozen
plans, raw requests and responses, identities, source snapshots and matching
grader code; it does not independently re-execute all archived graders. No
holdout outcome was opened or policy promoted. Production reasoning defaults
remain unchanged, and the 50%/0.5-point target is still unmet.
