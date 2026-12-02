# Bonsai-Inference measurement and optimization plan

## Control and acceptance

This round used the verified E00 image
`sha256:0d21cc9a03416f23907a470c0699048225d490ea7e60527053fdb1782325bdb6`
as the candidate control. Keep the saved Prism llama.cpp reference for the
overall comparison. The target is the RTX 5070 Ti Laptop GPU (SM120, WSL2)
with Bonsai 2 27B PTQ1_0 MTP Lean, 32,000 context, Flash Attention, CUDA0
q8_0 main and draft caches, and the BF16 CPU vision projector. Keep both
weights and the depth-two startup layout fixed. Use medium reasoning and the
existing fixed workload, budgets and selection rule.

Collect profiling evidence separately from timing comparisons. Begin by
attributing the E00 CUDA trace for the short, 4K and 30K cases with prefill
and decode shown separately for each. The existing capture uses client
request start through first generated SSE delta for the prefill window,
then first through last generated delta for decode. Report native server
phase times separately. Treat activities crossing a client boundary as
ambiguous. SSE delivery can place early decode work in the client prefill
bucket and terminal work beyond the last delta. The clock mapping assumes
no wall-clock step. Kernel sums count work and can overlap. They do not
measure critical-path time or identify draft and target ownership.
The existing two excluded warmups per shape permit a diagnostic screen.

For timing candidates, use the existing weighted profile and saved E00
data for screening. Confirm any candidate eligible for selection with
interleaved, unprofiled E00 and candidate blocks on the idle GPU. Keep at
least two excluded warmups per shape and at least three measured blocks.
Report median and observed spread for end-to-end latency, prefill, TTFT,
decode, Vision TTFT and peak memory. Preserve exact greedy continuations
and check relevant logits and q8_0/recurrent state at the changed boundary.
Retain the API, long-context, tool and two-image gates. A new best requires a
reproducible weighted improvement of at least 3%, with no track regressing
beyond 3%, the candidate's worst block beating E00's best block and peak
global GPU use below 11,600 MiB. Use a fresh
independent Sol 6.2 Medium reviewer before timing each runtime variant.

## Candidate order

| ID | Hypothesis and measurement | Condition for implementing the optimization |
|---|---|---|
| E12 | Split existing CUPTI kernel and synchronization work into prefill and decode at short, 4K and 30K. Retain kernel symbols for Attention dispatch, FWHT, activation quantization and MMQ. | Land reusable diagnostics first. Treat GPU sums as a bound on the removable work only after checking ownership and overlap. |
| E13 | Verifier Attention may spend disproportionate time on long-context q8_0 reads or use a wider-query path. Identify query width and KV span on both sides of any dispatch boundary. | Test an alternative dispatch only if an exact-shape microbenchmark and the trace indicate a material saving. Require actual token and cache equivalence across short/long and a width change. |
| E14 | The draft output projection, logit transfer or sampling may leave avoidable per-round cost. Measure them separately from target verification. | Start with the largest measured component. Test draft-only shortlist coverage on a held-out workload if the projection is material. Keep full target verification and require equivalent committed output plus improved end-to-end time. |
| E15 | Adaptive one/two-proposal rounds may avoid work on low-acceptance short prompts. Measure the marginal draft, verify, rollback and width-transition costs and accepted/committed lengths. | Evaluate the best attainable saving first. Use a frozen rule on held-out requests only if it can plausibly improve short end-to-end latency by about 9%, or contributes meaningfully to more than one weighted track. Keep the startup snapshot layout at depth two. |
| E16 | Fusing Hadamard and MMQ-compatible activation preparation or reusing the prepared buffer may shorten long prefill. | Profile 4K and 30K first. Check preparation separately from MMQ and Attention, and preserve intermediate layout, scale/rounding, lifetime and alias safety. Compare exactly at tensor and model level before a server timing run. |
| E17 | Astra identified an unconditional target sampler clone before MTP verification. It copies candidate, sampler chain and reasoning state. Retain the clone only if the existing rollback policy can require a checkpoint replay. | First runtime candidate because the change is local and preserves GPU arithmetic. Check full-sequence removal, rollback-state capacity below and at the draft length, and complete and partial acceptance. Measure clone and restore counts and estimate host cost separately. Compare the output, reasoning and usage with E00 before timing. |
| E18 | Astra identified generic non-contiguous concatenation in GDN. Check whether the logged calls match the existing DGX Spark tiled path's tensor geometry on this model. | Compare the existing tiled specialization on SM120 only on confirmed matching shapes. Probe short-width launch cost, tails and byte-exact recurrent state before integrating. |

