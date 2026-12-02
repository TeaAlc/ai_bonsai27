# Bonsai-Inference experiments

Work began at 2026-11-30 19:16:29 UTC. The experiment cutoff is 21:56:29 UTC
and handoff is due by 22:16:29 UTC. The [design](bonsai-inference-concept.md)
records the architecture and Astra High review before implementation.

## Controls and decision rule

Use the [frozen v1 text reference](llm-engine-reference-v1.md) and its stored
raw blocks at `results/llm-engine-reference-v1-llama-cpp-20261130/`.
The [Vision supplement](../../data/research/llm-engine-reference-v1/vision-plan.json.gz)
repeats the same fixed question with a red square and blue circle. Each
fresh server runs two excluded and three measured requests per image at
temperature zero, medium reasoning, with prompt reuse disabled. The two
answers must remain image-dependent. Before measuring candidates, run only
this supplement on the pinned reference image and keep its evidence separate.
Use each case's prompt, completion, cache counters, stop reason, reasoning
and answer to verify that subsequent timing arms do the same work.

Native prefill and decode use v1's endpoints and token counters. Vision TTFT
includes the client upload, HTTP processing, image preparation and language
prefill. Its input token count includes image embeddings. Each engine runs
Vision on fresh servers with the same warmups and no text workload first.
The fork logs CPU resize/normalization and Vision encoder/projector times.
Measure launch-to-health separately, global VRAM at approximately 1 Hz, and
process peak resident memory with Linux VmHWM. Report medians and the range
of the three block medians. Group medians enter the fixed weighted E2E ratio
to reference. An eligible candidate beats the best qualified stand by at
least 3%, exceeds the conservative envelope of block variability, stays
within 3% on each primary track, and passes output, quality and memory gates.
A narrower follow-up screen supports rejection and triage.

```bash
work=results/bonsai-inference-20261130
plan=data/research/llm-engine-reference-v1
python3 -B tests/run-llm-engine-reference.py \
  --vision-plan "$plan/vision-plan.json.gz" --output "$work/reference-vision"
python3 -B tests/run-llm-engine-reference.py --image localhost/bonsai-inference:latest \
  --plan "$plan/plan.json.gz" --output "$work/E00"
python3 -B tests/run-llm-engine-reference.py --image localhost/bonsai-inference:latest \
  --vision-plan "$plan/vision-plan.json.gz" --output "$work/E00-vision"
python3 -B tests/compare-bonsai-inference.py \
  --text-reference results/llm-engine-reference-v1-llama-cpp-20261130 \
  --vision-reference "$work/reference-vision" --candidate "$work/E00" \
  --candidate-vision "$work/E00-vision" --output "$work/comparison-E00.json"
```

## E00 — full source fork, original inference arithmetic

- Base commit: `6722cb067b3c6bf40a66adf77cc1257c83ccc25e`.
- Hypothesis: the isolated Prism fork can preserve the original stream, Vision
  answers and v1 runtime contract while recording independent engine identity
  and CPU image preprocessing. Expect equivalent output and no material speed
  difference from implementation changes.
- Change: opt-in native SM120 build and image, reference reasoning-controls
  patch, Vision preprocessing measurement and executable/library identities.
- Independent Sol-6.2-Medium review reproduced the default build-argument
  regression, an API qualification reported for Vision-only, a mixed
  text/Vision setup, and incomplete evidence validation. E00 retains the
  default argument set, reports Vision-only qualification as unrun, measures
  matched standalone Vision blocks, and requires pinned identities, raw
  streams, checksums and equal per-case output and token counts.
- First build failed while provisioning optional mutable upstream UI assets.
  The API fork disables prebuilt UI in its pinned CMake configuration.
- Raw build logs: `results/bonsai-inference-20261130/build-e00.log` and
  `results/bonsai-inference-20261130/build-e00-no-ui.log`.
  Candidate and Vision control evidence use the commands above.
- Verified source commit: `b7ccd9ecbd896de4cf5c10ed85e1d24c3ce9092c`.
  Local image: `sha256:0d21cc9a03416f23907a470c0699048225d490ea7e60527053fdb1782325bdb6`.
  The offline regression suite passed. All 84 text requests across the three
  blocks reproduced the control's usage, cache counters, stop reason, reasoning
  and visible answers. The 16K/31K retrieval and API quality and tool roundtrip
  checks passed. Both image answers reproduced the matched Vision control.
- Selection: initial verified fork. The weighted E2E ratio was 0.954 with
  envelope [0.935, 0.991]. The control envelope [0.954, 1.041] overlaps it.
  The source uses the original inference arithmetic. The Vision stage messages
  used a library log level filtered by the default server configuration.
  Vision TTFT includes the entire input path in both arms. The comparator
  leaves the missing stage times absent for this exact image and checks the
  full workload hashes and server arguments.
- Raw comparison: `results/bonsai-inference-20261130/comparison-E00.json`.
  The [checked comparison](../../data/research/bonsai-inference-20261130/E00.json)
  names both text/Vision evidence hashes and contains each block median.

## E01 — bulk MTP verification-row copy

- Base source: E00. Hypothesis, recorded before editing the runtime: the
  one-slot, unmasked target produces dense next-token embedding rows. The
  per-row getter synchronizes CUDA for every row after it already completed
  the target decode. Validating the final row once and copying the same span
  should reduce host overhead in uncached 4K and 30K prefill. Keep the
  multi-slot copy and the small decode-batch path. Keep KV/state writes and
  MTP scheduling identical. Expect identical outputs and neutral decode.
  Reject if outputs change or warmed prefill savings stay below block
  variation. The best stand also requires the weighted E2E selection gate.
- Astra High prioritized this because the removed calls are present in the
  live one-slot path. CUDA sync duration includes GPU waits. Only the time
  spent on redundant, already-complete calls can be attributed to this change.
- Record the filtered E00 Vision stage diagnostics at the default verbosity
  in this build. Time the same operations and leave the profile settings alone.
