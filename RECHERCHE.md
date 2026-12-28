# Bonsai 2 research and measurement index

## Neutrino-2 runtime selection

Fermion Research's Neutrino-2 uses the Inkling 2 Mini architecture with
Fermion's mixed 1–5-bit packed weights. Fermion's platform documentation
lists text support for its runtime. Packed Neutrino-2 GGUF requires changes to
llama.cpp. The third-party CUDA fork adds those changes and EAGLE-3 support.
Its published tests cover text generation. The project selects NInfer-all
for the combined Neutrino-2 vision and EAGLE-3 path and uses the existing
llama-server for Bonsai 2.5.
[Fermion platform notes](https://www.fermionresearch.com/docs/platform-notes/) ·
[Packed GGUF requirements](https://huggingface.co/hirokidesuyo/Neutrino-2-GGUF#requirements--read-first) ·
[CUDA llama.cpp fork](https://github.com/hirokidesuyo/neutrino2-cuda) ·
[NInfer-all Neutrino-2 guide](https://iamwavecut.github.io/ninfer-all/docs/neutrino2.html)

The container pins NInfer-all release `2026-12-28.5`, commit
`3ff0b839e9cf239cfc7b0393176707b3b4e05ebf`, and the WaveCut bundle at
`1961f0f291f4e2779f9689bb942ba7a5bc39d533`. The conversion carries the
original packed text weights and Fermion EAGLE-3 head with the Q8_0
Inkling 2 Mini vision tower. The selected engine keeps text weights,
draft state and active int8 K/V on CUDA0. Vision uses a host-memory
overlay with GPU execution. The runtime defaults to two draft tokens and
a 32,000-token context. It uses compiled device routes to avoid synthetic
GPU calibration during container startup. The upstream guide reports
measurements on its own hardware.
[Pinned runtime release](https://github.com/iamwavecut/ninfer-all/releases/tag/2026-12-28.5) ·
[Pinned bundle and notices](https://huggingface.co/WaveCut/Neutrino-2-NInfer-all/tree/1961f0f291f4e2779f9689bb942ba7a5bc39d533)

Powered by Neutrino, Fermion Research.

### Local runtime check

On 2026-12-28, a single LLM-only container passed a short smoke test on WSL2
with an RTX 5070 Ti Laptop GPU and 4,096 context tokens. The REST API
responded over IPv4 loopback, IPv6 loopback and the non-loopback WSL address. Model
discovery, template rendering, tokenization, text completion and inline PNG
vision all passed. EAGLE-3 accepted 32 of 36 proposed tokens on the text probe.
MCP chat passed with thinking disabled and with medium reasoning enabled.
Local responses, server logs and resource samples are in `results/neutrino-smoke/`.
Native Linux execution remains unverified for Neutrino-2 on this project.

### Warmed 32,000-token conversation

On the same WSL2 host, the LLM-only container completed ten excluded warmup
exchanges and ten measured exchanges at 32,000 context tokens and medium
reasoning. The measured conversation used 15,769 cumulative API tokens. The
longest request was 2,195 prompt tokens. Neutrino-2 processed 2,204 uncached
prompt tokens in 2.544 seconds of server prefill time, or 866.23 tokens/s.
Server decode was 102.68 tokens/s and end-to-end throughput was 96.55
completion tokens/s over 53.55 seconds. The prompt cache hit rate was 79.21%.
Global GPU memory peaked at 9,279 MiB during the measured conversation. The
GPU reported 22% utilization before startup.

The separate quality suite passed eight of nine probes. The quoted-instruction
probe required an exact one-word response and received a longer refusal, so
the overall run failed its quality gate. The completed conversation and raw
timings are retained in
`results/backend-benchmarks/20261228T113336Z-neutrino-32k-57795/run-1/`.

## Bonsai runtime research

The [LLM inference reference protocol v1](docs/research/llm-engine-reference-v1.md)
pins the Bonsai 2 engine-comparison workload and defines native prefill and
decode rates, streaming latency, cache checks, and context and API gates.
The [stored reference](data/research/llm-engine-reference-v1/baseline-20261130.json)
records 45 passing timing samples across three warmed WSL2 blocks. Median
block rates were 46.20 tokens/s for short decode, 682.65 for 4K prefill,
and 569.31 for 30K prefill. Both context retrievals, API, vision and the
tool round trip passed. The protocol records the exact configuration, raw
evidence location and baseline refresh conditions.

The [Bonsai-Inference P01 prototype](docs/research/bonsai-inference-next-round.md)
combines recurrent gate reuse, a tiled recurrent state copy, fused
Hadamard activation preparation, and conditional MTP sampler cloning.
It passed the text and two-image Vision gates. The weighted median
request time was 7.1% lower than the stored Prism llama.cpp reference.
P01 is now the selected runtime and stored control for later Bonsai-Inference
experiments. The user selected it after reviewing the data. Its 2.6% median
gain versus E00 remains below the automatic 3% threshold, and the block
ranges overlap. The original Prism comparison stays available.

The [P01 baseline replay](docs/research/bonsai-inference-p01-baseline-replay.md)
passed the same quality checks and reproduced the weighted profile within
1.84%. The 30K block ranges were disjoint, with 3.45% lower decode throughput.
The archived P01 remains the selected control.

The [Prism llama-server replay](docs/research/prism-baseline-replay-20261202.md)
reproduced the stored weighted profile within 1.62%. P01's same-day replay
had 3.78% lower weighted end-to-end latency than fresh Prism. The 4K prefill
gain was 7.70%. The replay sessions were separate and their weighted
latency envelopes overlapped slightly.

The [full P01.1 benchmark](docs/research/bonsai-inference-p011.md) passed 63
warmed text and Vision samples, the long-context retrievals, the API quality
probes and a tool round trip. With the three-column q8_0 dispatch eligible
from 512 occupied KV cells, 30K decode increased from 39.14 to 41.67 tokens/s
against stored P01. Weighted end-to-end time increased by 3.87% against
stored P01 and fell by 3.45% against stored Prism llama-server. The latter
comparison's timing ranges overlap. P01 remains the selected engine.

Three additional warmed P01.1 sessions reproduced faster 30K decode
(41.50–42.07 tok/s). Weighted end-to-end time was 2.11–5.85% higher than
the stored P01 and 0.26–3.95% higher than its replay. Vision time to first
token varied from 1.420 to 1.767 s across the three repeats with the same
image. The full comparison includes each repeat and the 8,192-token
supplements. [P01.1 benchmark and repeats](docs/research/bonsai-inference-p011.md)

Two further P01 sessions using the archived image increased weighted
end-to-end latency by 5.08% and 6.25% versus archived P01. Against these
rechecks, P01.1 medians ranged from 3.70% faster to 0.80% slower, with
overlapping observed ranges in seven of eight comparisons. P01.1's 30K
decode gain persisted across all P01 sessions.
[P01 rechecks](docs/research/bonsai-inference-p011.md#two-further-p01-rechecks)

The standard PTQ1_0 image can package the verified P01.1 runtime alongside
the standard Blackwell backend. `run.sh --experimental` selects P01.1 on
SM120. The deployment pins now select the official Bonsai 2.5 MTP weights
for PTQ1_0 and optional PQ2_0. The stored P01 control and the measurements
above use Bonsai 2 weights.
[Experimental startup](README.md#experimental-bonsai-inference-on-blackwell-sm120)

On December 2, 2026, the WSL2 RTX 5070 Ti Laptop GPU passed the 32,000-token
functional checks for PTQ1_0 on standard llama-server and P01.1, and for PQ2_0
on standard llama-server. All three passed retrieval after about 15,000 input
tokens, both BF16 vision cases, all three sandboxed coding smoke tests,
streaming, medium reasoning, and a tool-call round trip. API timings recorded
accepted MTP draft tokens in every coding case. These checks cover model and
API compatibility. The warmed throughput tables above retain their Bonsai 2
scope. Raw validation evidence is under
`results/bonsai25-migration-20261202T160810Z/` in this checkout.

The December 2 Bonsai 2.5 PTQ1_0 benchmark compared standard llama-server and
P01.1 in four alternating, warmed pairs on WSL2 Blackwell. P01.1 saved a
median 4.90% in suite latency across the pairs and 3.24% with the unusually
slow standard block in pair 2 omitted. At 30K context, native decode rose
from 36.92 to 41.78 tokens/s. Vision time to first token rose from 1.88 to
1.98 seconds. Both engines passed all 84 timed requests and scored 8/9 in
the separate API quality check, with the same exact-format failure.
[Paired results and retained evidence](docs/research/bonsai-25-engine-benchmark-20261202.md)

The [P01 follow-up](docs/research/bonsai-inference-p01-followup.md) records
the independent source review, the checksum-bound comparison with the
selected reference, and the warmed follow-up experiments on the RTX 5070
Ti Laptop GPU. The three-column q8_0 attention probe reduced isolated
timings at 512 tokens, 1K, 4K and 30K while regressing at 125, 128 and
256 tokens. The same follow-up records the driver permission error for
PTQ verifier hardware counters.

The [P01 threshold sweep](docs/research/bonsai-inference-thresholds.md)
compares MTP draft width, fused PTQ prefill and CPU Vision thread counts on
the archived P01 build. Text sweeps include 8,192 tokens and use their own
matched controls. The report retains the shape-dependent results and links
to the underlying evidence.

The [Blackwell batch tuning experiment](docs/research/blackwell-batch-tuning-20261130.md)
measures bandwidth and interleaved, warmed Bonsai 2 inference on the RTX 5070
Ti Laptop GPU under WSL2. The microbatch trials at 256 and 1,024 and the
logical batch trial at 4,096 did not meet the throughput and regression
criteria. Batch 4,096 initially gained 6.9–7.7% on the 4,112-token prompt,
lost 3.0–4.8% on the 30,429-token prompt, and failed to beat both controls
on the shorter prompt in a fresh repeat. The current batch 2,048 and
microbatch 512 remain the deployment defaults.

The [Bonsai 2.5 coding comparison](docs/research/bonsai-25-coding-20261130.md)
documents PrismML's November 24 release, the official PTQ1_0 MTP artifact and
matching BF16 projector, and the paired ten-task evaluation on WSL2 Blackwell.
Bonsai 2 passed 9/10 and Bonsai 2.5 passed 8/10. The candidate decoded 12.7%
faster and spent 5.7% longer on the ten API requests, with two token-cap
failures. It also passed both BF16 vision smoke checks.

The [expanded 120-task comparison](docs/research/reasoning-expanded-20261113.md)
evaluates the same six fixed configurations on 40 tasks per difficulty.
Baseline scores 114/120 with 96,443 generated tokens and 1832.08 task seconds;
bounded scores 115/120 with 83,706 and 1538.83. Interval128 preserves every
bounded-correct answer at 80,386 tokens (3.97% fewer) and 1538.91 seconds,
so the extra generation saving does not establish a latency gain. Dense/64
lose two/one correct answers; their advantage on the earlier 60 tasks does not transfer.
Live continuation completes normally on all tasks but scores only 108/120.
All cap failures and attempt costs remain in the descriptive results. The
strict normal-completion audit rejects the five capped arms, while full
coverage/checksum replay is separately verified. The former holdout60 is now
development data. The original 50% target and population quality tolerance of
0.5 percentage points remain unestablished.

The new [synthetic termination suite](docs/research/synthetic-reasoning-60.md)
contains 60 authored development tasks: 30 easy and 30 hard, with ten proof,
software and philosophy tasks in each tier. Private evaluation data stays out
of inference requests. Twenty software tasks use restricted executable checks;
forty prose tasks require blinded substantive review. Difficulty is not yet
empirically calibrated and no synthetic model accuracy is claimed. This material
supports generic stopping/cap-recovery development without adding original
benchmark questions to the in-sample set.

The completed [bounded-delimiter follow-up](docs/research/reasoning-followup-20261112.md)
measures six fixed configurations on all 60 tasks and repeats the selected
candidate and reference in reverse order. Fallback-only margin12 with interval64
reproduces 57/60, 35,733 generated tokens and 614.563 seconds, versus repeated
bounded at 57/60, 38,043 and 651.688: 6.07% fewer generated tokens and 5.70% less
task time, zero paired losses. Dense/64/128 fallback variants all preserve the
reference's correct tasks; interval128 uses the fewest first-cohort tokens
(35,358), without an established cadence ranking. Live continuation loses three
coding tasks and is rejected. The fresh original baseline reproduces 56/60 and
48,925 tokens in 877.006 seconds. Historical runtimes stay separate. All raw
attempt costs, paired exploratory statistics and telemetry are retained under
`data/research/strategic-20261112-followup/`; RESEARCH.md records every experiment.
The immediate development reference is beaten; the original 50% target and
0.5-point population quality tolerance remain unestablished. No production
default changes. Historical “not run” decisions below describe the earlier
50% screening gate, before this separately authorized follow-up.

The final helper prerequisite additionally finds a text-encoding mismatch:
Qwen3.5-0.8B applies NFC normalization in one independent combining-accent
probe, while Bonsai preserves its bytes. Exact shared vocabulary/merges do
not guarantee interchangeable text encoding. No helper weights, completion
calls or optimization claims follow; see the final RESEARCH.md entries.

Final original-deployment confirmation (one slot, exactly 32,000 context tokens):
baseline 56/60, 48,925 generated tokens, 941.222 task seconds; unchanged
bounded-delimiter 57/60, 38,043 tokens, 654.809 seconds. This is 22.24% fewer
generated tokens and 30.43% less measured time, with zero paired losses and
one gain. Both warmed full 60 arms meet the twenty-minute limit and pass the
identity/index/all-call-cost audit; exact saved bounded-policy replay passes.
The 50% token goal remains unmet, and 0.5-point population noninferiority is
unestablished. The earlier two-slot cohort below has separate timings. No
production default changes and no full-original or independent-holdout run.

The completed native-margin12 repeat scores 56/60 with 45,387 generated tokens
and 1,035.659 seconds: 7.23% fewer generated tokens but 10.66% more task time
than its fresh baseline. It has zero paired losses and wins. The fixed
bounded/native-fallback composition projects 35,557 tokens (27.32% saving);
its necessary 50% gate failed at that stage, so it was deferred. The separately
authorized follow-up above now measures the combined policy. A generous whole-task bound
for direct reuse of syntax-detected Python code in saved reasoning is 25.10%,
also below target. Neither offline bound is a measured combined-policy result.
All four complete fresh-cohort arms pass the checksum/usage/identity audit in
`data/research/strategic-20261112/fresh-latency-evidence-audit.json`.

The earlier two-slot generated-token comparison uses its own warmed cohort:
baseline 56/60 correct, 48,925 generated tokens and 935.880 task seconds;
bounded-delimiter 57/60, 38,043 and 721.804 seconds. This is 22.24% fewer actual
generated tokens and 22.87% less time, with zero paired losses and one gain.
The 50% generation goal remains unmet. Thinking, final answers, judges,
discarded paths and retries all count once in completion_tokens. Prompt tokens
and actual cache hits remain timing diagnostics. Older P+C figures below are
historical measurements, not generated-token savings. MTP-2 remains fixed.

A fresh Python-terminal full60 scores 53/60 with 46,992 generated tokens:
only 3.95% fewer and four paired losses, so reject it. The cached three-prefix
judge screen stops at its twenty-minute guard after 29 completed tasks, 28
correct and 33,487 generated tokens; one in-flight cost is unknown. It is
excluded from sixty-task ranking. A separate rendering-readiness diagnostic
finds only five of eight complete drafts, below its fixed seven-of-eight gate;
the proposed single-prefix follow-up is not run. See the
[current results](docs/research/reasoning-results-20261112.md) and
[experiment journal](RESEARCH.md) for complete, partial and rejected evidence.

The ongoing [experiment journal](RESEARCH.md) records every followup experiment
and negative result after the user lifted the November 11 deadline. A matched
8192-cap baseline retained all 60 development tasks and 15 excluded warmups in
1,006.974 seconds: 56/60 correct, 55,781 actual total tokens and 911.464 summed
measured request seconds. One capped answer keeps acceptance incomplete.
The larger cap rescued one MATH task; it did not fix the capped coding task.
The expanded matched series is complete: routed32 used 29,858 tokens with
52/60 correct; delimiter128 used 32,058 with 54/60; adding the fixed compact
instruction used 34,833 with 51/60 and a capped answer. No candidate met the
joint savings/quality target. Auxiliary append-only specific error notes helped
three controlled synthetic cases but cost 3.85 times unchanged continuation;
numeric success judgements were weak and costly. No production policy is
promoted. See the journal and checksum-bound aggregate measurement records for
all negative, incomplete and descriptive timing results.

The November12 Caveman-inspired internal-reasoning instruction also failed.
Within the20-minute ceiling,23 measured answers returned before the24th
request timed out. On the same23 tasks, baseline had22 correct and31496
actual tokens; candidate20 correct and52394 tokens. Missing usage remains
unknown; this is a partial comparison, not a60-task score or saving claim.
The upstream skill's response-only savings do not establish thinking savings.
The frozen prompt, Astra review, source limitations and evidence hashes are
recorded in the journal and `data/research/strategic-20261112/`.

The completed November 12 development screens retain original graders and
all-attempt actual prompt+completion costs. The bounded-delimiter128 policy
has57/60 correct and60 normal answers, versus baseline56/60 and59 normal:
46,422 tokens (-16.78%) and728.25 summed API/controller seconds (-20.10%),
with zero paired losses and one win. The prefix-continuation variant uses
40,671 tokens (-27.09%) and507.68s (-44.30%), but loses one baseline-correct
question and wins another; its independent Unicode functional gate also failed.
The conservative API hesitation-marker penalty yields55/60 correct and54,933
tokens (-1.52%), with no latency saving, and is rejected. Official sampling,
DRY, format checking and combined sampling/budget outcomes, including failures,
are retained in the journal and measurement manifests. Eleven distinct fully
costed candidates now support a descriptive Top10; partial unknown-cost runs
remain unranked. Neither the50% saving goal nor the0.5-point population quality
margin is established. The optional native phase/margin backend is now built.
Its fresh matched baseline retained all 60 measured tasks: 56 correct, 59 normal,
55,781 actual total tokens and 999.506 measured seconds; the invocation including
15 excluded warmups took 1098.253 seconds. Timing stays separate from the old
image cohort. The real API gate covers semantic cases and a positive forced
transition, but not a full recurrent checkpoint restore; its original failed
criterion is preserved. The native margin 0.1 arm hit the fixed deadline after
58 of 60 tasks with identical observed outputs and token counts; it is unranked.
The phase-only marker arm completed all 60: 55 correct, 59 normal, 54,933 total
tokens (-1.52%) and 947.567 measured seconds (-5.20% against its own baseline).
Its one paired loss and no wins reject the policy. No automatic combined native
arm follows. Production defaults stay unchanged. Completion-headroom and public-
code algorithm-planning ablations were independently frozen before inference.
The repeated bounded-delimiter reference reproduces 57/60 and 46,422 tokens
(-16.78%), with 697.875 measured seconds (-30.18% against the new baseline).
Room1024 reaches 54/60 with 33,708 tokens (-39.57%) but three paired losses.
Algorithm-only retains 56/60 while increasing tokens to 59,647 (+6.93%);
bounded-algorithm reaches 54/60 with 40,249 tokens (-27.84%) and three paired
losses. Both planning arms are rejected as improvements. The conditional
room/planning combination is ineligible. The [results report](docs/research/reasoning-results-20261112.md)
contains baseline plus Top10 and the separate new-image table. This frozen
series is concluded without production promotion or a claim of meeting the target.

Follow-up independent screens now include end-token bias, a fixed reasoning
prefix, Chinese reasoning, native end margins, exact calculator delegation and
activation steering. Their known costs, paired outcomes and failures are kept
in the [results report](docs/research/reasoning-results-20261112.md). Calculator
delegation retained 16/16 correctness but increased tokens from 6,360 to 13,849.
A fixed block-24 plan-style activation vector saved only 5.18% (6,308 to 5,981),
with 11/12 correct for both endpoints. Zero-vector and MTP functional checks
passed; an unsafe preregistered scale was removed before generation rather than
retuned. Chinese reasoning saved 26.98% on the twelve-case gate, then failed to
complete the sixty-task screen with multiple caps and unknown timeout cost.
No partial score enters Top10. A fresh sixteen-case Chinese/bounded interaction
then saved 57.28% (8,218 to 3,511 tokens) but fell from 15 to 13 correct, with
three paired losses and one gain. Reject it; bounded-only and Chinese-only
controls did not reduce total cost on these fresh cases. The latest user instruction resumes research
until the joint target or 19:00 Europe/Berlin; the original holdout stays unused.

An independent 24-case router-endpoint screen costs 31,553 baseline tokens
versus 21,388 for cheap32, but loses three baseline-correct answers. Even
hindsight no-loss selection could save only 37.19%; stop before fitting a router.
A fixed Python delegation pilot reaches 15/16 versus 13/16, using 14,590 versus
27,924 tokens (-47.75%) and 99.317 versus 437.209 request seconds. One previously
correct graph-walk answer is lost after an unavailable numpy import and a
literal unexecuted tool call; reject it despite aggregate gains. The frozen
grader and one-tool/two-call allowance remain unchanged. A grade-free output
deletion ceiling on the older 4096-cap cohort is only 18.51%, including required
answers; it is not an attainable saving or a newer-cohort estimate.

One fixed SyncThink-inspired native rank/entropy arm passes its real API
functional controls and completes an independent warmed twelve-case pilot.
It uses complete raw target-logit entropy, zero-based end-token rank and a
generated-token clock excluding prompt prefill, with lambda 0.8 and ceiling
8192 as a declared adaptation. The request field defaults to -1 (disabled).
Pending UTF-8 bytes and sampler clone/copy/replay have executable tests; full
recurrent checkpoint correctness is not established by those tests. The pilot
saves 56.66% total tokens (2,491 versus 5,748) and 59.45% measured request time
(36.977 versus 91.195 seconds), but scores 10/12 versus 12/12: two paired losses.
Reject the fixed policy with no threshold sweep or sixty-task promotion.

A terminal-interpreter architecture scores 20/20 versus 16/20, saving 20.45%
actual tokens and 65.75% measured request time. It fails its fixed 50% token
gate. Retrieved procedural cards cost 9.59% more tokens; augmented-path warmup
coverage is deficient, making its times diagnostic only. A separate text-marker
compute attempt aborts before measured cases because its fraction warmup fails;
all 37,444 issued tokens remain recorded, with no effectiveness comparison.
Protected compact notation saves only 1.47% total tokens, increases request
time by 8.81%, and loses one previously correct answer. The separate private-JSON
contract returns five correct final answers but fails its required phase
separation by executing a requested literal. Both are rejected without tuning.
Channel retokenization estimates and grade-free repeat diagnostics are retained
separately from actual API usage; neither authorizes pruning. See [RESEARCH.md](RESEARCH.md).

The [November 11 reasoning efficiency study](docs/research/reasoning-efficiency.md)
examines DeepConf, compact reasoning, native budgets and calibrated early exits
without weight training. It adds opt-in request policies and a warmed,
checksum-bound 20-task paired screen with separate development/holdout splits.
Research claims, historical traces and new GPU measurements are distinguished;
the small suite does not establish the requested 0.5-percentage-point quality
margin. The 32-token budget saved 57.8% of completion tokens and 52.5% of
HTTP time, but lost one of 20 tasks and saved only 45.2% of total tokens.
The compact candidate timed out in its frozen holdout; no policy met the full
objective, and runtime defaults remain in place.

The follow-up [strategic reasoning design](docs/research/strategic-reasoning.md)
develops adaptive chunk scheduling, retained alternative paths, task-derived
checks and calibrated exit/search gates, with Miraculix (Astra medium) review.
It compares Parallel-Probe and BOSS with the single-path baseline and specifies
the GPU-only recurrent/MTP state contract required for real continuation.
The retained GPU-state search remains a design proposal. A separate
[executable API cascade study](docs/research/strategic-reasoning-prototype.md)
implements opt-in checked early answers, charged baseline replays and
development-derived task routing. Its broad 32-token dev candidate saved
52.38% of actual total API tokens and 61.17% of summed request time, but lost
one of 20 tasks; it fails the quality goal. The warmed conservative cascade
preserved all 20 answers but increased total tokens by 1.29%. An identified
MTP logprob diagnostic found real top-20 probabilities for only one of 118
completion tokens. The optional native Blackwell patch subsequently restored
118/118 valid target top-20 entries on the same request, with unchanged text
and usage in that diagnostic. It adds observation overhead; it is not a
reasoning optimization. The expanded sixty-task development attempt was
incomplete with four paired losses among 23 complete pairs, blocking holdout
promotion. See the [instrumentation and validation contract](docs/research/mtp-confidence-gap.md).
On three diagnostic paths, all 106 running token/probability records matched
ordinary decoding exactly. A stricter full-prefix comparison failed with the
same discrepancies in both modes and remains a failed check. Passive rolling
confidence windows are implemented; active pruning and the complete requested
quality/savings target remain unvalidated.
The first full passive run matched all 75 baseline outputs and usage counters.
It exposed 12 UTF-8 coverage gaps: only 46/60 tasks had an exact first-32 reasoning
score, with fixed-direction AUROC 0.596899 on 43 correct and 3 incorrect answers.
No pruning threshold was fitted. A separately pinned v2 native build records
UTF-8 fragments and suppressed stop bytes and rejects probability streams.
Actual Unicode/stop/raw-ID/cancellation checks passed that raw-record contract;
the strict ordinary-stream check retains its failure for a pre-existing
truncated-UTF-8 text difference, reproduced with the v1 image.
The completed v2 repeat retained all 60 measured tasks with full probability
coverage and identical outputs/usage. Both arms scored 55/60 with two capped
answers. The fixed first-32 score was available for 58 tasks (55 correct,
3 incorrect), AUROC 0.569697; the missing scores were the truncated tasks.
Measured request time increased from 740.010 to 810.218 seconds (9.49%), a
sequential descriptive comparison. Total tokens stayed 49,818; observation
alone saves none. The v2 passive invocation including warmups took 919.46
seconds. No confidence pruning or holdout promotion follows this weak signal.
The native single-configuration baseline retained all sixty responses and
fifteen excluded warmups in 830.94 seconds: 55/60 correct, 49,818 measured API
tokens, 739.53 summed measured request seconds. Two capped responses keep its
acceptance status incomplete; the frozen suite was not shortened or retuned.
A retrospective cost-floor analysis of the existing dev baseline is retained
separately: even ideal removal of all estimated reasoning from the ten longest
cases would save only 41.1% of total tokens. This is a feasibility bound, not an
achieved optimization or a serving-time routing rule.

A separately declared exploratory routed-short128 amendment also failed. It
ended after 290.25 seconds with 23 complete measured pairs: baseline 22 correct,
candidate 21, with two paired coding losses and one win. The next MATH task
again capped at 4096 completion tokens; its retained raw attempt cost 4238 total
tokens. Outer aggregate usage remains unknown, and no full-suite savings or
latency claim is made. Identity, source hashes and successful controller replays
were checked. Miraculix's final review recommends no promotion or further
outcome-tuned budgets; holdout model outcomes remain unseen. See the
[exploratory amendment](docs/research/strategic-reasoning-prototype.md#separate-exploratory-128-token-amendment).

MCP artifact delivery (2026-10-24): `generate_image` now returns a typed,
compact download reference instead of embedded image content. The server holds
no image-byte cache in MCP memory; temporary files and their in-memory index
expire within 15 minutes, independently of REST persistence. Expiration and
restart/shutdown cleanup are covered by the image API fixtures, including real
MCP HTTP serialization. The retention test accelerates the clock interval; it
is not a measured 15-minute wall-clock run. Live PNG/JPEG/WebP checks and their
raw responses are retained under `results/mcp-links-image-only-20261024/`; tool
responses were 940–958 bytes and downloads matched the advertised SHA256 checksums
over IPv4, IPv6 and the non-loopback host NIC. All 22 targeted API/MCP fixtures
and six real-CUDA residency tests passed. That recorded full offline run failed an obsolete image-service fixture
expecting images disabled by default. On November 11 the fixture was corrected
to the enabled default and explicit disable behavior; the full offline runner
then passed. The LLM-only preparation fixture now explicitly disables images.
Development now enables only the service under active work to avoid loading
unused models.

[Research and decision index](docs/research/README.md) ·
[Current container architecture](docs/architecture.md)

[Resolution/aspect-ratio screening](docs/research/image-formats.md) adds 225 successful
renders across 22 new formats plus three controls, with 100 reviewed complex
images, per-shape warm timings and bounded CUDA memory. Fixed-seed compliance
did not increase monotonically with resolution; read the framing/artifact notes
alongside the scores.

The selected native host-cache engine and shared OpenAI-compatible REST/MCP
service are documented in [native image performance study](docs/research/image-performance.md).
Warmed medians: 3.69 s at 512 square, 8.60 s at 1024 square; 3.01 GB reserved
CUDA peak warmed, 3.43 GB including cold preparation; about 7.25 GB process RAM.
All ten comparison images match the accepted native reference byte-for-byte.
The older tables below remain historical measurements.

## Automatic WebP-to-PNG VLM gateway — October 24, 2026

The shared gateway now adapts inline base64 WebP images in JSON chat-completion
requests before forwarding to llama-server. Pillow runs on CPU, applies EXIF
orientation and writes an RGBA PNG without resizing or background compositing.
The first frame is used for animated WebP. PNG/JPEG and non-image request
fields are preserved; response streaming and authorization forwarding remain
intact. Invalid WebP returns HTTP 400 before reaching the backend. Conversion
uses existing 10 MiB image / 16,777,216-pixel bounds and a 30 MiB buffered chat
request limit. No remote image URLs are fetched. Direct LLM-only mode bypasses
the shared gateway and retains its native PNG/JPEG input limitation.

New image `7da698b8c89010abdf4ad602eb62700ade6d610b61e70c96cff7ac3856ffea7a`
(version 1.6.1) passed all eight identified codec requests on the existing WSL2
Blackwell host: PNG, JPEG, lossless WebP and lossy WebP each recognized both
the red square and blue circle with normal `stop` completion. Two additional
transparent WebP requests (lossless/lossy) correctly recognized the red square.
The installed converter's decoded RGBA bytes matched the WebP decoder exactly;
alpha checksums also matched the original fixture, including transparent and
half-transparent pixels (alpha extrema 0 and 128). The offline API suite passed
19 tests, including every alpha value 0..255, mixed PNG/WebP images, exact
Content-Length, request preservation, invalid inputs and streaming responses.
Real MCP `image_status` calls also passed over IPv4 and IPv6.

Evidence, fixture/request/response checksums and image/model/container identity
are retained under `results/vlm-webp-proxy-20261024/`. These are functional
checks, not comparative timing benchmarks. The earlier native-backend failures
below remain historical evidence of why gateway adaptation is necessary.

## VLM input codecs — October 24, 2026

Eight actual `/v1/chat/completions` requests tested a red square and a blue
circle, each encoded as PNG, JPEG quality 95, lossless WebP and lossy WebP
quality 90, with matching MIME types in base64 data URLs. Both PNG and both
JPEG requests correctly identified color and shape and finished with `stop`.
All four WebP requests returned HTTP 400, `Failed to load image or audio file`.
Thus WebP decoding is unsupported in this tested VLM backend; convert to PNG
or JPEG first. Image-generation REST/MCP codecs are a separate capability.

Measurements used the running Blackwell source backend on RTX 5070 Ti Laptop
under WSL2, image `41db916f19e8ee07b379343d4f8c833fd996086a10bf57b3427270bce66e1f1c`
(version 1.6.1). Evidence under `results/vlm-codecs-20261024/` includes identified
container/image/model hashes, checksum-bound fixture files, requests, successful
responses, failed response bodies in the summary, and the server log. These
are functional codec checks, not speed benchmarks. Other GPU backend builds
were not runtime-tested for this codec check.

## Public IPv4/IPv6 listeners — October 23, 2026

A reproduced WSL2 failure accepted localhost IPv6 TCP connections but reset
HTTP because the public applications listened only on IPv4. Public REST and
MCP now share an explicitly dual-stack socket (`IPV6_V6ONLY=0`), and direct
llama-server uses `--host ::`. The supervised LLM remains on private IPv4
loopback. `run.sh` defaults to `BONSAI_BIND_ADDRESS=all`, omitting the host IP
in both port publications; explicit IPv4/IPv6 addresses select a host binding.
This follows [Podman's port publication contract](https://docs.podman.io/en/latest/markdown/podman-run.1.html#publish-p-hostip-hostport-containerport-protocol).

New measurements used image `41db916f19e8ee07b379343d4f8c833fd996086a10bf57b3427270bce66e1f1c`
on the existing RTX 5070 Ti Laptop / WSL2 host with Podman 5.7.0. Real vision
responses completed normally over IPv6 loopback, localhost and host IPv4;
REST health/model discovery and MCP `image_status` passed through all three
addresses. LLM-only completions also passed all three. Six fresh HTTP-only
containers checked Pasta and Bridge with default dual-stack publication,
a specific host IPv4 NIC, and IPv6 loopback binding: all 18 positive/negative
HTTP reachability checks passed. These network checks use the image's public
listener without loading a second CUDA runtime. Linux/WSL startup fixtures
also verify CDI versus dxg selection with identical default public ports.
The bundled API suite passed 16 tests, including actual IPv4/IPv6 socket use.

Evidence is retained under `results/network-binding-20261023/`. The host has
no globally routed IPv6 address, so remote routed IPv6 and a full native-Linux
NVIDIA CDI GPU run were not measured. That historical offline run stopped at the obsolete image-service default
fixture; it was corrected and the full runner passed on November 11. Targeted network, request,
configuration, API client, benchmark and supervisor checks passed.

## Ternary image generation and 4 GB experiments — October 23, 2026

See [image memory study](docs/research/image-memory.md) for the source review, pinned model
and adapter revisions, original six-image baseline, optimization sequence and
per-image measurements. The CUDA GemLite diffusion model needs a separate image runtime; it cannot
be loaded as a second model by the existing llama-server. REST owns this
runtime and MCP forwards requests to REST.

The current comparison uses explicit warmups and a separate complex 512-square
quality review. Timing medians are from three measured requests after two full
excluded warmups **at each resolution**. Allocated peaks are maxima over those
three warmed requests, excluding startup/warmup. Staged model reload time stays
inside each request.

| Warmed mode | 512 time s | 512 allocated GB | 1024 time s | 1024 allocated GB | Complex 512 quality |
| --- | ---: | ---: | ---: | ---: | --- |
| Baseline, native encoder / all resident | 2.07 | 5.25 | 6.69 | 7.16 | 33/40 |
| Staged native / full VAE | 8.26 | 3.12 | 12.94 | 3.12 | 33/40 |
| Staged native / tiled VAE | 8.17 | 3.12 | 13.31 | 3.12 | 33/40 |
| Staged small CPU encoder / full VAE | 3.48 | 1.76 | 8.13 | 2.74 | 27/40 |

The four quality prompts test ten visible criteria each: object counts/spatial
relations, people/clothing/held-object binding, exact shop lettering, and scoped
food counts/placements. All fit both real tokenizers (134–151 tokens including
chat template). The score measures prompt compliance, not aesthetics or a
statistical model ranking; one unclear small-encoder lettering criterion counts
as unconfirmed. All ten comparable native/full-VAE PNGs (six timing images and
four complex images) are byte-identical to baseline. Tiling retains scene errors
but changes colour/contrast. The small encoder also makes shape/count/placement
errors, while improving the dog and main shop title in these particular seeds.

The original sequential first requests were **not independently cold starts**:
512-square compiled shared kernels first, and the following 1024-square request
reused them. Their initial timings remain historical diagnostics in
[image memory study](docs/research/image-memory.md), not the current warmed comparison.
Evidence: `results/image-warm-quality-20261023/`; retained metrics and all visual
observations: [warmed comparison](data/research/image/warmed-comparison-20261023.json).
Native warmed reserved peaks are about 3.17 GB; a physical 4 GB GPU remains
untested. All image-only comparisons keep the LLM disabled and preserve its
32,000-token runtime default and CUDA0 placement.

## Packing recheck and PTQ kernel review — October 3, 2026

The local model profiles were **not swapped**: PTQ1_0 Lean is GGUF type 143,
6,297,658,848 bytes, SHA256 `1e33c571a5ce7a9a3e42474d66192923d5a6d77da7fb3a22986dc809522b5685`;
PQ2_0 MTP is type 142, 7,557,178,656 bytes, SHA256
`78df4279d40ebebdccfd2dae0e9d4847afee52e94f48f3542ae9437220dbd847`.
These hashes agree with all six checksum-verified recorded benchmark selections
([identity recheck](data/research/pq2-0-mtp-20261003/identity-recheck.json)). The pinned backend
enum explicitly maps 142 to PQ2_0 and 143 to PTQ1_0.

A deeper search found conflicting first-person reports in
[CPU kernel PR #206](https://github.com/PrismML-Eng/llama.cpp/pull/206) and
[model discussion #12](https://huggingface.co/prism-ml/Ternary-Bonsai-2-27B-gguf/discussions/12):
roughly 0.89% PQ2 codes reportedly represent +2, making PTQ packing lossy.
The PQ2 codec can represent +2, so that possibility required checking the actual
files rather than relying on the ternary wording of the model card.

Two independent local scans resolve this for **our exact pins**. A NumPy scan
counts all 26,869,760,000 main weight codes: 9,042,815,129 minus-one,
8,802,946,533 zero, 9,023,998,338 plus-one, **zero plus-two**. A separate native
C++ comparison decodes all 402 main tensors: **zero different codes and zero
different FP16 scale blocks** between PQ2 and PTQ. All 464 remaining tensor
stored spans, tokenizer metadata, Hadamard metadata and architecture metadata
also match. This establishes stored inference-weight equivalence for these files,
including MTP; it does not guarantee identical floating-point kernel outputs.

If the PQ2 scale bytes are incorrectly treated as 2-bit weights, they yield
242,976,534 apparent code-3 values. This demonstrates a possible counting trap,
but does not reproduce the reported 229,633,025 count or establish the cause of
that upstream report. We have not scanned its exact original artifact, which is
not identified there by a SHA256; no general claim about all PQ2 checkpoints follows.
[Full comparison](data/research/pq2-0-mtp-20261003/packing-full-comparison.json),
[independent histogram and sample](data/research/pq2-0-mtp-20261003/packing-audit.json).

Reproduce the full comparison using the already downloaded model cache and a
local C++ compiler; it does not run inference, download models or change backends:

```bash
python3 -B data/research/pq2-0-mtp-20261003/audit-packing.py \
  --model-dir "$PWD" --output /tmp/bonsai27/packing-recheck.json
```

### Why the prefill comparison changed

The earlier answer overstated the relevance of the model card's PQ2 prefill lead.
Merged [PR #214](https://github.com/PrismML-Eng/llama.cpp/pull/214) removes divergent
PTQ unpacking and enables wider MMQ tiles. Its author reports PTQ pp512 rising
from 630 to 1304 tok/s on RTX 4070, approximately matching PQ2. A later reviewer
reports PTQ pp512 1881 to 3962 on RTX 5090. These are external kernel-development
measurements, not local tests. Our pinned source `f13265492743209a0fbedc2a2781af3f5f0eab13`
contains the branch-free loader and wide tile entries. The old short-prompt table
therefore cannot establish a persistent PQ2 speed advantage on this backend.
This is a concrete reason the local near-parity is plausible, rather than evidence
of reversed labels; it is not a diagnosis of the measured 4.15% difference.

For long context and MTP, numerical equivalence still needs care: upstream
[PR #285](https://github.com/PrismML-Eng/llama.cpp/pull/285) reports prompt-dependent
changes between draft-on and draft-off greedy continuations as Flash Attention
batching changes its reduction split. Its tiered host KV proposal is not part of
our CUDA0-only configuration. Neither allocating a large window nor matching one
continuation proves accuracy across that entire window.

### Further optimization candidates without changing model precision

Static review of the pinned PTQ source identifies these candidates, **not measured
speedups**. No runtime or kernel has been changed.

| Priority | Candidate | Reason and exactness condition |
| --- | --- | --- |
| 1, prefill | Fuse Hadamard and MMQ-compatible activation quantization; reuse prepared activations across compatible consumers | Existing FWHT/Q8 fusion is gated to MMVQ, so it excludes large prefill batches. Shared MMQ Q8 reuse exists for DGX Spark/Q1/Q2/PQ2 but excludes our SM120/PTQ profile. Preserve transform/quantizer arithmetic, padding/layout, alias safety and graph lifetimes; first trace whether repeated preparation is material. |
| 2, prefill | Reuse the scale already fetched by the PTQ tile unpacker | Word 6 contains the FP16 scale; a separate loop loads scale entries again. Populate the same tile with identical scale conversion and synchronization, avoiding new divergent work or shared-memory races. |
| 3, decode | Reuse activation loads across the fused main/gate dot products | The `has_gate` path calls the block-dot helper twice with the same activations. Combine independent row sets while preserving each output's integer dots, fold order, FMA and invariant epilogue. Increased registers may cancel any benefit. |
| 4, graph preparation | Precompute validated consumer/alias relationships | FWHT eligibility scans all later nodes for each candidate. Cache only for a stable graph generation with correct invalidation. CUDA graph replay already avoids this work, limiting the possible gain. |
| 5, host overhead | Skip DGX-only consumer-map construction on SM120 | `gb10_shared_q8_consumer_counts` is built before the capture/replay conditional on every call; all consumers are gated to DGX Spark (1210), while our GPU is 1200. Architecture gating can preserve exactly the same GPU work. Measure the host-cost share before expecting a material speedup. |

Wide tiles, branch-free unpacking, exact activation sums, eligible FWHT/Q8 fusion
and CUDA graph reuse are already present. Turning off the invariant flag or
changing reduction association is not an established quality-free optimization:
the source itself documents changed near-tie continuations with the faster
four-accumulator epilogue. Retain precision and current arithmetic when testing
memory/launch optimizations. Before implementation, profile the 30k workload to
separate PTQ matmul from attention, recurrent state and preparation. Then validate
exact affected-kernel outputs and representative logits, followed by identified
interleaved timing and fresh API/vision/coding QA. No percentage improvement is
promised without measurement.
[Source locations and review](data/research/pq2-0-mtp-20261003/kernel-review.json).

## PTQ1_0 versus PQ2_0: research and local test — October 3, 2026

“PQ1” here means the existing **PTQ1_0 MTP Lean** profile. PQ2_0 is
an optional image; PTQ1_0 remains the default.

### Representation, quality and external performance

Both packs represent ternary weights with FP16 scales per 128 weights and the
same Hadamard rotation. PTQ1_0 uses dense trits; PQ2_0 uses 2-bit slots.
Consequently, extra storage does not imply extra numerical precision. Inference:
packing alone should not improve coding, recall or prose; different kernels can
still produce numerical differences. Official base sizes are 5.95 versus 7.21 GB.
Prism reports these short-prompt results, **not measurements on this host**:

| GPU | PTQ1_0 PP512 tok/s | PQ2_0 PP512 tok/s | PTQ1_0 TG128 tok/s | PQ2_0 TG128 tok/s |
| --- | ---: | ---: | ---: | ---: |
| RTX 5090 | 1805 | 3893 | 120.5 | 129.9 |
| RTX 4090 | 1645 | 3124 | 91.1 | 81.2 |
| H100 | 1237 | 2830 | 86.9 | 113.9 |

Cheap unpacking favors PQ2 prefill; lower weight traffic can favor PTQ1 decode.
PP512 is not a 30k-context server/MTP benchmark. The common backbone advertises
262K context. Its coding average is 89.42 and BFCL v3 tool calling 74.92; these
are model-level results, not a packing comparison or a repository-agent evaluation.
[Primary model card](https://huggingface.co/prism-ml/Ternary-Bonsai-2-27B-gguf).
No controlled packing-specific long-context, agentic coding or German prose
comparison was found in the reviewed primary sources.

### Local 30,000-token measurements

Three fresh PQ2 containers used the identical request, native Blackwell executable
and flags as the earlier PTQ baseline, apart from the model path. Defaults remain
batch 2048 / microbatch 512, context 32000, q8_0 main/draft KV, Flash Attention,
MTP depth 2 and medium thinking. The file has exactly 30000 tokenizer tokens;
the rendered chat has 30009. All requests had zero cached tokens and completed
normally with reasoning, 450 completion tokens and a correct risk summary.

| Profile | Prefill runs (s) | Mean ± sample SD (s) | Mean tok/s | Global VRAM peak (MiB) |
| --- | --- | --- | ---: | ---: |
| Earlier PTQ1_0 baseline | 54.965 / 54.468 / 56.193 | 55.209 ± 0.888 | 543.65 | 10715 |
| New PQ2_0 MTP | 56.608 / 58.929 / 56.959 | 57.499 ± 1.251 | 522.07 | 11398 |

PQ2 took **4.15% longer** in this workload. The baseline was recorded earlier,
not rerun or interleaved. VRAM is global GPU usage, includes other processes,
and sampling can miss brief peaks; the observed difference is 683 MiB, not an
isolated model allocation. This is insufficient to diagnose the cause or claim a
general PQ2 slowdown. Long prefill also contains attention/recurrent-state work,
so packing throughput alone cannot predict end-to-end performance.
[Measurements and identities](data/research/pq2-0-mtp-20261003/measurements.json).

The selected 7,557,178,656-byte model is pinned to revision
`5edf5f552d45e40b81f0255a8bb443af35850722`, SHA256
`78df4279d40ebebdccfd2dae0e9d4847afee52e94f48f3542ae9437220dbd847`.
The [upstream card](https://huggingface.co/decent-jawfish/bonsai-2-27b-mtp)
identifies an unchanged official PQ2 body with an added MTP head. Our GGUF
inventory independently confirms identical tokenizer metadata and byte-identical
stored spans for all 15 MTP tensors compared with PTQ1_0 Lean. Both have 866
tensors; 402 main tensors change packing type 143 to 142. The subsequent full
codec audit now verifies every main weight code and FP16 scale, plus all other tensor spans and runtime metadata (see recheck above).
[Inventory](data/research/pq2-0-mtp-20261003/gguf-inventory.json).

The image `localhost/bonsai2-27b-pq2-0:1.5.1` is built locally from a dirty
immutable development snapshot, with model pins in its labels/receipt and all
four backend profiles retained. PTQ image tags are preserved. Offline regressions,
real CUDA runtime checks and fresh 16k/8k API QA passed, including 15k recall,
CPU BF16 vision and three coding tasks in the restricted Python container.
All 18 final audit checks passed. An earlier audit rejected the PQ hash because
it only recognized PTQ; it is retained as failed evidence. The updated audit
checks shared known pins and rejects unknown/mismatched profiles.
[Fresh validation](data/research/pq2-0-mtp-20261003/validation.json).
These functional probes do not establish comparative agent quality or fluency.

### Long context, agent loops and language

Prism documents malformed or looping tool calls as a model limitation. It also
reports cache misses when earlier reasoning or tool calls are re-rendered; omitting
past reasoning from subsequent requests is its workaround. Output limits include
thinking, and exhaustion can appear as poor non-English output. Medium effort
shortens reasoning; the packing change does not fix these behaviors.
[Known issues](https://huggingface.co/prism-ml/Ternary-Bonsai-2-27B-gguf/blob/b072e1d3b35a0a630cece372c2127528e0994386/KNOWN_ISSUES.md).

Prefix reuse, checkpoint restoration of hybrid state, RAM prompt-cache storage
and cache shifting are distinct mechanisms. The official cache guide recommends
checking actual processed-token counts and checkpoint logs, with a full-prefill
control; its suggested speculative-disabled experiment cannot simply be assumed
to work with our MTP settings. We retain the authorized runtime defaults.
[Prompt-cache guide](https://github.com/PrismML-Eng/Bonsai-demo/blob/main/PROMPT-CACHE.md).

For this 12 GB notebook and long prompts, retain PTQ1_0 and default batches:
the measured PQ2 profile provides no prefill benefit and less observed memory
headroom. For agent workloads, the next useful experiment is an identified
multi-turn tool conversation measuring cached versus processed tokens and
end-to-end latency, followed by interleaved packing runs. No format-specific
advantage in long-context accuracy, agent reliability or expression is established.


## Corrected 30,000-token batch comparison — October 3, 2026

`tests/fixtures/longcontext.msg` now contains exactly 30,000 tokens verified with the actual
backend `/tokenize` endpoint, using `add_special=false` and `parse_special=false`.
The 135,577-character ledger was calibrated through tokenization/detokenization;
its medium-thinking chat template yields 30,009 API prompt tokens. These counts
were rechecked in each of six fresh measurement containers.

| Setting | Prompt seconds, three runs | Mean ± sample SD | Mean prompt tokens/s | Sampled global peak VRAM |
|---|---|---|---|---|
| Defaults: batch 2048 / microbatch 512 | 54.965 / 54.468 / 56.193 | 55.209 ± 0.888 s | 543.65 | 10,715 MiB |
| Batch 4096 / microbatch 2048 | 59.268 / 60.129 / 57.163 | 58.853 ± 1.526 s | 510.13 | 11,333 MiB |

The larger-batch variant took 6.60% longer on average and used 618 MiB more
sampled peak global VRAM. Three baseline runs preceded three candidate runs;
they were not interleaved. This result concerns one full 30,000-token prompt
on this WSL2 RTX 5070 Ti Laptop host and does not establish general performance.

All six runs used the same image 1.5.0, native Blackwell executable, model hashes,
and request payload, retaining 32,000 context, MTP=2, medium thinking, CPU BF16
vision, q8_0 caches, Flash Attention and `GGML_CUDA_BATCH_INVARIANT=1`. The
completion cap remained 4096, while the prompt left 1,991 context tokens; all
responses stopped normally without truncation or overflow. Every run processed
all 30,009 prompt tokens with zero cached input. The three ledger risks and
plausible mitigations appeared in every final answer. This scoped check does
not replace general functional QA.

Prompt times come from API `timings.prompt_ms`, corroborated by server logs.
HTTP wall times including generation were 69.40–77.16 seconds. Concurrent global
GPU telemetry targeted 200 ms plus query duration (per-run median 243–254 ms).
It includes other host GPU memory and may miss short-lived peaks.

The [corrected retained record](data/research/longcontext-30k-tokens-20261003.json)
contains image/executable/model identities, tokenizer verification, arguments,
all six timings, completion checks and per-run evidence checksums. Raw data,
generation code and frozen benchmark driver are stored locally under
`results/longcontext-30k-tokens-20261003T170547Z/`. The earlier character-based
measurement below remains historical; runtime defaults are unchanged.

## Earlier 30,000-character batch comparison — October 3, 2026

The earlier prompt snapshot contained exactly 30,000 characters and produced
6,547 API prompt tokens. That snapshot remains in the raw evidence directory;
`tests/fixtures/longcontext.msg` has since been corrected to 30,000 tokenizer tokens. Six fresh
containers used the same image 1.5.0,
native Blackwell executable, model hashes and request payload, with 32,000
context, MTP=2, medium thinking, 4096 completion tokens maximum, CPU BF16
vision and batch invariance enabled. All six returned nonempty reasoning and
answers with `finish_reason=stop`; no input tokens were cached.

| Setting | Prompt seconds, three runs | Mean ± sample SD | Mean prompt tokens/s | Sampled global peak VRAM |
|---|---|---|---|---|
| Defaults: batch 2048 / microbatch 512 | 14.862 / 14.639 / 15.048 | 14.850 ± 0.205 s | 440.94 | 10,612 MiB |
| Batch 4096 / microbatch 2048 | 14.761 / 14.502 / 15.219 | 14.827 ± 0.363 s | 441.72 | 11,211 MiB |

The observed mean processing-time reduction was 0.15%, smaller than run
variation, with 599 MiB more peak global VRAM. This single prompt provides no
material evidence of a speed gain. Baseline runs preceded candidate runs;
they were not interleaved. These are new measurements from the WSL2 RTX
5070 Ti Laptop host, not other platforms or a 30,000-token context test.
Prompt times come from API `timings.prompt_ms`, corroborated by server logs;
HTTP wall times including generation were 29.64–30.51 seconds. Global GPU
telemetry ran concurrently, targeting 200 ms plus query duration, and does
not attribute all memory to the container or guarantee capture of brief peaks.

The [retained record](data/research/longcontext-batch-20261003.json) includes
image, executable and model identities, arguments, timings and per-run
evidence checksums. Raw data and the frozen benchmark driver are stored
locally under `results/longcontext-20261003T163345Z/`. This scoped measurement
does not replace the general functional QA suite. Runtime defaults are unchanged.

Current runtime policy: GPU-only language model/MTP/cache, CPU BF16 vision,
Flash Attention, q8_0 main/draft caches, MTP depth 2, exactly 32,000 context
tokens, and medium reasoning for benchmarks. See [README.md](README.md) for
current operation and [completed optimization plan](docs/history/optimization-plan-20261002.md) for cleanup acceptance.
Historical settings and measurements below retain their original scope; they
are not new measurements or proof of untested platforms. Source citations,
artifact hashes and caveats remain in the dated pages and data/research/.

The [original research context](docs/research/original-context.md) preserves
the initial research dates and host diagnosis.

The headings below preserve previous research anchors as links to their new
locations. The September 30 audit is [archived](docs/history/repository-audit-20260930.md).

## Model and versions

[Retained research and sources](docs/research/model-and-runtime.md#model-and-versions).

## MTP variants considered

[Retained research and sources](docs/research/model-and-runtime.md#mtp-variants-considered).

## Server fork and reasoning settings

[Retained research and sources](docs/research/model-and-runtime.md#server-fork-and-reasoning-settings).

## Pinned artifacts and data layout

[Retained research and sources](docs/research/model-and-runtime.md#pinned-artifacts-and-data-layout).

## GPU placement and platform behavior

[Retained research and sources](docs/research/model-and-runtime.md#gpu-placement-and-platform-behavior).

## Validation and observed speed

[Retained research and sources](docs/research/model-and-runtime.md#validation-and-observed-speed).

## Local image versioning added on 30 September 2026

[Retained research and sources](docs/research/20260930-runtime-and-desktop.md#local-image-versioning-added-on-30-september-2026).

## Model-cache startup validation (2026-09-30)

[Retained research and sources](docs/research/20260930-runtime-and-desktop.md#model-cache-startup-validation-2026-09-30).

## Automatic container backend selection (2026-09-30)

[Retained research and sources](docs/research/20260930-runtime-and-desktop.md#automatic-container-backend-selection-2026-09-30).

## CUDA detection without nvidia-smi (2026-09-30)

[Retained research and sources](docs/research/20260930-runtime-and-desktop.md#cuda-detection-without-nvidia-smi-2026-09-30).

## Runtime dependency and CUDA preflight audit (2026-09-30)

[Retained research and sources](docs/research/20260930-runtime-and-desktop.md#runtime-dependency-and-cuda-preflight-audit-2026-09-30).

## Podman Hyper-V GPU feasibility (2026-09-30)

[Retained research and sources](docs/research/20260930-runtime-and-desktop.md#podman-hyper-v-gpu-feasibility-2026-09-30).

## Model-mount flock failure (2026-09-30)

[Retained research and sources](docs/research/20260930-runtime-and-desktop.md#model-mount-flock-failure-2026-09-30).

## Follow-up repository audit (2026-09-30)

[Retained research and sources](docs/research/20260930-runtime-and-desktop.md#follow-up-repository-audit-2026-09-30).

## Hardening implementation and validation (2026-09-30)

[Retained research and sources](docs/research/20260930-runtime-and-desktop.md#hardening-implementation-and-validation-2026-09-30).

## Publishable rebuilds (2026-09-30 follow-up)

[Retained research and sources](docs/research/20260930-runtime-and-desktop.md#publishable-rebuilds-2026-09-30-follow-up).

## Desktop GPU option placement (2026-09-30 follow-up)

[Retained research and sources](docs/research/20260930-runtime-and-desktop.md#desktop-gpu-option-placement-2026-09-30-follow-up).

## Podman Desktop device form verification (2026-09-30 follow-up)

[Retained research and sources](docs/research/20260930-runtime-and-desktop.md#podman-desktop-device-form-verification-2026-09-30-follow-up).

## CDI API failure and WSL device mapping (2026-09-30 follow-up)

[Retained research and sources](docs/research/20260930-runtime-and-desktop.md#cdi-api-failure-and-wsl-device-mapping-2026-09-30-follow-up).

## Simpler Desktop GPU configuration (2026-09-30 follow-up)

[Retained research and sources](docs/research/20260930-runtime-and-desktop.md#simpler-desktop-gpu-configuration-2026-09-30-follow-up).

## Startup stages and failure diagnostics (2026-09-30 follow-up)

[Retained research and sources](docs/research/20260930-runtime-and-desktop.md#startup-stages-and-failure-diagnostics-2026-09-30-follow-up).

## 2026-10-01: RTX 4070 Ti SUPER performance investigation

[Retained research and sources](docs/research/20261002-performance-and-integration.md#2026-10-01-rtx-4070-ti-super-performance-investigation).

## 2026-10-02: official Z Lab Qwen3.8 DFlash2 test

[Retained research and sources](docs/research/20261002-performance-and-integration.md#2026-10-02-official-z-lab-qwen38-dflash2-test).

## 2026-10-02: three repeated MTP comparisons

[Retained research and sources](docs/research/20261002-performance-and-integration.md#2026-10-02-three-repeated-mtp-comparisons).

## 2026-10-02: unified native Linux NVIDIA installer

[Retained research and sources](docs/research/20261002-performance-and-integration.md#2026-10-02-unified-native-linux-nvidia-installer).

## Local repository integration — 2026-10-02

[Retained research and sources](docs/research/20261002-performance-and-integration.md#local-repository-integration--2026-10-02).

## Native Blackwell and DFlash experiments, October 2, 2026

[Retained research and sources](docs/research/20261002-performance-and-integration.md#native-blackwell-and-dflash-experiments-october-2-2026).

## Blackwell MTP depth comparison — October 2, 2026

[Retained research and sources](docs/research/20261002-performance-and-integration.md#blackwell-mtp-depth-comparison--october-2-2026).

## Blackwell MTP with reasoning enabled — October 2, 2026

[Retained research and sources](docs/research/20261002-performance-and-integration.md#blackwell-mtp-with-reasoning-enabled--october-2-2026).

## Standard policy and 32,000-token validation — October 2, 2026

[Retained research and sources](docs/research/20261002-performance-and-integration.md#standard-policy-and-32000-token-validation--october-2-2026).

## Repository cleanup acceptance — October 2, 2026

Three alternating baseline/candidate pairs measured 61.91 ± 0.57 versus
61.73 ± 0.61 decode tokens/s (sample SD), an observed −0.30% difference.
Highest global memory was 9,562 versus 9,583 MiB. All six conversations sent
identical chat payloads, used 32,000 context tokens with MTP=2/medium reasoning,
and counted 12,800 estimated thinking tokens each. Cache hits were 80.45%.
All 54 subsequent quality probes passed. Fresh 16k/8k functional QA passed
18 checks, including CPU vision and 23 restricted coding assertions.

The common compiler path rebuilt native Blackwell from the same pinned source,
compiler digest and package versions; Ada and both published bundles remain
included. CMake options/licenses/inventories are checked for both native profiles.
Three ELF library hashes changed on recompilation; byte reproducibility is not
claimed. Shared configuration, extracted benchmark client, portable UTC telemetry,
checksum-bound evidence, atomic reports and failure cleanup are covered by the
updated offline fixtures. Recorded numbers are from this WSL2 notebook, not
other platforms or a filled 32k window. See the
[measurement and identity record](data/research/repository-optimization-20261002/acceptance.json)
and [validation workflow](docs/validation.md).

## Image output codecs — October 23, 2026

The shared image REST service now converts native PNG output to JPEG or lossless
WebP for REST and MCP. The [codec validation](docs/research/image-formats.md#output-codecs--october-23-2026)
records real 512/1024-square tests, byte/pixel identities, encoding overhead,
MIME types and transparency fixture coverage. The recommended 16 resolution
presets are documented in the [image guide](docs/image-generation.md#recommended-output-resolutions).

The [reference-image experiment](docs/research/image-formats.md#reference-image-experiment-2026-10-23) records isolated ternary conditioning tests with one through four inputs, warmed timings, memory and manual image review.

The expanded [reference capability research](docs/image-references.md) covers
the official multi-image token path, distilled settings, explicit role prompts
and a three-seed, three-difficulty matrix. Its independent Klein comparison
identified and corrected a BF16 VAE tensor-layout discrepancy in the isolated
reference harness; the deployed text-to-image baseline remains unchanged.

A [single improved-prompt follow-up](docs/image-references.md#single-improved-prompt-follow-up-2026-10-23)
removed quadrant positioning and explicitly required one shared scene. The
output followed that composition but still mixed object identities; this
single cold qualitative sample is not a performance comparison.

The public reference-image policy is now capped at two inputs. This is a product
restriction based on local quality screening, not an architectural model limit.
REST/MCP now enable reference editing through `/v1/images/edits` with one or
two inputs. The official VAE preparation and token conditioning path from the
conformance-tested harness runs only in the REST CUDA owner. Multipart uploads
and JSON base64 data URLs are supported; MCP forwards JSON to this endpoint. Detailed per-source role,
identity and shared-scene instructions are required in reference prompts.

The rebuilt public integration reproduced all four one/two-reference source
PNG checksums from the corrected experimental medium cases exactly, including
requests through MCP and REST. Text-only output before/after editing stayed
byte-identical. These functional checks establish transport/conditioning
consistency, not an improvement in identity preservation or a new performance
benchmark. See [validation](docs/validation.md#public-reference-edit-integration-2026-10-23).

The [persistent-VAE and encoder-prefetch comparison](docs/research/image-performance.md#persistent-vae-and-next-request-encoder-2026-10-23)
records the new idle GPU residency, warmed before/after request latency, RAM,
allocator peaks and sampled device-memory increments. The image target remains
4 GB total application VRAM; allocator counters alone do not prove it. All ten
performance/complex-quality comparison PNGs are byte-identical to the prior
host-cache baseline.

The host startup command now forwards a fixed, explicit list of supported image
settings, with visible empty/numeric fallbacks instead of prefix discovery and
argument arrays. Empty values select defaults inside `Settings.read()`; literal
zero remains explicit. Profile-dependent engine, token limit and allocator
defaults remain in the container. Internal supervisor variables are excluded
from host forwarding. See [startup structure](docs/development.md#host-startup-script-structure)
and [configuration semantics](docs/configuration.md#image-service-variables).

A warmed concurrent 32,000-context LLM + 1024-square image test completed ten
text exchanges and three images without OOM. Device-wide peak was 11.52 GiB
while an image was computing, 11.54 GiB over the full conversation. Application
attribution is only an estimate (10.00–10.85 GiB), because WSL exposes no process
VRAM counter and background usage changed. This was a configured 32k context,
not a filled-32k prompt. See [concurrent VRAM evidence](docs/research/image-performance.md#concurrent-llmimage-vram-measurement-2026-10-23)
and `data/research/image/combined-32k-vram-20261023.json`.

Both services now default to enabled (`BONSAI_IMAGE_ENABLED=1`,
`BONSAI_IMAGE_LLM_ENABLED=1`) in the host script, container environment and
runtime settings. Set `BONSAI_IMAGE_ENABLED=0` for the direct LLM-only path.

Repository cleanup moved the completed plan to
[development history](docs/history/optimization-plan-20261002.md), the 30k-token
input to `tests/fixtures/longcontext.msg`, and removed redundant root research
redirects. Host startup, preparation and downloads now default to the caller’s
`./models` cache, keeping downloaded weights out of the project root.

Host prefetch now includes selected image weights, encoder, VAE, tokenizers and
licenses. `download_models.sh` shares artifact selection and flat names with
the runtime manifest, and uses the supervised shared shell downloader for
reuse/verify/repair. Both services are selected by default; their enable flags
and the image encoder select the required subset. See [model cache](docs/model-cache.md).

Small-encoder container smoke test (2026-10-23): `run.sh` selected `small-cpu`
and `reference-v1`, verified/reused the pinned small encoder and adapter, and
completed two excluded warmups followed by three 1024-square, four-step REST
requests (8.190 / 8.031 / 8.055 s; median 8.055 s). Reserved CUDA allocator peak
was 2.892 GB, allocated peak 2.738 GB and lifetime peak process RSS 5.968 GB.
These are image-process counters, not whole-device VRAM. MCP generation also
passed. All five REST PNGs share SHA256
`bea9ae286825b7f1a9ee7b2f50e7aab04d1410d4f6d8b2fe5ebcb7569f6a7e13`.
Visual inspection confirmed the fox, snowy watercolor scene and bonsai in a
blue pot; this functional smoke test does not replace the earlier complex-prompt
quality comparison. Local evidence: `results/small-cpu-container-20261023/`.
REST and MCP reject more than two references. The experimental reference-v1
path rejects any reference input with an explicit REST error propagated by MCP.

### Image library deduplication (2026-10-23)

A separate Containerfile packing stage now groups backend shared libraries by
size, permissions and SHA256. Identical files are stored once under
`/opt/bonsai/shared-libs/<sha256>/`; relative links preserve each backend's
library search path. Different library versions remain separate. Original
published/source runtime bundles, manifests and license files are unchanged.
Only the packed backend tree enters the final image; removing duplicates after
copying them into final-image layers would not reduce the distributed bytes.
The packing helper is checksum-recorded in the build receipt.

Local Podman image metadata reports 12,148,944,780 bytes before optimization
(image `97e52cb94c00`) and 10,027,225,293 bytes afterward (`917bbdac57db`):
2,121,719,487 bytes saved, or 17.46% of the uncompressed image size. The packing
step itself removed 2,121,714,592 duplicate bytes, primarily three identical
cuBLAS/cuBLASLt copies and two identical NCCL copies. Registry transfer sizes
were not measured. All four backends remain packaged: Ampere/Ada published,
Blackwell published, specialized SM89 Ada and specialized SM120 Blackwell.

All original SHA256 inventories pass inside the packed image. Full dependency
checks pass with the actual WSL CUDA driver for all four backends, including
the missing-driver-before-download negative checks. Real inference was tested
on the RTX 5070 Ti Laptop (SM120); no new physical RTX 30xx/40xx measurements
were made. The identified 16k/8k QA suite passed text, long context, BF16 CPU
vision, MTP and three sandboxed coding tasks. The bundled Python passed all 15
image API contract tests and all six real-CUDA image residency tests.
Evidence: `results/image-size-20261023/` and
`results/runs/20261023T184427Z-634284/`.

The broader offline fixture run retains two unrelated failures:
`test-image-service.py` expects image generation disabled by default, although
current shared defaults enable it; `test-backend-prepare.py` omits the image
model-cache helper from its temporary repository. Socket-dependent fixtures
passed when rerun outside the restricted sandbox. These failures do not affect
the successful runtime checks above. Multi-stage Podman layer spooling exceeded
the host's RAM-backed `/tmp`; the successful build used the supported `TMPDIR`
override with a disk-backed directory under ignored `results/`.

The default staged/native image engine also passed live 256x256, four-step REST
and MCP generation. Both returned the identical PNG with SHA256
`9e80c99e5029b47265eea0894538cfed8b5ef9d527c0876a710ca0e47fd17e0a`.
Visual inspection confirmed a red fox, bonsai in a blue pot, and snowy trees in
a watercolor style. This was a functional smoke test, not a timing or quality
benchmark. The original running service was restored afterward.

### 2026-11-13: Synthetic reasoning study and additional deployment target

The identified synthetic 60-task baseline completed all 60 measured tasks after six
excluded warmups: 120,379 generated tokens and 2,626.268 task-generation seconds.
Two proof tasks reached the 8192 per-attempt cap with no final answer; 58 normal
returns are an execution count, not 58 correct answers. Substantive quality awaits
restricted software checks and two independent blinded prose reviews. The
unchanged bounded and sparse-fallback references are running sequentially;
no completed optimized synthetic comparison is claimed yet. Preregistration,
review protocol and execution metadata are retained under
`data/research/synthetic-reasoning-20261113/`; raw evidence is under `results/`.

The user supplied `codex@mintai` as an additional actual deployment system.
Direct driver initialization and a disposable NVIDIA-CDI container accessed its
RTX 4070 Ti Super (SM89). Rootless Podman is available. The current WSL host also
remains a deployment target; unavailable other machines are untested. Credentials
are never retained in project files. A separately pinned, opt-in
`ada-reasoning` profile builds the newer Prism source and mandatory unchanged
controls patch for SM89 without replacing the standard Ada runtime. Its native
build is in progress. Tooling fixtures pass for exact patches, resume isolation,
profile labeling and immutable image staging; neither compiler success nor these
fixtures establish inference compatibility. Each device requires its own warmed
baseline/candidate comparison on the same identified image.

Synthetic reference update: bounded-delimiter128 has now completed and passed the
60-task evidence audit. It uses122,844 generated tokens and2852.768 task-wall
seconds:2.05% more tokens and8.62% more time than the unchanged synthetic reference.
Quality is still pending; ancillary transfers confound the sequential timing.
Thirty-seven first attempts cap after visible output has begun, and38 tasks retry.
All attempts are charged. The sparse-fallback reference is now running. This
negative development result does not overwrite earlier original-suite outcomes.

The fresh SM89 controls runtime now passes the native reasoning/UTF-8/state tests
and all257 selected PTQ1_0 CUDA operation checks. The experimental image is being
built through image_build.sh; actual controls API validation remains pending.
The upstream build fetched a latest UI fallback after a failed pinned UI asset;
UI assets are not fully pinned, although native source/patch/compiler provenance
is retained. No SM89 end-to-end speed or quality result is claimed.

The SM89 experimental image now passes actual API functional gates, including
disabled equivalence, active diagnostics, Unicode, natural early end and
cancellation/slot reuse. An initial unsupported margin request failedHTTP400 and
is retained separately; supported margin20 passes. Ten returned functional calls
cost3228 excluded generated tokens; a deliberately cancelled call has unknown
usage. The separately warmed full60 baseline and bounded cohort now runs on this
identified image. No VM benchmark or quality conclusion is available yet.

All three WSL synthetic references are now complete and checksum-audited, with
six excluded warmups each. Baseline uses120,379 generated tokens and2626.268
task seconds, bounded-delimiter122,844 and2852.768, and sparse fallback
margin12-128111,713 and2586.686. The latter saves7.20% generation but only1.51%
task time relative to baseline. The unchanged restricted software checks pass
19/20,15/20 and15/20 respectively, already ruling out a quality-preservation
claim for either bounded policy on this development suite. Independent prose
reviews are saved before reconciliation; whole-suite accuracy remains pending.
Review anonymization removes policy metadata but is not complete contextual
blinding: both reviewers previously saw aggregate operational diagnostics.

The native punctuation-grace controller passes its predeclared functional
contrast: active phase changes at134,156 and146 accepted reasoning tokens
including prefill, before the256 native budget, on three public prompts. All12
excluded contrast calls are retained and cost6144 generated tokens. All later
answers hit the512 total cap, so this establishes function, not efficacy.
The complete60-task candidate is running with unchanged graders and at most
one fully charged original-request fallback. Sources remain frozen during it.

The separate SM89 baseline completes60 measured tasks:142,551 generated tokens
and1304.682 task seconds, with54 normal returns and6 caps. These are execution
counts rather than accuracy. Its separately warmed bounded comparison and
post-cohort identified runtime QA are pending. Device timings are not pooled.

The full WSL quality assessment is now complete: baseline44/60, bounded40/60,
and sparse fallback40/60 under the unchanged full-credit criteria. Two independent
initial prose reviews and blind reconciliation precede source-policy unblinding;
all software checks use the original restricted executor. Bounded loses four
baseline passes and gains none; sparse fallback loses five and gains one. Both
therefore lose6.67percentage points on this development mix and fail the quality
gate. All180 answers are covered. Partial grades remain available, and metadata
anonymization does not remove reviewers' prior aggregate operational context.
See data/research/synthetic-reasoning-20261113/quality-summary.json.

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

### SM89 boundary-grace full synthetic cohort: rejected

The opt-in SM89 control candidate finishes all60 plus6 excluded warmups, with148004 generated tokens and1368.045338 summed task seconds. Identified evidence audits pass and every generated cost is known. Complete independently reconciled prose plus unchanged restricted executable grading gives41/60 (17proof,16software,8philosophy), compared with baseline45/60 and bounded40/60. Four baseline-correct tasks are lost, with no gains; generated tokens increase3.825% and task time4.857%. Against bounded, four gains coexist with three new losses and higher costs. Do not promote. The full metadata and review limitations are in data/research/ada-reasoning-sm89-20261113/boundary-candidate-quality-summary.json; raw evidence stays under ignored results/. This is a development stress mix, separate from the original120-task results.

The WSL boundary-grace full60 now also completes:40/60,128316 generated tokens,2974.777 task seconds; it fails the frozen quality/cost screen. Preferred verified quality summaries for both platforms are retained under data/research. An actual-tokenizer audit of annotated optional answer suffixes estimates5.03% full-cohort opportunity on WSL and8.61% on SM89, falling to4.58%/4.13% without the largest tail. These are not realized savings. They activate the preregistered requirement-preserving final-concision16-task development screen; no original benchmark scores are changed.

### Requirement-preserving final-concision component: SM89 rejected

The complete newly authored sixteen-task component uses32866 generated tokens and299.319 task seconds for baseline versus68720 and732.648 for the fixed instruction. Full passes are9/16 versus10/16, but two baseline passes and additional mandatory criteria are lost; five candidate answers reach8192 tokens. The preregistered quality and cost gates fail. No original benchmark grades change. Frozen substantive prose consensus and unchanged isolated executable checks plus manual code inspection bind all32 answers to their raw evidence. See data/research/ada-reasoning-sm89-20261113/final-concision-component-verified-v2-summary.json.

An idle-runtime tokenizer diagnostic estimates reasoning24017→65586 and visible8801→3101 tokens. API completion counts remain authoritative and include both phases once. Five unfinished answers partly explain the reduced visible output. The system instruction changes reasoning behavior, so final-answer brevity does not imply less generated work. The WSL counterpart remains pending under its frozen deadline. A counterfactual stopping-label project is only a proposal: it requires a verified shared-prefix continuation contract and independent nonbenchmark intervention outcomes, not labels derived from final correctness.

The WSL counterpart subsequently times out within its frozen1200-second envelope. Baseline completes16 tasks at35783 generated tokens and838.758 task seconds; candidate returns11 answers with38942 known tokens and four explicit caps, then its twelfth request times out and four tasks remain unissued. Candidate total cost is null, not38942. The complete audit rejects the arm;143 indexed files and source snapshots verify. An additional later idle observation is retained separately from the original busy final state. No complete16 quality/time comparison, partial-set promotion or deadline extension is made. Four transport/audit tests and syntax/JSON validation pass after inference is idle. The preferred VM analysis is the separate verified-v2 summary, which also counts1→0 criterion deterioration and explicitly binds paired task/rubric/check snapshots.

## 2026-11-30: Bonsai-Inference on the SM120 target

The [design](docs/research/bonsai-inference-concept.md) and
[experiment record](docs/research/bonsai-inference-experiments.md) bind the
source fork, fixed text and Vision workloads, and runtime evidence to this
host. Text comparisons use the [stored v1 control](docs/research/llm-engine-reference-v1.md).

The selected source commit is `b7ccd9ecbd896de4cf5c10ed85e1d24c3ce9092c` (E00). Three warmed
blocks gave a weighted E2E ratio of 0.954
[0.935, 0.991] against the saved control
1.000 [0.954, 1.041].
The observed median is 4.6% lower, and the envelopes overlap. The original
inference arithmetic remains selected. The runtime keeps q8_0 K/V on CUDA0
and the BF16 image encoder on CPU. None of the screened kernel or host-copy
variants qualified to replace E00.

The normal `run.sh` launch passed model identity, arithmetic, long-text
retrieval, both image-dependent answers and health on IPv4, IPv6 and a
non-loopback host address. Benchmark peak global VRAM was
9,951 MiB across text and Vision versus
9,938 MiB for the reference. The
[comparison](data/research/bonsai-inference-20261130/E00.json) records per-phase medians and block
ranges.

The December 1 [E05 follow-up](docs/research/bonsai-inference-experiments.md#e05--planar-ptq-weight-reads-for-three-verification-columns)
compared PTQ weight layouts across the eight three-column verification
shapes. All compared output bytes matched. The planar variant increased
weighted kernel latency by 6.76% and 6.32% in the two measurement orders.
E00 remains the selected engine.

A warmed qualification of the [E04 PTQ prefill tile](data/research/bonsai-inference-20261201/E04.json)
passed text and Vision correctness. It reduced weighted E2E time by 0.38%
against E00, with overlapping block ranges. The [E06 occupancy hint](data/research/bonsai-inference-20261201/E06.json)
reduced registers without spilling, but the weighted decode-kernel result
changed direction when the measurement order was reversed. The
[E07 CPU Vision thread sweep](data/research/bonsai-inference-20261201/E07.json)
gave identical embeddings at all thread counts and inconsistent timing
gains across repeats. These results retain the E00 defaults.

[E08 GDN gate precomputation](data/research/bonsai-inference-20261201/E08.json)
produced identical outputs and recurrent snapshots. It reduced the combined
kernel time by 13–21% in a CUDA graph microbenchmark with the Bonsai prefill
shape. Production prefill uses eager launches and requires a separate
measurement of the two kernels and the request.

The [E09 runtime implementation](data/research/bonsai-inference-20261201/E09.json)
matched full logits at 75 recorded positions and the serialized q8_0 and
recurrent state bit for bit. A matched 4K CUDA trace measured 748.743 → 570.573
ms across recurrence, gate preparation, and fallbacks. Three unprofiled
blocks improved median 4K prefill from 691.11 to 724.58 input tok/s and 30K
from 596.05 to 621.88. The weighted subset ran 2.31% faster than the archived
E00 subset with overlapping block ranges, and Vision E2E increased 5.73%.
The comparison did not qualify E09 to replace E00. Both optional CPU Vision
stage diagnostics were suppressed at the measured log level.

The [E10 MTP depth crossover](data/research/bonsai-inference-20261201/E10.json)
kept identical answers, token counts, and cache counters across four warmed
blocks per depth. Short E2E was approximately 3.83 s with either depth.
With a 4K prompt, depth two decoded at 63.03 tok/s compared with 56.42 tok/s
at depth one. Depth one increased 4K end-to-end time by 3.8–4.1% across the
two orders. E00 retains depth two.

The [E11 integer Tensor Core trial](data/research/bonsai-inference-20261201/E11.json)
kept the exact FP32 outputs for both real-weight tensors and the guarded
tail. In a paired kernel screen, it took 2.71–2.77 times as long as native
DP4A for up/gate and 7.43–7.91 times as long for down with unpacking and
the exact output epilogue included. The implementation remains experimental.

E00 was selected at the end of this round. A fresh launch through `run.sh` passed short chat,
long-context text, both image-dependent responses, and the IPv4 and IPv6 API
checks with the q8_0 KV cache and MTP depth two.
[Final API check](data/research/bonsai-inference-20261201/selected-qa.json)

The next Bonsai-Inference round separates archived CUDA activity by
request phase. The measured generation windows already use vector
Attention. At 30K, its kernels and combine step account for about 1.46 s
of summed CUDA kernel time. The first independent runtime candidate skips
target sampler clones when bounded rollback covers the full draft.
[Plan, diagnostic evidence and candidate status](docs/research/bonsai-inference-next-round.md)