E13–E15 can use the same diagnostic capture and should be reordered by the
observed cost and the smallest valid experiment. Revisit E09 only with a
paired control or a new candidate that can meet the full-profile threshold.
Existing local code-level alternatives include eliminating duplicate PTQ
scale reads or reusing activation loads for main/gate dots. Profile their
affected kernel shapes before choosing either.

## E12 first readout

The completed analysis uses the saved E00 CUPTI capture with two successful
excluded warmups and one profiled request per shape. It creates client
buckets for both phases and verifies archived result identity, timed and
warmup request outcomes, zero cache reuse, and CUPTI drop markers.

```sh
python3 -B tests/profile-bonsai-cupti.py \
    results/bonsai-inference-20261130/profile-E00-cupti
```

| Summed CUDA kernel time, ms | Short | 4K | 30K |
|---|---:|---:|---:|
| Client decode bucket, vector Attention plus combine | 60.1 | 232.1 | 1457.5 |
| Client decode bucket, tiled Attention | 0 | 0 | 0 |
| Client decode bucket, top-k or radix sort | 11.9 | 5.9 | 5.8 |
| Client prefill bucket, activation transform plus quantization | 1.9 | 251.4 | 1896.6 |
| Native decode duration from the SSE timing record | 4014.2 | 2087.3 | 3286.2 |

The logged decode bucket already dispatches vector Attention. Defer a
generic Attention dispatch switch. Revisit long-context q8_0 traffic if
verifier-correlated timing suggests a change with enough weighted payoff.
Sorting alone is a small share, so E14 starts with projection and host
cost attribution. E16 is worth a focused dependency trace: the summed
1.90 s at 30K includes all matching kernels and only some of that work is
eligible for fusion or reuse. Start the low-risk sampler candidate E17 on
an isolated branch. For the MTP policy, Astra prioritizes a live comparison
of one and two proposals inside the same depth-two layout. Cap actual
generation immediately after accepting the first proposal into the draft,
before building the second proposal's batch. Truncating a completed draft
would still pay the second forward pass. Record proposal positions,
predecision logit margin, accepted prefix, committed tokens, rollback and
replay, and width-triggered graph recaptures. Use existing synchronization
points. Draft top-10 probabilities are local to the shortlist and must be
labeled accordingly.

The generic non-contiguous concatenate symbol accounted for about 155 ms
in the short generation trace. E18 must identify the GDN tensors at the
callsite before attributing that cost to the DGX Spark specialization's
supported shape.

E12 retained the detailed output at
`results/bonsai-inference-next-round/E12-phases.json`
(SHA256 `2c1d597a12a4ec72c29b6e3d29500c74d3e23d85c4d774f19c2202b24116025a`).
The independent review found issues with boundary-overlapping records,
warmup evidence and duplicate IDs. The parser now marks overlaps as
ambiguous, validates each excluded warmup result, and rejects duplicate
IDs. The archived replay and synthetic boundary, duplicate, warmup and
dropped-record checks passed.

## E17 first runtime candidate

The candidate is commit `738cf62f928cfe1385fa84d299cbc6388bd0a1e6` on
`bonsai-inference-e17`, based on `35cce591c3feb1e38c11b746d7049220620fc276`.
The measurement control is the saved E00 build from `b7ccd9e`. A
verification with `n` proposals returns at least one token, so actual
rollback can never exceed `n`.
The candidate uses one rollback predicate at checkpoint creation, before
sampling, and before replay. It allocates a sampler clone only when the
maximum possible rejection could need a checkpoint. The E00 startup log
records a target rollback capacity of two, covering the two-proposal
default. The saved sampler is still required on the checkpoint replay path.

The independent review compared the separately applied E00 and E17
patch sets and found no concrete runtime defect. Only the resulting
`server-context.cpp` differs. The reviewer verified all post-apply checksums
and tested the predicate against the E00 replay decisions across removal
modes, capacities, proposal counts and acceptance lengths. The review
also caught that renaming the reasoning patch would omit its vocabulary
and replay tests from the build. The candidate overrides the profile's
patch file and hash while retaining the tested patch identity.