- Sol-6.2-Medium traced the bulk copy through dense row storage, synchronization,
  ordering, sequence bounds and the image-embedding bypass, and found no runtime
  bug. The reviewer reproduced a false promotion by changing `[DONE]` markers in
  indexed reports while leaving the source streams intact. The comparator now
  replays raw SSE events and verifies latency, native timings, usage and output.
  The false-promotion fixture failed on retest, and replay preserved the E00
  report byte-for-byte. The terminal prefill MTP hook can fall after the native
  prompt timestamp. Use TTFT and E2E to judge this change alongside the native
  phases. Drafted and accepted counts also have to match.
- Variant commit: `2e6b45c3014d8ff5ad6850f6736c55084258e4f2`. Image:
  `sha256:5b07d27e24c999791fb0b2f5079500e8bb29d66e206bdb594ed51a03868a9c5f`.
  Run the Vision supplement above with that image, then run
  `python3 -B tests/run-llm-engine-reference.py --image "$image" --plan data/research/bonsai-inference-20261130/screen-plan.json.gz --repetitions 2 --output "$work/E01-screen"`.
  The screen takes the first three long requests and all short/4K requests
  from v1, retaining two excluded warmups per shape in each block. It
  excludes the cache track and the long retrieval qualification cases.
- All 32 text requests match the E00 outputs, lengths and draft counts and
  replay from raw SSE. Quality, Vision and the tool roundtrip passed. Vision
  outputs match the pinned control. Median logged resize/normalization and
  encoder/projector times were 1.36 ms and 0.887 s. Vision TTFT was 1.384 s
  and peak sampled Vision VRAM was 9,945 MiB across three blocks.
- Selection: retain E00. In the two matched short screens, E2E medians for
  short decode changed from 3.851/4.073 s to 3.884/4.128 s, 4K changed from
  8.148/7.800 s to 7.686/8.156 s, and 30K changed from 55.412/54.395 s to
  52.654/53.124 s. The 30K screen has one timed sample per block. The long
  improvement contributes about half a weighted percentage point, the 4K
  direction reverses across blocks, and decode is slightly slower twice.
  The screen gives insufficient grounds for full promotion. Keep the
  audited SSE replay independently of the runtime variant.
- Raw evidence: `results/bonsai-inference-20261130/{E01-screen,E01-vision}`.
  The [screen summary](../../data/research/bonsai-inference-20261130/E01-screen.json)
  includes source evidence hashes, individual block medians and Vision stages.

## E02 — two PTQ output rows per thread for MTP verification

- Base commit: `c57df93f2077dda7427558e136009ff9bb890cbf` (E00 runtime).
- Hypothesis, recorded before editing the runtime: the exact warmed MTP=2
  CUPTI trace identifies nonfused three-column PTQ MMVQ as about 67% of
  summed GPU kernel time in the short decode sample. Using two output
  rows per thread for three or four verification columns may reduce
  register pressure and latent stalls at the cost of more activation reads.
  Keep launch bounds, quantization, reduction order, attention, the recurrent
  state and MTP unchanged. Expect a measurable short-decode improvement.
  A faster kernel alone does not pass. Expect no material uncached prefill or
  Vision change. Reject on any exact-output mismatch, or if the timing gain
  fails the E2E and dispersion gates.
- Astra High reviewed the E01 outcome and trace. It prioritized a single
  row-geometry change over tightening launch bounds and risking register
  spills. A kernel saving near 10% is promising. Approximately 14% in that
  kernel alone would be needed to supply 3% weighted E2E across four tracks
  from short decode alone. Compare summed attributed time, template and
  launch counts under the same token/draft workload. Confirm the result
  without profiling and with retained warmups. Retain the already verified
  Vision markers from E01 as instrumentation to observe the same boundaries
  at default verbosity. E01's MTP bulk copy stays excluded.
- Independent Sol 6.2 Medium review found no invalid tensor, tail, cache,
  positions, or Vision path for the pinned model. It identified a different
  reduction order if an unrelated very wide PTQ matrix crosses the generic
  dispatch boundary (e.g. K=98,304 on a 48 KiB limit). Exactness is tested
  for the pinned shapes, all of which retain the dedicated dispatch. The
  reviewer also found that the comparator originally omitted raw warmup
  audits. Every E02 screen row, including warmups, must be replayed and
  compared against the predeclared plan before interpreting the timings.

- Variant commit: `ed8b78b955b9a17d8fc60883de9b1ae3ba7bfeea`.
  Image: `sha256:fe61080bb090da31cdbf8be8b7100e1a5bf3a14f0cd0b247216cc061634d9b34`.
  Use the E01 screen command with `E02-screen`, and the three Vision blocks
  with output `E02-vision`, both against the pinned image.
- CUDA MUL_MAT tests passed with odd output heights and 3/4 verification
  columns. On the exact 4,105-token teacher-forced input, full selected
  logits, positions and the 299,896,544-byte session state were bitwise
  identical. The text screen replayed all 32 warmup and timed requests with
  exact output, usage, accepted draft counts and finish. The API quality,
  Vision and tool roundtrip passed. Vision passed all three blocks, with
  1.456 s TTFT, 1.72 ms resize/normalization and 0.971 s BF16 encoder.
- CUPTI reported 37,694 instances of the changed three-column kernel in
  each arm. Summed kernel time rose from 2467.0 to 2655.4 ms (+7.64%),
  despite register usage falling from 168 to 162 per thread. The two
  unprofiled short-decode blocks fell from 52.38/49.57 to 45.38/46.34 tok/s,
  and E2E rose from 3.851/4.073 s to 4.421/4.341 s. The 4K and 30K E2E
  direction reversed across blocks. Peak global VRAM in the screen was
  10,002 MiB. Reject the two-row geometry and retain the independent audit.
- Raw evidence: `results/bonsai-inference-20261130/{E02-screen,E02-vision,profile-E02-cupti,diagnostic-tools}`.
  The [screen summary](../../data/research/bonsai-inference-20261130/E02-screen.json)
  binds the request, trace, numerical and Vision summaries to their evidence.