The pinned CUDA compiler built E17, including the reasoning sampler
fixtures. Native build, package and configuration fixtures passed.
`./image_build.sh --bonsai-inference` produced a clean E17 image
`sha256:c08571a0cd8508a99596ab13721d8245560f3b0ae1133d642cab0753f6b21067`.
The original E00 image remains available by digest. The focused text
screen uses the standard depth-two layout. A separate checkpoint
diagnostic set the microbatch size to three to force the zero-snapshot
rollback path. E00 hit a CUDA illegal memory access during the split
prompt, before MTP verification. The run stopped before reaching E17.
The follow-up kept the normal microbatch size of 512 and used a diagnostic
library to set target and draft snapshot capacity to zero at context
creation. Both E00 and E17 performed 78 checkpoint restores across
`decode-2` and `decode-3`. Greedy text, reasoning, finish reasons, usage
and cache counters matched. The `E17-rollback-512` raw records and launch
commands are checksum-bound separately from the benchmark.

The interleaved short screen completed three blocks on E00 and E17
with exact text, reasoning, usage, cache, and draft counts. E17 reduced
median request time from 4.051 to 3.982 s (1.7%). The observed intervals
were 4.041–4.103 s and 3.945–3.999 s. This result is limited to the
short workload. The joint P01 profile verifies that ordinary target
verification skips the sampler clones.

## P01 combined prototype

P01 is commit `3fb2ef4397c824fc9b5537a7bd714cdc816cf692` on
`bonsai-inference-prototype`. The clean CUDA image is
`sha256:6e368e0761d7abd4c548d99707e4080ee75916b0291425dd4ba8f0bc5ff69efa`.

The prototype branches from E17 and layers the E09 GDN gate precomputation
from `c3ee0c2` with two SM120 kernels. The canonical run measures this
combination. E18 reuses the upstream tiled transpose for the recurrent
convolution concatenation with a three-element state prefix,
10,240 channels and one sequence. It retains the physical stride of the
transposed input. E16 fuses a width-1,024 Hadamard transform into PTQ MMQ
activation preparation for the two observed inner dimensions (6,144 and
17,408), and zeroes the reserved lookahead tail on the same CUDA stream.
The transient MMQ activation buffer is distinct from the persistent q8_0
main and draft KV caches.

The representative workload keeps the proposal cap at two. The E15
diagnostic can stop draft generation after one proposal and keeps the
depth-two rollback allocation. The diagnostic permits a different draft
count and requires the same text, reasoning, finish reason, usage, and
cache behavior. Keep the one-proposal result outside the canonical
comparison. E13 and E14 remain profiling questions before any change to
attention or to the draft vocabulary.

An independent Sol 6.2 Medium review found a missing fusion header and
unrecorded diagnostic launch environment. The patch now supplies and
checksum-pins the header, and the benchmark launcher explicitly injects
and records the selected diagnostic variables. The comparator checks those
values across repetitions and tracks. Missing Vision stage markers are
allowed only when all Vision blocks omit them. Measured Vision TTFT
remains mandatory.

The independent evidence review caught two selection hazards. The comparator
now checks distinct container IDs and the recorded repetition in each block
and disallows promotion with a diagnostic environment override. A comparison
against archived E00 is a screen. Selection also requires the fresh
alternating E00/P01 blocks defined above.

The 4K teacher-forced target harness compared 75 complete FP32 logit rows,
their positions, and 299,896,544 bytes of serialized sequence state with E00.
All three comparisons passed byte-for-byte. The CUDA trace logged signed
FWHT fusion at 448 and 512 columns for both real inner dimensions. MTP is
disabled in this harness. The regular streaming workload exercises MTP.
The pinned-header CUDA concat test in `tests/bonsai-recurrent-concat.cpp`
also passed 15 CPU oracle cases on both images with bit-exact results.
The same harness passed at 30K with 101 exact logit rows and positions
and 1,216,083,344 bytes of exact serialized state. It recorded 7,620
fused calls for 124- and 512-column batches on the two model dimensions.
These numerical probes compare the same teacher-forced continuation
on both images and run separately from timed API inference.

```sh
python3 -B tests/run-llm-engine-reference.py --image "$candidate_image" \
    --plan data/research/llm-engine-reference-v1/plan.json.gz --output "$text"
python3 -B tests/run-llm-engine-reference.py --image "$candidate_image" \
    --vision-plan data/research/llm-engine-reference-v1/vision-plan.json.gz --output "$vision"
python3 -B tests/compare-bonsai-inference.py \
    --text-reference results/llm-engine-reference-v1-llama-cpp-20261130 \
    --vision-reference results/bonsai-inference-20261130/reference-vision \
    --best results/bonsai-inference-20261130/E00 \
    --best-vision results/bonsai-inference-20261130/E00-vision \
    --candidate "$text" --candidate-vision "$vision" --output "$comparison"
```

For isolated kernel and proposal-cost checks on the prototype image, use
`--experiment-concat 0`, `--experiment-concat prefill`,
`--experiment-disable-fwht-mmq`, or `--experiment-single-proposal` with
an explicit output directory and a screened subset of the frozen workload.
Each arm must retain its excluded warmups. The full protocol uses the
compiled defaults and retains the original cache-priming schedule.

### Canonical result

The [checksum-bound result](../../data/research/bonsai-inference-20261201/P01.json)
compares fresh P01 blocks with the saved Prism llama.cpp and E00 blocks.
Each arm has three container blocks for text and three for vision with
two excluded warmups per shape. Each number below is a median of block
medians. TTFT is measured from request start to the first generated
stream delta, including reasoning. Vision TTFT includes the image
request and CPU processing.

| Metric | Saved Prism llama.cpp | Saved E00 | P01 |
|---|---:|---:|---:|
| Short decode, output tokens/s | 46.20 | 51.29 | 52.07 |
| 4K prefill, input tokens/s | 682.65 | 702.87 | 714.60 |
| 4K decode, output tokens/s | 59.38 | 61.70 | 62.48 |
| 30K prefill, input tokens/s | 569.31 | 596.05 | 626.02 |
| 30K decode, output tokens/s | 37.25 | 38.39 | 39.14 |
| Short TTFT, s | 0.226 | 0.214 | 0.217 |
| 4K TTFT, s | 6.031 | 5.862 | 5.763 |
| 30K TTFT, s | 53.450 | 51.052 | 48.612 |
| Vision TTFT, s | 1.469 | 1.609 | 1.482 |
| Peak global GPU use, MiB | 9938 | 9951 | 9344 |
| Peak server host RSS, MiB | 6369 | 6368 | 6369 |
| Weighted end-to-end ratio (observed envelope) | 1.000 (0.954–1.041) | 0.954 (0.935–0.991) | 0.929 (0.915–0.952) |

P01 reduced weighted median latency by 7.1% versus the stored Prism
reference and by 2.6% versus E00. The automatic promotion screen required
a 3% gain and separation of the block ranges. P01 missed both, and the
full alternating confirmation was skipped. The
profile weights are 35% short, 35% 4K, 15% 30K, and 15% Vision. The bounds
combine per-shape block extrema. Global GPU memory measurements include
background use. The server host RSS peaks were effectively unchanged.

The canonical audit found identical greedy responses for all measured
cases and passed the API, long-context retrieval, tool round trip, and
two-image gates. The timed Vision build reported TTFT. It omitted the
internal preprocessing and encoder stage markers at the benchmark
verbosity. The BF16 vision projector, weights, Flash Attention, 32,000
context, MTP depth two, and main and draft q8_0 CUDA caches matched the
reference settings. Startup readiness timing is retained separately in
the result file. The offline regression suite passed with local loopback
access enabled.

The standalone `./run.sh` verification used the measured P01 image.
It passed IPv4 localhost, IPv6 localhost, a non-loopback IPv4
address, the short chat and long-context API tests, and both image
questions. At diagnostic log verbosity, logged CPU preprocessing was
1.95 and 1.10 ms and encoder time was 1.074 and 1.255 s for the two
images. These are functional-run diagnostics, outside the warmed
comparison.

### P01 profile change

The instrumented E00 and P01 runs isolated request phases using the
same frozen input per shape. Counts are identical for the compared
recurrent concat kernels. P01 dispatches the SM120 tiled specialization
and no longer clones the target sampler in ordinary MTP decode.

| Profiled work | Calls E00 → P01 | Summed time E00 → P01, ms |
|---|---:|---:|
| Short decode, target recurrent concat | 4,512 → 4,512 | 148.1 → 17.9 |
| 4K prefill, target recurrent concat | 480 → 480 | 73.1 → 35.0 |
| 30K prefill, target recurrent concat | 2,928 → 2,928 | 581.9 → 249.7 |
| Short decode, target sampler clone | 94 → 0 | 76.8 → 0 |
| 4K prefill, activation transform and quantize families | 6,939 → 5,915 | 255.2 → 191.2 |
| 30K prefill, activation transform and quantize families | 44,362 → 36,690 | 1,972.1 → 1,471.5 |