## E03 — packed conversion for the SM120 q8_0 MMA attention path

- Base commit: `8eb6839` (E00 runtime). The E02 profile shows a 7.64%
  slowdown in the changed decode kernel. Astra High found that even selecting
  the faster E02 kernel independently at all 401 positions in the repeated
  graph could save only 0.25% of that kernel family's median time. E03 leaves
  the original decode geometry intact. E02 also regressed in both unprofiled
  short-decode blocks.
- Hypothesis before editing the runtime: the native q8_0 K/V tile loader in
  SM120 MMA attention can recover signed bytes with packed shuffles, then
  apply the unchanged FP16 scale using two half2 operations. Preserve cache
  bytes and layout, positions, tile sizes, dispatch, softmax, and the vector
  attention path used for MTP decode with the frozen batch-invariant runtime.
  Retain the checked Vision log markers.
- Astra High reviewed the exact E00 profile and prioritized this as a low-risk
  q8_0 prefill experiment. The affected native MMA kernel took 8.589 s of
  summed GPU kernel time in the 30K case and 0.178 s in the 4K case. A 6.4%
  change to the former can move long E2E by about 1%. A 19% kernel saving can
  move it by about 3%. A 25% saving would contribute less than one weighted
  percentage point over the full profile. Expect unchanged short decode.
- Require bitwise comparison of native q8_0 attention output with independent
  K/V byte patterns and scales, non-contiguous row strides, and aligned and
  partial query/cache tiles. The scalar conversion already matched all
  16,777,216 combinations of half scale and signed input on this GPU.
  Reject on any integrated numerical mismatch. Verify the affected kernel
  and API Vision/text correctness. Score only the unprofiled warmed requests.
- Variant source commit: `6a4f85a`. Independent Sol 6.2 Medium verified
  signed byte order, both cache-block scales, output bounds, slice alignment
  and unchanged Vision input. The reviewer found that the diagnostic expected
  demangled CUPTI symbols in a raw mangled stream. The launcher now requires
  both exact native q8_0 attention symbols, for the aligned GQA shape and for
  the K/V tail shape. The default batch-invariant setting is required for the
  assertion about the unchanged short MTP attention path.
- Image: `sha256:d6bca568dff779dcc600eb50635b48bc38d82408fd3a296b49fe58302f1f1085`.
  Both native attention invocations (67 queries over 512 cached tokens,
  39 over 527) produced byte-identical complete outputs. All 4,105-token
  logits, positions and q8_0 and recurrent state matched exactly. The API
  screen replayed all 32 warmup and timed requests with exact output, draft
  counts, usage and finish. The API quality, Vision and tool roundtrip passed.
  Across three Vision blocks the median TTFT was 1.443 s, resize and
  normalization 1.33 ms, and encoder 0.939 s.
- CUPTI 30K with identical work and 1,020 matching native q8 kernels measured
  8589.4 to 8491.0 ms (-1.15%). Unchanged PTQ and GDN kernels also fell
  by 2.50% and 2.33% respectively. The 30K screen E2E was 55.412/54.395 s
  for E00 and 53.263/53.355 s for E03. The 4K direction reversed
  (8.148/7.800 s to 7.659/7.906 s), as did short decode E2E
  (3.851/4.073 s to 3.971/3.993 s). Keep E00. The long-prompt results
  justify future q8_0 profiling, with current evidence insufficient to
  attribute the gain to packed dequantization or meet the selection rule.
- Use the E01 benchmark command with the E03 image and the checked-in
  screen plan, plus three blocks with `--vision-plan
  data/research/llm-engine-reference-v1/vision-plan.json.gz`. Raw evidence
  is in `results/bonsai-inference-20261130/{E03-screen,E03-vision,profile-E03-cupti,diagnostic-tools}`.
  The [E03 summary](../../data/research/bonsai-inference-20261130/E03-screen.json)
  records the raw checksums, both blocks and the isolated diagnostics.

## E04 — overlap SM120 PTQ prefill activation staging

- Hypothesis recorded 21:19 UTC before the source change, against the E00
  runtime. Astra High reviewed the E03 profile. The 1.15% change in native
  q8 attention was smaller than the 2.3–2.5% change in unrelated GPU work.
  Keep E00's q8 path for this independent experiment.
- E00 spent 3.482 s and 26.028 s in PTQ MMQ J128 in the profiled 4K and 30K
  prompts. Use aligned cp.async and two shared activation tiles on SM120 for
  PTQ1_0 J128 only, without changing reused activation arithmetic, weights,
  KV cache or the short decode geometry. This removes one CTA barrier per
  K iteration and overlaps copies with X unpack and the first matrix product.
  Additional dynamic shared memory is 18,432 bytes. Estimated static plus
  dynamic is 77,312 bytes, below the device's 101,376-byte opt-in limit.
  The E00 kernel's 255 registers per thread already limit it to one CTA/SM.
- Astra High identified a launch-order hazard. Each launcher must set the
  dynamic shared-memory limit exclusively on its own fast or fallback
  specialization, especially for fast, fallback, fast in one process.
  Require the exact launch sequence J128 fast, fallback, fast, fast and
  byte-identical output. Require exact full logits, positions and q8_0 and
  recurrent state on the frozen 4K teacher-forced input.
- Expect a selective reduction in 4K and 30K prefill and E2E, with unchanged
  short decode and Vision. The focused 4K CUPTI comparison controls for
  drift in GDN. Around 13% adjusted improvement in J128 plus consistent
  API prefill/E2E improvement can justify the full protocol before cutoff.
  Within noise or a short decode loss goes to the two-block screen and
  cannot replace the best. Any numerical/kernel/VRAM failure rejects it.
- Variant source commit `7b96700`. Independent Sol 6.2 Medium verified
  the two aligned 18,432-byte slots, full and fallback shared-memory limits,
  unchanged KV and position handling, and image-only timing markers. No
  concrete E04-specific defect was found in the dense PTQ path. Added a
  direct test at K=896 and N=509 in addition to the aligned
  fast/fallback/fast launch test. The review also found that the first
  profiler compared different request histories and anchored UTC before
  request serialization. Fixed both in the launchers. Four fresh ABBA
  arms use the same two 4K warmups and one timed request and anchor UTC
  immediately before HTTP dispatch. These traces are diagnostic.