Kernel family totals include related work beyond the changed dispatch.
The new Hadamard fusion ran 1,024 times at 4K and 7,680 times at 30K.
These profiled times show changes in execution and cannot establish
unprofiled end-to-end gains on their own.

### E13 and E14 bottleneck attribution

The E00 and P01 captures attach CPU context spans to CUDA launches and
retain a separate bucket for launches without a unique owner. One
request per shape is profiled after two excluded warmups. The grid
classifier reads the actual 248,320-token vocabulary and embedding
width 5,120 from the model log. Launch grids 20,694 and 41,387 are
compatible with the PTQ output projection. They provide shape
attribution. Full-vocabulary-size DtoH copies lack unique ownership in
the capture. CUPTI sums are CUDA activity time, and sampler spans
include their synchronizations.

On E00, the 30K request's decode window spent 1,166 ms of summed
CUDA time in target vector Attention and 98 ms in draft vector
Attention. The short decode request spent 54 ms and 5 ms in those
same paths. These observations reject a generic switch to vector
dispatch because the measured verifier already uses it. A future
kernel trial would need to reduce q8_0 traffic in the actual measured
query-width and context regimes.

E13 and E14 profiled the E00 build from `b7ccd9e` and the P01 build
from `3fb2ef4`. Neither created a runtime variant. The retained capture
driver and the phase attribution files are under
`results/bonsai-inference-next-round/profile-cupti-shapes.py` and
`results/bonsai-inference-next-round/profile-{E00,P01}/attribution.json`.

For short E00 decode the projection-shaped kernels contribute
127 ms on draft launches and 104 ms on target launches. Unattributed
DtoH transfers of full-vocabulary-row sizes total 281,098,240 bytes
across 95 copies and 14.3 ms of summed transfer time. Draft sampling
spans total 380 ms, including 378 ms of synchronization. The profiling
screen leaves full-vocabulary target verification in place, and the
identified draft projection budget does not justify a draft shortlist
on its own. Output-head grid matching alone cannot establish which
model tensor was read.

### E15, E17 and E18 short ablations

The short screen interleaved five arms in three different orders.
Each arm retained two warmups and six measured outputs per block.
The E15 and E18 arms use the reviewed P01 commit `3fb2ef4`, with the
proposal and recurrent-copy overrides applied in separate containers.
The evidence audit matched the raw requests and responses, model
hashes, image identities, launch flags, and telemetry. All arms matched
the expected greedy text, reasoning, finish reasons and usage. Draft
counters differed only in the explicit one-proposal arm.

| Arm | Decode, output tokens/s | End-to-end, s (block min–max) |
|---|---:|---:|
| E00 | 49.91 | 4.051 (4.041–4.103) |
| E17 only | 51.00 | 3.982 (3.945–3.999) |
| P01, depth two and tiled recurrent copy | 51.90 | 3.912 (3.819–4.044) |
| P01 with E15, one actual proposal | 52.89 | 3.837 (3.774–3.841) |
| P01 with E18 disabled, generic recurrent copy | 51.05 | 3.954 (3.926–4.065) |

E15 reduced draft proposals from 1,063 to 670 and accepted draft
tokens from 610 to 473 across the six measured outputs in each block.
It reduced median request time by 1.9% versus P01 and its interval
overlaps the depth-two interval. The short screen does not support a
default proposal-policy change. E18 reduced median short request time
by 1.1% versus the generic path. The intervals overlap, so the large
profiled kernel reduction does not establish a short endpoint gain.

The raw benchmark and replay command are retained locally under
`results/bonsai-inference-next-round`.

```sh
out=results/bonsai-inference-next-round
python3 -B "$out/run-followups.py"
python3 -B "$out/summarize-screen.py" "$out/screen-decode-summary.json" \
    "$out"/screen-decode/{E00,E17,P01,E15-depth-one,E18-generic} --compare-depths
```

### E16 and E18 4K prefill ablations

The 4K screen alternated P01 with each kernel independently disabled.
Three blocks each used two excluded warmups and three measured cases.
Every arm matched the text, reasoning, usage, cache and draft counts.

| Arm | Prefill, input tokens/s | Decode, output tokens/s | End-to-end, s (block min–max) |
|---|---:|---:|---:|
| P01, both kernels enabled | 729.22 | 64.08 | 7.576 (7.469–7.770) |
| P01 with E16 disabled, unfused activation preparation | 709.13 | 65.08 | 7.727 (7.546–7.836) |
| P01 with E18 disabled, generic recurrent copy | 707.80 | 59.88 | 7.844 (7.780–7.886) |

E18 improved median 4K end-to-end time by 3.4% versus the generic
path. It won all three paired blocks with narrowly separated observed
intervals. E16 improved median prefill rate by 2.8% and median
end-to-end time by 2.0% at 4K, with overlapping observed intervals.
The 4K result alone leaves its end-to-end benefit unresolved.

```sh
out=results/bonsai-inference-next-round
python3 -B "$out/summarize-screen.py" "$out/screen-prefill-4k-summary.json" \
    "$out"/screen-prefill-4k/{P01,E16-unfused,E18-generic}
```

### E16 30K prefill ablation

The focused long-context screen compared `3fb2ef4` with the same commit
and `BONSAI_PTQ_FWHT_MMQ=0`, leaving the tiled recurrent copy enabled in
both arms. Each of three interleaved container blocks used two excluded
warmups followed by the same 30,414-input-token case. Text, reasoning,
usage, cache behavior and draft counts matched exactly.

| Arm | Prefill, input tokens/s | Decode, output tokens/s | TTFT, s | End-to-end, s (block min–max) |
|---|---:|---:|---:|---:|
| Fused | 627.15 | 37.94 | 48.522 | 51.712 (51.614–52.272) |
| Unfused | 598.50 | 37.84 | 50.845 | 54.076 (53.144–54.111) |

E16 improved 30K prefill by 4.8% and reduced request latency by 4.4%.
It won every block and the observed endpoint intervals separated.
The 30K result supports retaining the fusion in P01.

```sh
out=results/bonsai-inference-next-round
python3 -B "$out/run-followups-long.py"
python3 -B "$out/summarize-screen.py" "$out/screen-prefill-30k-summary.json" \
    "$out"/screen-prefill-30k/{P01,E16-unfused}
```

### Next experiment

Astra High reviewed the canonical and short ablation results. With P01
now selected, an order-balanced comparison of its two-proposal default
and a one-proposal cap would test whether the observed 75 ms short median
gain transfers across the profile. Preserve the depth-two rollback layout
and audit committed outputs and proposal counters separately. Apply the
existing full-profile and correctness gates to changes from P01.

### Selected runtime

The user selected P01 as the Bonsai-Inference control after reviewing the
results. The archived automatic screen remains as measured. Use the existing
P01 text and Vision blocks for subsequent Bonsai-Inference comparisons and
the archived Prism blocks for comparisons against llama.cpp. The measured
P01 image is the local Bonsai-Inference default. E00 is available locally
as `localhost/bonsai-inference:e00`.

In `tests/compare-bonsai-inference.py`, use `--use-selected-reference` for
new candidates. This resolves the stored P01 paths and verifies both evidence
indexes and the image ID against the selected reference record. Pass the
stored Prism directories to `--text-reference` and `--vision-reference`.

The source audit traced P01 back to the measured E00 runtime. It retains
the E00 runtime settings and native backend, with its sampler patch revised
to avoid unconditional copies. The measured E00 changes are already in
P01. For Vision, E07 found a 16-thread CPU encoder lead in its isolated
screen, with a reversed result on the red image in the earlier run. The
E19 follow-up measured the real P01 API and found a lower first-token
latency for the red image. The blue-image and pooled completion ranges
overlapped. The production encoder uses 24 threads.

[P01 follow-up experiments](bonsai-inference-p01-followup.md)
[Selected identity and benchmark paths](../../data/research/bonsai-inference-20261201/selected-reference.json)

### Rebuild or run P01

Run the build on `bonsai-inference-prototype` at commit `3fb2ef4`, with
the normal pinned backend and model cache prepared. The runtime catalog,
patch checksums, and production defaults are in that commit.

```sh
mkdir -p "$PWD/results/bonsai-inference-build-tmp"
TMPDIR="$PWD/results/bonsai-inference-build-tmp" ./tools/build-bonsai-inference-backend.sh
TMPDIR="$PWD/results/bonsai-inference-build-tmp" ./image_build.sh --bonsai-inference
BONSAI_IMAGE=sha256:6e368e0761d7abd4c548d99707e4080ee75916b0291425dd4ba8f0bc5ff69efa \
    BONSAI_IMAGE_ENABLED=0 ./run.sh
```

The launch command selects the measured image already in local Podman
storage. The same image has the local tag `localhost/bonsai-inference:p01`.
To run a newly built image, use the ID in its build receipt.

[Recorded E00–E11 experiments](bonsai-inference-experiments.md)