- The reviewer identified inherited risks outside this dense single-slot
  target. MoE expert padding uses a different dimension from tile selection
  before reading partially full tiles. A reproducible source-level case is
  top-1 PTQ1_0 MUL_MAT_ID with K=1024, M=256, 113 tokens and an expert
  split of 112/1. This is a static finding common to E00 and E04. The
  upstream shared-memory attribute cache also uses a non-atomic per-device
  flag at parallel first launch. Neither finding was exercised by, or
  included in the applicability of, the dense Bonsai profile.
- Base commit `d091ccd` uses E00's runtime. The E04 image
  `sha256:655090e750c71150a6b99cfd40070381f0fb872e73ead456e8d4b1043961faeb`
  was built from `7b967006e9e317e3d0f73d95897d08adf5bb51f6`. The image
  receipt marks the checkout dirty because of an untracked Vision patch
  review reject file. It was moved to the local evidence directory on resume.
- Direct dense MMQ produced byte-identical complete matrices for K=1024/N=512
  and K=896/N=509. The first reproduced J128 fast, fallback, fast, fast in the
  same process. The second exercised the fast specialization with both tails.
  The full teacher-forced 4,105-token logits, positions and serialized q8_0 and
  recurrent state also matched byte-for-byte.
- The four diagnostic runs reproduced exact request bodies, raw token counts,
  content, reasoning and draft acceptance. All four measured 3,200 calls to
  the changed kernel. The matched time pairs were 3012.538 → 2902.349 ms
  and 3156.795 → 3054.991 ms. GDN rose by 1.95% and 2.28%. MMQ time normalized
  to GDN fell 5.50% and 5.38%. Profiled 4K TTFT fell 2.79% and 2.87%.
  This localized result falls below the threshold to start full qualification.
  E04 stays on its trial branch. The unprofiled text screen and Vision suite
  for E04 were unrun when work was interrupted. E00 remains the selected
  stand with completed text and Vision qualification.
- Diagnostic command `bash results/bonsai-inference-20261130/run-e04-profile.sh`
  uses its exact receipt and the E00 receipt. Raw evidence in
  `results/bonsai-inference-20261130/{profile-E04-4k-*,diagnostic-tools,build-receipt-e04.json}`.
  The [E04 report](../../data/research/bonsai-inference-20261130/E04-cupti.json)
  records the per-arm hashes, measured work, timings and direct-test manifest.

## Final selection and handoff

This section records the original E00 handoff. The current control and
runtime are [P01](bonsai-inference-next-round.md#selected-runtime).

The last optimization evidence was recorded at 21:32 UTC on November 30.
The original experiment cutoff and handoff deadline passed while the
session was interrupted. The user resumed the task on December 1. The
remaining work was to restore, check and document the selected runtime.

The first qualified version and the best verified version are E00, source
commit `b7ccd9ecbd896de4cf5c10ed85e1d24c3ce9092c`. The
local `localhost/bonsai-inference:1.8.0` and `:latest` tags and the receipt
`results/last-bonsai-inference-build.json` resolve to the original measured
image `sha256:0d21cc9a03416f23907a470c0699048225d490ea7e60527053fdb1782325bdb6`.
The restored native runtime verifies against inventory
`dfaa3dbfc0ddcd495e96b56723d217c43474f4054759e717a9127e2df98180a2`.
The original llama.cpp text reference remains the stored v1 run. The Vision
control was added only for its previously unmatched workload.

The normal `run.sh --log-verbosity 4` launch passed OpenAI model identity,
the short arithmetic answer, retrieval from 15,009 input
tokens, and both image-dependent answers, under a 32,000-token window.
Health checks passed on IPv4 and IPv6 loopback and non-loopback host IPv4.
The higher verbosity exposes the E00 Vision timings at the library's
existing log level. The resize/normalization and encoder samples are smoke
diagnostics and are kept separate from the warmed benchmark. The
[final smoke record](../../data/research/bonsai-inference-20261130/final-qa.json)
binds the raw files to the image and records the checks at
`2026-12-01T04:05:27.077631+00:00`.

Astra High reviewed the E04 result after resume. E04 achieved a localized
4K improvement under CUPTI and would need the unprofiled workload to support
promotion. For a new decode trial, lay the seven 32-bit words of each
28-byte PTQ block in contiguous planes for adjacent warp lanes. Preserve
the four-row activation reuse and the weight bytes. Start with a CUDA A/B
test of three verification columns at K=5120 and K=17408 under identical
cache conditions. Require exact output, then inspect global load traffic,
register use and latency before a full engine benchmark. The three-column
verification kernel accounted for 66.92% of the original short-decode
kernel time, and the tested two-row geometry increased its time.

## E05 — planar PTQ weight reads for three verification columns

The user resumed work after the handoff on December 1 at 04:08 UTC.
The base runtime commit was E00
`b7ccd9ecbd896de4cf5c10ed85e1d24c3ce9092c`. Variant
`ad53111ea19a1ce411a2dc817bb847e8ea641447` implements a standalone
diagnostic on branch `bonsai-inference-e05`.

The prediction was at least 5% lower kernel latency on both FFN
shapes by transposing each PTQ block's seven 32-bit words across K within
its weight row. Astra High identified eight shapes among 401 matmul
weights, a 36 MiB L2 cache and an integration threshold of roughly 14%
lower total kernel time under the 3% weighted E2E rule. The benchmark uses
real GGUF weights, fixed synthetic Q8_1 activations, the same four rows
per work item, the original launch and PDL helpers, and the same
batch-invariant arithmetic and reductions. Each timed arm rotates
physically distinct replicas covering at least four times L2.
Both processes retained four excluded warmup groups and twelve measured
ABBA/BAAB groups per shape. The second process reversed the shape order
and initial arm. The statistic weights each shape median by how often
it occurs per verification cycle.

The independent Sol 6.2 Medium review found four concrete issues before
timing. Host uploads and device replication could run in different
streams. Tensor validation allowed transposed dimensions of equal byte
size. A failed GPU process check could pass as an idle device. A failed
build could leave stale timing artifacts runnable. The measured version
fixed all four and checked bit equality for every timed replica.
Both processes verified 3,270,345 float results each. This includes
K=896/M=67 with padded weight and activation strides, a partial output
tile and output guard bytes. Both kernels used 168 registers per thread,
with zero reported spills.

| Weighted kernel cycle | E00 layout | Planar layout | Latency change |
| --- | ---: | ---: | ---: |
| Forward | 26.421 ms | 28.207 ms | +6.76% |
| Reverse | 28.193 ms | 29.976 ms | +6.32% |

The FFN up projection regressed in both processes. The small
K=5120/M=1024 K/V shape gained 3–6% by median paired group. A best-case
shape selector improves the estimated cycle by only 0.03–0.14%.
The candidate was rejected because coalescing these loads failed to
reduce time on the major shapes. Both paired processes showed the same
weighted direction despite changing GPU clocks. The screen measured
latency and compiler allocation. Transaction counts would be needed to
attribute the slowdown to memory traffic. Engine integration would also require MMQ
prefill and other consumers to read the same layout without a permanent
duplicate of the weight allocation. E00 stays selected. The stored
llama.cpp baseline was reused for context. The rejection is based on the
isolated kernel screen.

On the trial branch, reproduce on the WSL2 target with the pinned Prism
source and the selected local runtime:

```bash
trial=tools/experiments/ptq-mmvq-layout/run.sh
source=/tmp/bonsai27/inference-dev/source
out=results/bonsai-inference-20261130/E05-reproduction
bash "$trial" "$source" "$out" build
bash "$trial" "$source" "$out" run
```

The [E05 report](../../data/research/bonsai-inference-20261130/E05.json)
binds the raw files in `results/bonsai-inference-20261130/E05/` and
records per-shape results, warmup protocol, variability and conversion
diagnostics.

Astra High reviewed the measured regression. For a subsequent trial, keep
the original layout and the four-row reuse. Compare the three-column
kernel's minimum launch bound of three blocks per SM with four. First
verify active blocks per SM for each launch shape and check compiler
spill and local-memory counts. Extra resident warps could hide latency
while spill traffic could erase that gain. Use the same exact-output and
shape-weighted A/B screen to decide whether to pursue engine integration.

## 2026-12-01 follow-up

The selected E00 runtime and the saved llama.cpp reference were used as
controls. The latter was reused from its stored evidence. Independent
reviews used fresh Sol 6.2 Medium agents. Astra High reviewed the hypotheses
and the measured GPU results.

### E04 — completed API comparison for asynchronous PTQ staging

The existing E04 branch and immutable November 30 build completed three
warmed text and three warmed Vision blocks. The runner waited for four
consecutive idle GPU samples before starting each block. This avoided the
transient WSL CUDA process left after teardown in the earlier attempt.
The quality, long retrieval, tool round trip, and image-dependent probes
passed. Stream replay confirmed the same answers, token counts, prompt
cache behavior, and speculation counts as E00 and the stored reference.

| Median | E00 | E04 |
| --- | ---: | ---: |
| 4K prefill, input tokens/s | 702.87 | 704.92 |
| 4K time to first token, s | 5.861 | 5.842 |
| 30K prefill, input tokens/s | 596.05 | 606.77 |
| 30K time to first token, s | 51.052 | 50.152 |
| Short decode, output tokens/s | 51.29 | 50.86 |
| Vision time to first token, s | 1.609 | 1.515 |
| Weighted E2E ratio to stored llama.cpp control | 0.954 [0.935, 0.991] | 0.951 [0.928, 0.984] |

Weighted E2E improved by 0.38% over E00 and the block ranges overlap.
The 30K prefill gain coexists with a 2.09% decode-rate loss on that track.
The E04 image was marked dirty at build time with an untracked review
artifact. The full qualification comparator rejected that image label.
A diagnostic replay admitted only that exact archived image and revision,
verified the received runtime input hashes against the Git tree, and retained
the official promotion exclusion. The timing gate would also reject a clean
build with these measurements. The global GPU peaks include lower ambient
memory use during these runs and cannot quantify an engine memory saving.

The archived benchmark command is
`bash results/bonsai-inference-20261201/run-e04.sh`. Diagnostic replay uses
`python3 -B results/bonsai-inference-20261201/audit-e04.py`. Raw text and image
requests, streams, logs and GPU telemetry are in
`results/bonsai-inference-20261201/{E04,E04-vision}`.
[E04 phase metrics, ranges, and evidence checksums](../../data/research/bonsai-inference-20261201/E04.json)

### E06 — PTQ verifier launch bounds

Base `ad53111` (E05 diagnostic branch, E00 runtime arithmetic).
Variant `28669b02ff6a660249102b243917cffdc930096e`.
The hypothesis was that increasing the minimum block launch bound from
three to four would lower the weighted three-column kernel cycle by at
least 14% while preserving the original layout and numerics. The
shape weights represent 401 calls in the observed decode graph.

The independent reviewer flagged allocation, input provenance, and GPU
ownership as possible confounders. The measured arms share one read-only
allocation and use the pinned GGUF and upstream sources. Two measurement
orders each used four excluded ABBA/BAAB groups and twelve measured groups
per shape. GPU process and telemetry samples were retained. An initial
attempt failed the WSL process identity check. The repeat recorded the
container host PID and allowed its namespace PID 1 during the owned
interval. The namespace-local process ID alone cannot distinguish owners.

The compiled kernels used 168 and 128 registers per thread, both without
spills. CUDA reports three and four active CTAs per SM respectively. Raw
output bytes and guards matched for each shape, including an odd tiled
case with padded strides.

| Shape-weighted kernel cycle | E00 bound | Four CTA bound | Change |
| --- | ---: | ---: | ---: |
| Forward | 26.912 ms | 26.630 ms | −1.05% |
| Reverse | 26.938 ms | 27.443 ms | +1.88% |

The down projection at K=17408 was 25–27% slower by paired medians.
The FFN up projection gained 6–11%. The mixed result misses the screen
gate, so the global launch-bound change was rejected.

On the trial branch, use the pinned source and the selected local runtime.

```bash
trial=tools/experiments/ptq-mmvq-occupancy/run.sh
source=/tmp/bonsai27/inference-dev/source
out=results/bonsai-inference-20261201/E06-reproduction
bash "$trial" "$source" "$out" build
bash "$trial" "$source" "$out" run
```

[Measured distributions and raw-file checksums](../../data/research/bonsai-inference-20261201/E06.json)

### E07 — CPU Vision encoder thread count

Base `2c91dd4`. Variant `63e236d822d7218b3e9d9f18fa29167c924dcf7f`.
The hypothesis was that using fewer CPU threads would reduce contention and
improve CPU encoder latency across both frozen images and a larger holdout.
The diagnostic changes only the thread count at the encoder call, with the
pinned BF16 projector and the same CPU backend. Loading the language model
in metadata-only mode provides the model dimensions needed by MTMD. The
production server uses `mtmd_batch_encode`. This diagnostic measures
single-image `mtmd_encode_chunk`. The two frozen 384×384 fixtures each produce 144 image
tokens. The separate 1920×1080 holdout is resized by the encoder to 252 image
tokens under this diagnostic's 256-token cap.

The independent reviewer caught missing model embedding dimensions,
OpenMP team resizing inside the timed interval, and suppressed logging.
The revised run preserves metadata, warms each thread count immediately
before two samples in each of four balanced rounds, and records the
actual chunk geometry. All FP32 embedding bytes match across all
measurements. The red and blue embeddings match the earlier uncapped
run as well. That earlier run encoded 2,040 holdout tokens and was stopped
before any timed holdout samples. It remains separate from the bounded run.

| Fixture | 8 threads | 12 threads | 16 threads | 24 threads | 16 vs 24 paired median [range] |
| --- | ---: | ---: | ---: | ---: | ---: |
| Red square | 1,438 ms | 1,304 ms | 1,272 ms | 1,366 ms | −11.4% [−23.1%, −1.4%] |
| Blue circle | 1,479 ms | 1,261 ms | 1,248 ms | 1,286 ms | −8.7% [−14.8%, +1.1%] |
| Bounded holdout | 2,590 ms | 2,393 ms | 2,171 ms | 2,287 ms | −4.7% [−10.6%, +2.9%] |

Sixteen threads gave the best paired medians in the bounded run. In the
uncapped run the red image was faster with 24 threads while the blue
image was faster with 16. The two 144-token images are byte-identical
across runs, so changing the holdout cannot explain the reversal on red.
The reversal prevents selecting a single thread count for production.

On the trial branch, use the selected runtime from the main checkout.

```bash
repo=/home/codex/develop/bonsai27
trial=tools/experiments/vision-threads/run.sh
source=/tmp/bonsai27/inference-dev/source
out="$repo/results/bonsai-inference-20261201/E07-reproduction"
bash "$trial" "$repo" "$source" "$out" build
bash "$trial" "$repo" "$source" "$out" run
```

Raw timings, embedding hashes, and the separate partial uncapped run are under
`results/bonsai-inference-20261201/{E07,E07-1080p-attempt}`.
[E07 encoder measurements and file checksums](../../data/research/bonsai-inference-20261201/E07.json)

### E08 — precompute raw GDN gates

Base `2c91dd4`. Variant `adae937b7886cc463b18f28290d97918c2fcc072`.
The hypothesis was that computing the sigmoid and exponentiated decay
once per token and head would save repeated transcendental operations
across output columns. The benchmark includes both GPU kernels in one
captured graph. Four excluded ABBA/BAAB groups precede twelve timed groups
per shape in each order, with twenty graph replays per sample.

The independent reviewer checked Q/K and V strides, K=3 snapshot
placement, scratch, and guard writes. The recorded test uses model-shaped
Q/K and V strides, validates the graph after fixture mutation, and
poisons scratch before each validation. Outputs and recurrent snapshot
bytes match for direct launches and graph replay, including the two-token
case with an untouched older snapshot. The isolated test has separate
state input and output buffers. It exercises the gather address
calculation without the state aliasing possible in the server.

| Tokens per chunk | Forward paired median | Reverse paired median |
| --- | ---: | ---: |
| 32 | −14.25% | −12.79% |
| 176 | −15.06% | −14.35% |
| 512 | −21.11% | −21.33% |

The result qualifies gate precomputation for a full runtime experiment.
Its expected request impact must be derived from the time spent in
prefill GDN, with the short decode path held fixed. This test replays
synthetic activations that can remain hot in L2 for shorter shapes.
The 512-token working set, including recurrent state and snapshot buffers, exceeds the measured 36 MiB L2 capacity.
No weights, q8_0 K/V buffers, or CPU Vision settings change in this trial.

```bash
trial=tools/experiments/gdn-gates/run.sh
source=/tmp/bonsai27/inference-dev/source
out=results/bonsai-inference-20261201/E08-reproduction
bash "$trial" "$source" "$out" build
bash "$trial" "$source" "$out" run
```

[Measured distributions and raw-file checksums](../../data/research/bonsai-inference-20261201/E08.json)

### E09 — dispatch prepared GDN gates for Bonsai prefill

Base `2c91dd4`, using the E00 runtime implementation from `b7ccd9e`.
Variant `c3ee0c2f991b5d1a08053eae97e7721bfbe1a6ab`, built clean as
`sha256:57fc978e3563a5f583ed8dd7f7a83ead560dbc962e1f818d06f0e12d203d9e22`.
E08 justified testing an eager runtime launch. The integration uses two
FP32 scratch planes from the CUDA stream pool and enables preparation only
for SM120, the measured scalar gate shape and single-sequence prefill chunks
of 32–512 tokens. Three-column MTP verification continues through the
original raw kernel. The independent reviewer found no concrete bounds or
arithmetic bug and called for measuring both eager kernels together and
checking that the production dispatch was active. The optimistic expectation
was about 2% request time on 4K/30K before eager launch costs, approximately
one point across the weighted workload if the other phases hold.

The first two compiler attempts failed while reaching the Ubuntu package
repositories. The successful attempt resumed from the verified source
snapshot and fetched signed Ubuntu package indexes from the HTTPS mirror at
`mirrors.edge.kernel.org`. The pinned compiler image and the scripts mounted
under `/tools` were unchanged. The resume override, package logs, and clean
image receipt are retained under `results/bonsai-inference-20261201/`.
The selected E00 tags and receipt were restored before benchmarking.

The paired real-model numerical test matched the full logit vector at 75
recorded positions and the complete 299,896,544-byte session state, including
q8_0 KV and recurrent snapshots. It used the same teacher-forced sequence
in both arms. A separate CUDA activity trace of the frozen `prefill-4096-2`
request established that all measured GDN launches were eager. E00 spent
748.743 ms over 480 GDN launches. E09 spent 565.941 ms on prepared recurrence,
0.743 ms preparing the gates, and 3.889 ms on the 96 fallback launches.
Combined GDN kernel time fell by 23.80%, and first-token time in that traced
request fell from 5.682 s to 5.466 s. Each trace run retained two excluded
warmups. The single profiled sample measures dispatch and attribution.

Astra High estimated that the 178 ms kernel saving would account for about
2.2% of the 4K request time. Applying the same kernel gain to the earlier
30K trace would contribute roughly 1.2 weighted percentage points across the
two retrieval tracks. The trace also recorded lower time in unchanged
matrix multiplication kernels. Qualification therefore requires confirmation
against contemporaneous E00 if the historical screen suggests at least 3%
weighted E2E improvement. Short decode, which bypasses the new kernel, serves
as an additional timing control.

The unprofiled API screen completed three warmed blocks of the same selected
frozen cases per arm, with two excluded warmups in each text group. It included
the full three-block Vision plan. All 15 timed text and 18 timed image streams
matched the corresponding E00 signatures, including reasoning, token counts,
MTP counters, finish status, and image-dependent answers. The separate nine
text checks, two image checks, and tool round trip passed. The text screen
used a subset of the full qualification workload.

| Group | Prefill, input tok/s | TTFT, s | Decode, output tok/s | E2E, s |
|---|---:|---:|---:|---:|
| Short | 102.82 → 99.92 | 0.211 → 0.218 | 49.57 → 52.18 | 4.073 → 3.916 |
| 4K | 691.11 → 724.58 | 5.964 → 5.689 | 61.39 → 62.22 | 7.932 → 7.651 |
| 30K | 596.05 → 621.88 | 51.052 → 48.937 | 36.56 → 37.70 | 54.395 → 52.277 |
| Vision | 110.76 → 108.86 | 1.609 → 1.657 | 56.50 → 53.33 | 2.952 → 3.121 |

Values compare the medians of the three block medians, E00 → E09. Weighted
E2E fell by 2.31% with an overlapping envelope, from 1.000 [0.973, 1.029] to
0.977 [0.951, 0.992]. Vision E2E increased by 5.73%, exceeding the allowed
3% regression. The short decode difference and the historical background GPU
memory and temperature differences limit attribution of the API changes.
Peak global GPU use was 9,951 MiB for E00 and 9,053 MiB for E09, with
background memory before text blocks of 1,753–1,773 MiB and 861–900 MiB,
respectively. Both arms are below the 11,600 MiB cap. Default verbosity
suppressed both optional CPU stage markers in E00 and E09. The screen audit
allowed that omission only for the two pinned images and checked all timed
streams and final quality files. The planned contemporaneous full run was
conditional on a 3% screen gain. E09 stays on its trial branch.

```bash
bash results/bonsai-inference-20261201/run-e09.sh
python3 -B results/bonsai-inference-20261201/final-evidence.py E09
```

[API metrics, eager CUDA attribution, and evidence checksums](../../data/research/bonsai-inference-20261201/E09.json)

### E10 — fixed MTP depth crossover

Base `2c91dd4`, running the unchanged E00 image. Benchmark variant
`d5525d6c2323bf2e5653921b34bf60d7116f6767`. Four warmed blocks per depth
use the frozen short and 4K requests; the two orderings are `2,1,1,2` and
`1,2,2,1`. The experiment changes the final startup MTP depth flag
only. The pinned runtime also sizes its GDN rollback window from this flag,
so the comparison includes one fewer recurrent snapshot at depth one.
This screen can qualify a future adaptive policy. The threshold is an
E2E reduction of at least 3% on short requests in both orders, with exact
output, reasoning, usage, cache counters, and finish status. 4K acts as a
negative control for applying the same setting universally.

The independent reviewer found that CLI alone could not prove effective
draft depth. The runner now checks the length of the per-position acceptance
series from `/metrics` and the verifier-length envelope in every block.
It also ignores late monitor interrupts during teardown while still rejecting
any errors in the collected GPU telemetry. Metrics are queried after timing.
The startup banner describes the configured default depth two. The effective
argument, position counters, and server verifier means identify each arm.

```bash
python3 -B /tmp/bonsai27/e10/tools/experiments/mtp-depth/benchmark.py \
    results/bonsai-inference-20261201/E10-reproduction
```

Eight warmed blocks completed in the planned order, including 64 timed
streams and 32 excluded warmups. The output content, reasoning, usage, cache
counts, and finish status matched. All depth-two blocks reported both MTP
acceptance positions and at least one verifier mean above two. All depth-one
blocks reported only the first position and verifier means at or below two.

| Group and metric | Depth one, median [range] | Depth two, median [range] |
|---|---:|---:|
| Short prefill, input tok/s | 102.20 [101.56, 104.34] | 100.82 [93.12, 102.00] |
| Short TTFT, s | 0.218 [0.215, 0.219] | 0.223 [0.220, 0.261] |
| Short decode, output tok/s | 53.06 [51.64, 53.19] | 52.93 [51.34, 56.22] |
| Short E2E, s | 3.826 [3.805, 3.921] | 3.827 [3.669, 3.955] |
| 4K prefill, input tok/s | 701.31 [692.03, 713.09] | 708.39 [706.67, 710.20] |
| 4K TTFT, s | 5.874 [5.777, 5.952] | 5.814 [5.804, 5.827] |
| 4K decode, output tok/s | 56.42 [53.05, 57.77] | 63.03 [61.16, 65.05] |
| 4K E2E, s | 8.014 [7.946, 8.251] | 7.752 [7.681, 7.820] |

Depth one changed median short E2E by +2.14% and −0.75% across the two
balanced orders. It raised 4K E2E by 3.81% and 4.06%. Peak global GPU use was
8,906 MiB and 9,056 MiB respectively, with about 6,369 MiB server VmHWM in
both configurations. The measured result keeps depth two and rejects a
fixed depth-one setting. The next adaptive hypothesis requires measuring
both verifier widths within the same depth-two memory layout.

[Per-block timings, acceptance counters, and evidence checksums](../../data/research/bonsai-inference-20261201/E10.json)

### E11 — use integer Tensor Cores for three-column PTQ verification

Base `28669b02ff6a660249102b243917cffdc930096e`, with the native E00 kernel as
control. Variant `ac9d1802039e15ecbf0a8b357c8d55757859a16a`. The existing
three-column kernel was a large share of short-decode GPU time. Astra High
estimated that the FFN up and gate shape alone would need about 35% lower
kernel latency to contribute three weighted points. The packed GGUF weights
stay in their original AoS format. The experiment unpacks a tile locally,
runs four `m16n8k32` instructions per K block, and applies the native per-slice
integer sum correction, FP32 rounding, weight scale, and final butterfly.
Three of eight hardware columns have useful values. Both FFN shapes include
unpack, tile assembly, staging, and output reduction in kernel timing.

The independent review found a mismatch between the native `block_q8_1`
column stride and the candidate's `int4` stride. It also found that the
include path could let a stray output-directory header replace a pinned
Prism header. Both were fixed before measurement. CPU emulation matched the
pinned scalar ternary decode for 6,656 packed blocks and an integer dot
product reference at all 128 output fragment coordinates. The rebuilt SM120
binary emits four signed integer MMAs in the candidate kernel. ptxas reports
168 registers for the native kernel and 40 for the MMA candidate, with
no spills in either arm. The guarded correctness case uses M=67, K=896 and
padded weight/output strides. The two timing shapes use actual packed model
weights and identical synthetic PT activation planes.

```bash
trial=/tmp/bonsai27/e11/tools/experiments/ptq-mmvq-imma/run.sh
source=/tmp/bonsai27/inference-dev/source
out=results/bonsai-inference-20261201/E11-reproduction
export BONSAI_EXPERIMENT_TARGET_REPO="$PWD"
bash "$trial" "$source" "$out" build
bash "$trial" "$source" "$out" run
```

In the timed E11 run, both orders matched the native FP32 output bytes on
the two model tensors and the guarded tail. Four warmup groups were excluded
per shape and order, followed by 12 measured ABBA/BAAB groups with at least
24 replays per sample and rotated weight allocations. The proposed kernel
took 2.71–2.77 times as long for up/gate and 7.43–7.91 times as long
for down based on the paired median ratios. Timing includes packing and
the native FP32 accumulation order. Latency increased despite lower
register use.

| Model tensor | Forward control → integer MMA, µs | Reverse control → integer MMA, µs |
|---|---:|---:|
| FFN up/gate | 99.63 → 276.70 | 111.14 → 305.29 |
| FFN down | 68.34 → 535.03 | 67.15 → 500.87 |

Reject this local unpack-and-tile implementation for the three-column
verifier. The test covers two real packed weights and makes no service
throughput claim. A prepacked layout or a tile using more useful output
columns would change the experiment and needs a new memory and correctness
check before measurement.

[Isolated timing distributions and raw-file checksums](../../data/research/bonsai-inference-20261201/E11.json)

### Next measurement proposed by Astra High

Measure the incremental cost and acceptance of the second MTP proposal
while retaining the startup depth-two cache layout. In the archived short
requests the verifier committed roughly 2.0–2.2 tokens per round, compared
with about 2.9 after long prefill. Record first-proposal confidence, both
acceptance outcomes, the overhead when target width changes, and committed
token IDs. Measure both widths inside the same engine, then assess a fixed
rule on held-out requests. A short-only improvement would need about 9%
lower short E2E latency to meet the 3% weighted criterion. Start by measuring
the attainable ceiling with the exact-output rule.

### Selected runtime and final API check

E00 was the selected runtime at this point, at source commit
`b7ccd9ecbd896de4cf5c10ed85e1d24c3ce9092c`. The tested local image is
`sha256:0d21cc9a03416f23907a470c0699048225d490ea7e60527053fdb1782325bdb6`.
The 2026-12-01 experiments used the stored llama.cpp reference for context.
The fresh E00 launch through `run.sh` passed the chat, 15,009-token prompt,
red-square and blue-circle vision, and IPv4 and IPv6 API checks. Startup
reported MTP depth two and q8_0 KV.

```sh
./tools/build-bonsai-inference-backend.sh
./image_build.sh --bonsai-inference
BONSAI_IMAGE=localhost/bonsai-inference:latest BONSAI_IMAGE_ENABLED=0 ./run.sh
```

[Final API check and raw-file checksums](../../data/research/bonsai-inference-20261201/selected-qa.json)

## Next optimization round

[Plan, first CUPTI readout and follow-up experiments](bonsai-inference-next-round.md)

[P01.1 three-query dispatch and full reference benchmark](bonsai-inference-p011.md)
