# P01 follow-up

The control is P01 at `3fb2ef4397c824fc9b5537a7bd714cdc816cf692`.
The [selected reference record](../../data/research/bonsai-inference-20261201/selected-reference.json)
pins the frozen text and vision evidence. Use the existing SM120 bandwidth
calibration, the 32,000-token context, CUDA q8_0 K/V, CPU BF16 vision, and
exclusive, warmed runs. The archived Prism runs remain available for the
overall comparison.

Retain the weighted endpoint gate of at least 3% faster than the selected
control, with disjoint observed weighted ranges, no required track more
than 3% slower and peak global GPU use below 11,600 MiB. Screen targeted
changes on identical warmed requests and leave the full frozen qualification
for candidates with a plausible profile-wide gain.

| ID | Hypothesis before the change | Screen and disconfirmation |
| --- | --- | --- |
| E20 | The existing early one-proposal cap avoids enough draft work to improve decode even after a 4K prompt. The previous P01 short-context screen overlapped and an older one-draft layout regressed at 4K. | Interleave depth two and the one-proposal cap on the same P01 image. Keep 4K prompts, output, cache, launch arguments and memory limits fixed. Compare proposal counters separately from output. Stop if decode or endpoint time worsens or the advantage overlaps observed spread. |
| E19 | Sixteen vision-encoder threads reduce CPU contention in the real image endpoint. E07 observed a workload-dependent advantage on isolated embeddings. Astra confirmed the pinned server shares its CPU thread setting with the encoder. | Vary only the encoder count on the same P01 image. Compare two image-dependent outputs, encoder time and endpoint TTFT. Stop if the effect is inconsistent across the two images or overlaps neighboring controls. |
| E21 | Astra found that the J128 PTQ1_0 loader decodes the final 32-bit block word and later issues repeated FP16 scale loads into the D4 slots. Reuse the high half already present in lane seven and leave the scale's shared layout and dot products intact. | Check the selected SM120 J128 non-fallback layout and compare the actual shared tile and full matmul bytes, including both fallback transitions and signed/zero scales. Inspect emitted instructions and screen kernel time before integrating. The captured J128 family accounts for 3.38 s at 4K and 26.03 s at 30K. About a 13% in-family gain is needed for a 3% weighted endpoint gain on its own. |
| E22 | Astra identified the five dependent packed-trit reconstruction steps in the leading three-column native verifier kernel (2.445 s summed CUDA time for a 4.004 s profiled short decode). Compute quotient differences from the original packed bytes using independent powers of three. | Compare the unchanged native template with a renamed experimental template, both for two and three verifier columns, using real packed FFN tensors, an odd guarded tail, and GPU event timings. Stop if exact output fails, registers spill enough to erase the gain, or the isolated ratio falls short of a plausible endpoint gain. |
| E23 | Varying the working set and theoretical resident block limit independently can show which of the two launch constraints has a larger effect on the existing three-column verifier. | Run the same kernel binary on both actual FFN tensors with one repeated weight address or a rotation totaling at least four times L2, crossed with the native block limit or a two-block limit induced by unused shared memory. Confirm capacity and identical output, hold the requested carveout and work constant, and reverse order. Stop this line if effects depend on order or leave too little headroom for an endpoint gain. |
| E24 | One three-column vector flash attention CTA per head and KV partition can reuse q8_0 K/V across all three MTP verifier queries. Astra verified that the two-tile P01 launch already shares loads within each tile. | Compare the unchanged two-column template with the three-column instantiation at the archived grid sizes, preserving the KV partition count and combine order. Require exact finite outputs and a repeatable reduction at long context. Use the existing native trace to decide whether the result warrants an API integration. |
| E25 | Measured eligible warps, active warps, DRAM read bytes and L2 hit rate can help distinguish scheduling limits from memory traffic in the P01 three-column PTQ verifier. | Target the unmodified verifier in the real-weight E23 harness with Nsight Compute. Retain the tool output and mark inaccessible counters as unavailable. |
| E26 | The q8_0 verifier attention improvement may extend to the proposed dispatch boundary of 1,024 live KV tokens. | Use the P01 batch-invariant split at exactly 1,024 live and padded tokens. Compare the same two-column and three-column kernels in both warmed orders. Report the paired ranges and require byte parity. |
| E27 | The three-column kernel may still win at 512 live KV tokens, where P01 uses fewer splits than at 1,024. | Repeat E26 at exactly 512 live and padded tokens using the calculated P01 split count, both warmed orders, and byte parity. |
| E28 | At 125, 128 and 256 live tokens P01 can use the same 256-token physical tile and one KV split. Increasing the number of unmasked keys within that tile may have less effect than crossing into a second split. | Repeat 125 and add 128 and 256 using the same physical tile, split calculation, causal masks, warmed orders and parity checks. |
| E29 | The opposite effects at 256 and 512 live tokens persist across fresh process repetitions. | Run three independent repetitions of each size, including both warmed orders. Report the median paired change per repetition and the full observed range. Require byte parity. |

## P01 source and evidence review

The independent Astra High review replayed the six source patches at the
selected P01 commit and verified the 19 resulting file hashes. Its CPU
checks covered 73,920 sampler rollback parameter combinations and six
dispatch widths for each of the fused Hadamard and recurrent concatenation
paths. It found no concrete runtime defect in the default dense,
single-sequence Bonsai 2 workload. A prior forced microbatch-three
checkpoint probe faulted in the E00 control before verification. P01's
default microbatch is 512, and the zero-snapshot replay probe at 512 passed.

The comparison command now offers `--use-selected-reference`, which binds
the current control to the image and both evidence index hashes. An image
can load a diagnostic library from a mount and retain its original ID, as
E19 demonstrates. The canonical comparator rejects a nonempty
`LD_PRELOAD` in the recorded container identity. The diagnostic
comparators still allow explicitly changed proposal counts while checking
output, usage and cache behavior.

The saved P01 self-comparison reproduced the pinned text and image
evidence with a zero change against the selected control. The checks
rejected older E00 evidence, the wrong image ID and E19's diagnostic
preload as a canonical run. The offline regression suite and the small
test that covers both required index hashes and the selected image passed.

```bash
python3 -B tests/compare-bonsai-inference.py \
  --text-reference results/llm-engine-reference-v1-llama-cpp-20261130 \
  --vision-reference results/bonsai-inference-20261130/reference-vision \
  --candidate "$candidate_text_results" --candidate-vision "$candidate_vision_results" \
  --use-selected-reference --output "$comparison_report"
```

Astra revisited the profiling data after E20. The saved short-decode
trace has 37,694 three-column verifier launches, or 94 passes across
401 matrices containing 5.60 GB of packed weights per pass. The 2.445 s
summed kernel duration implies about 215 GB/s of logical weights while
those kernels execute. The earlier 370 GB/s copy calibration counts both
reads and writes. The trace lacks hardware DRAM traffic counters, so the
gap does not quantify further recoverable throughput. The decode graph
already shares eligible transformed activations. Additional changes
to overlap or layout need measurements of their targeted stalls or
traffic.

## E20 one-proposal cap after 4K

Both arms use P01 commit `3fb2ef4397c824fc9b5537a7bd714cdc816cf692`
and the same image. The variant changes the existing
`BONSAI_MTP_SINGLE_PROPOSAL` setting and retains the depth-two startup
layout. The code was previously reviewed in the P01 diagnostic path.
Three alternating AB/BA/AB blocks per arm used two excluded warmups and
three measured requests in each block. All 18 measured requests passed.
Visible text, reasoning, finish reason, usage and cache counters matched.
Proposals and acceptances changed from 84 and 81 to 62 and 60 per request.

| Metric | P01 depth two | E20 depth one |
| --- | ---: | ---: |
| 4K prefill, input tokens/s | 710.42 | 710.09 |
| TTFT, s | 5.796 | 5.798 |
| Decode, output tokens/s | 63.77 (62.11–64.40) | 55.51 (55.10–55.93) |
| Request completion, s | 7.658 (7.519–7.701) | 7.980 (7.911–8.070) |
| Maximum global GPU use, MiB | 9,432 | 9,432 |

Rates and latencies use medians of block medians, with observed block ranges
in parentheses. Decode fell 13.0% and median request time increased 4.2%.
Keep the fixed depth-two default. E20 extends the short crossover result
from E15. A later adaptive rule needs held-out measurements and a reliable
predecision signal for low acceptance before it changes the proposal count.

Reproduce on the frozen model and image with `python3 -B
results/bonsai-inference-p01-followup/run-e20.py`. The two raw evidence
indexes in `results/bonsai-inference-p01-followup/screen-prefill-4k/`
have SHA256 values `a2f44197da751f5e68c6250a15c786e0d8fb21b880c802b924ce83ba8cfa5ea6`
(P01) and `e6752526ddd9bac5ebc687ffac9b91073012ceefbb569317e1fbb313a09c9883`
(E20). The audited summary is `E20-summary.json`.

## E19 isolated CPU vision thread count

The control and variant use the same P01 commit and image with the same
interposer. The interposer checks for the inherited 24-thread CPU configuration
and changes only the value passed to `mtmd_init_from_file` to 24 or 16.
The host language thread setting, CUDA libraries, model weights, projector,
and logging verbosity are held fixed. This is the configured encoder thread
count. It is not a measurement of the effective OpenMP team.

An independent Sol 6.2 Medium reviewer checked the pinned ABI, dynamic
callsite and immutable library identity. It found no execution-path defect
and flagged pooling across fixtures and the incomplete recording of the
interposer. The run verifies the mapped library and embeds its hash, its
configuration and stage events bound to each sequential request. Each of the
three alternating blocks per arm used two excluded warmups per fixture and
three timed requests per fixture. All 36 timed requests passed, including
exact text, reasoning, finish reasons, usage, cache counts and draft
counters for the two image-dependent answers.

| Metric | P01 24 threads | E19 16 threads |
| --- | ---: | ---: |
| Red square CPU encoder, s | 1.316 (1.148–1.331) | 0.860 (0.845–0.862) |
| Red square vision TTFT, s | 1.795 (1.637–1.819) | 1.357 (1.317–1.398) |
| Blue circle CPU encoder, s | 0.913 (0.870–1.025) | 0.869 (0.862–0.886) |
| Blue circle vision TTFT, s | 1.394 (1.349–1.577) | 1.367 (1.363–1.401) |
| Combined vision completion, s | 3.005 (2.776–3.136) | 2.786 (2.760–2.846) |
| Combined vision decode, tokens/s | 54.23 | 54.69 |
| Maximum global GPU use, MiB | 9,419 | 9,419 |

Values use medians of block medians, with observed block ranges in
parentheses. CPU preprocessing was about 1.2–1.5 ms. Encoder time
explains the red-frame first-token improvement. The blue-frame and
combined completion ranges overlap. The 7.3% combined vision median
improvement would contribute about 1.1 percentage points if it held
with a 15% vision weight. Keep the 24-thread default. Reconsider the
isolated encoder setting if a distinct image-heavy workload or a broader
image set confirms the benefit. The matched control ran with the
diagnostic interposer and logging. Its medians are local to this screen.

Run `python3 -B results/bonsai-inference-p01-followup/run-e19.py`
with the saved `vision-threads.so`. The two raw evidence indexes in
`screen-vision-threads/` have SHA256 values
`3c7fc2d319f0ee9c3a1619a08c632d9ef66d94f3f6921ea743215bb3bea25536`
(24 threads) and
`a41b322e44e70e455f5889dee821114f2a277b6ab868495e3f9b0186d0194282`
(16 threads). The audited stage summary is `E19-stages.json` with
SHA256 `d58ae4530a3f8872b7080867999fdc038b150be465eb8333b9a7cb9796ff4679`.

## E22 native verifier trit arithmetic

The control is P01 commit `3fb2ef4397c824fc9b5537a7bd714cdc816cf692`.
The variant is a separately named copy of the exact native verifier in the
diagnostic executable. It replaces only the two `qs` unpack loops.
The branch was not integrated into a server. The standalone source,
build hashes, executable and SASS are retained under
`results/bonsai-inference-p01-followup/{e22-tool,E22-w2,E22-w3}`.

The independent Sol 6.2 Medium reviewer verified all 327,680 packed
byte-pair arithmetic cases on CPU and inspected alignment, layout and tail
guards. Its harness findings led to frozen input hashes before compilation,
an explicit width in the build manifest and each result, and a best-effort
label for compute-process telemetry. For two and three verifier columns,
the CUDA probe returned bit-identical output with both real packed FFN
tensors and an odd 896-by-67 strided matrix with output canaries. It used
synthetic PT activations and checked direct-launch output.

| Verifier columns | Shape K × M | Median paired E22 duration change, forward | Reverse |
| ---: | --- | ---: | ---: |
| 2 | 5120 × 17408 | −1.9% | −1.3% |
| 2 | 17408 × 5120 | −0.1% | −1.9% |
| 3 | 5120 × 17408 | +0.9% | −1.7% |
| 3 | 17408 × 5120 | +12.7% | +17.4% |

These are CUDA event-bracketed graph replay times per launch for two
tagged tensors, including any gaps between launches. Each order has four
excluded ABBA warmup rounds and twelve measured paired rounds. The
two-column ranges overlap no change. At three columns the down
projection slowed in both launch orders. There were no spills in the
tested specializations and the three-column register count changed from
168 to 167. The proposed family needed about 12% improvement across all
eight shapes, or about 18–19% if confined to the FFN shapes, to justify
runtime integration. Discard E22. It provides no measured API gain.

Use `e22-tool/run.sh PRISM_SOURCE OUTPUT_DIRECTORY build` and then
`run` with `BONSAI_E22_COLUMNS=2` or `3` in the same results directory.
The benchmark verifies the model and build inputs before timing.
`E22-summary.json` binds both scheduling orders and the build and
telemetry evidence for both widths with SHA256
`3d96b94bbaa1002ba4cbe318814c864f4ecf4ead82e3c36060c36dce63aee5a3`.

## E21 packed PTQ scale reuse during prefill

The candidate is `919a277f45ee0e3f7ca4fdea7bf3d1eccab5953f` on
`bonsai-inference-e21`, based on the P01 selection commit
`0723ba8eb69e089c67f6d21034beca89d06e5bac`. Only the full J128
PTQ1_0 tile on SM120 takes the new path. Lane seven replicates the
loaded FP16 scale into four existing D4 slots via an aligned vector
store. The shared tile declaration receives explicit 16-byte alignment.

The independent Sol 6.2 Medium reviewer verified the patch's pinned
input and output hashes and the row, block and alignment invariants.
It found no concrete bounds or synchronization defect. The trial reuses
P01's typed four-byte pack load across the `qs` and `qh` fields of the
enclosing block. The review identified a C++ aliasing and subobject
boundary concern in that load, with no observed miscompile. A change
intended for deployment must address this concern before promotion.
The branch has a separate build receipt and image; the selected P01
runtime stays in the main checkout.

The E21 image ID is
`sha256:0c61465d91dfdc5a2418d24e4ae7df5dcb782adf6e2fab325ed21681d1176830`.
Disassembly confirmed that the selected J128 specialization eliminates
eight static `LDG.E.U16.CONSTANT` instructions and emits 16 `STS.128`
instructions. It also adds local-memory loads and stores and grows from
6,784 to 6,896 instructions. The sampled PTQ1_0 J128 fallback and J24,
Q4_0 and Q8_0 instruction sequences match exactly. Static counts describe
the emitted kernel. They do not measure how often each path executes.

Both direct SM120 matmul probes produced byte-identical output. Their
CUPTI activity confirmed J128 dispatch for the full and fallback paths,
including the strided K/N tail case. The 4K teacher-forced run reproduced
all 75 full-vocabulary logit rows, positions and 299,896,544 bytes of
serialized state, including q8_0 KV and recurrent state, from the frozen
P01 capture. Run `bash results/bonsai-inference-p01-followup/run-e21-numerics.sh`
followed by `python3 -B results/bonsai-inference-p01-followup/run-e21.py`.
The numeric manifest `E21-numeric-sha256.txt` has SHA256
`aed90f0e094b05f3f416fb12a4a5d897e0fb1eebe27e040e3a23bdc6c39cfce7`.
The build receipt has SHA256
`4815ebdcfffaf78c73a6d8e8e32899c769a85a1685be2fdddd4388e8b42de50d`.
The static instruction summary `E21-sass-summary.json` has SHA256
`ee6d75ff2eeafcca4886e5956c27dbdb4a9288e7e20d7cfa7be52121993f8403`.

Three AB/BA/AB blocks used two excluded warmups and three measured
requests per arm and block. All 18 measured requests passed and the
outputs, reasoning, usage, cache and draft counters matched. Each value
is the median of block medians, with the observed block range in parentheses.

| Metric | P01 | E21 |
| --- | ---: | ---: |
| 4K prefill, input tokens/s | 712.11 (710.35–729.53) | 582.40 (577.76–583.10) |
| TTFT, s | 5.782 (5.644–5.797) | 7.069 (7.061–7.126) |
| Decode, output tokens/s | 64.13 (61.54–64.66) | 62.12 (61.43–62.36) |
| Request completion, s | 7.656 (7.632–7.758) | 9.032 (8.971–9.108) |
| Maximum global GPU use, MiB | 9,435 | 9,435 |

Reject E21. The 4K prefill rate falls 18.2% and request time rises 18.0%.
The emitted local-memory instructions and instruction growth give a
mechanism to investigate if this loader is revisited. The phase result
establishes a regression. The measured 4K loss already fails the required
track guard, so E21 stops before 30K and full qualification.

The P01 and E21 evidence indexes in `E21-screen-prefill-4k/` have
SHA256 values `1a553a967c022e0638efef2c5a62a3a18bdf0b91c880aef1695457455e481d2f`
and `db434025f0ba07d71b344e956883ea5e7f7b997b31bdcfda4166c4b79d83bc69`.
The audited `E21-summary.json` has SHA256
`10adf12e2e0d75a1ec4412694c4f6d6acc866c44f55eb0de77a6561fb4fae4be`.

## E23 verifier working set and launch capacity

Astra proposed a diagnostic on the unchanged P01 three-column verifier
after E22. E05 changed the weight layout on rotated replicas. E06 changed
register allocation from 168 to 128 while raising resident-block capacity.
E23 isolates weight addresses and launch reservation on a single compiled
kernel and holds the requested shared-memory carveout fixed. It uses both
real FFN tensors from E22, synthetic prepacked activations, the batch-invariant
reduction and equally sized captured graphs in all four conditions. Current
CUPTI activity traces do not expose physical DRAM traffic or achieved warp
occupancy for these runs.

An independent Sol 6.2 Medium reviewer found no concrete bounds or launch
defect in the diagnostic. It identified a missing cross-replica and graph
output check. The probe now compares those outputs byte for byte with
the first replica and preserves the strided-tail canaries. CUDA reports
the theoretical resident-block limit. The driver may choose a different
actual carveout under the same request, so the launch comparison measures
sensitivity to added shared reservation. Graph-scheduled CUDA event time
includes gaps between launches and cannot establish a full API gain.

Both 19,496,960-byte tensors fit individually in the reported 37,748,736-byte
L2. The rotated condition used eight equal replicas totaling 155,975,680
bytes. The same 168-register, zero-local-memory kernel reported three-block
capacity at the native reservation of 5,904 or 13,152 bytes. It reported
two-block capacity at 33,040 or 33,120 bytes, respectively. All direct and
graph output checks passed in both orders, including the direct strided-tail
check. Each order retained four excluded warmup rounds and twelve measured
rounds, with 192 kernel launches per timed graph-event interval per cell.

| Change in median paired duration | Up projection, forward / reverse | Down projection, forward / reverse |
| --- | ---: | ---: |
| Rotate weights at native capacity | +6.5% / +5.4% | +0.2% / −1.5% |
| Rotate weights at reduced capacity | −6.6% / −2.3% | +0.6% / −1.6% |
| Reduce capacity with one repeated address | +51.8% / +36.6% | +25.7% / +23.3% |
| Reduce capacity with rotated addresses | +24.3% / +28.2% | +17.5% / +18.0% |

Observed pair ranges for all address-rotation comparisons include zero.
All eight capacity comparison medians are slower at two blocks, while
several observed ranges include zero. Protect the current launch resources.
This experiment does not estimate a gain from going above the native
three-block capacity. Keep the kernel and avoid whole-model cache-layout
work based on this address test alone. If GPU counters become accessible,
the next probe is an isolated profile of eligible warps, DRAM read traffic
and L2 hit rate on the same unfused FFN kernels with the current launch
parameters. The counters would distinguish exposed stalls from cache traffic
before changing register allocation or tiling again.

Run `e23-tool/run.sh PRISM_SOURCE OUTPUT_DIRECTORY build` and `run` under
`results/bonsai-inference-p01-followup/`. The source inventory matches the
pinned E22 inputs. `E23-summary.json` binds the raw measurements, exact
output checks and diagnostic identities with SHA256
`b8ff507891b10162d3f6f33f2e11749b3b0f76983c4ba3e5f9df77be25e98756`.

## E24 three-column q8_0 verifier attention

The P01 SM120 image already shares K and V within the two-column tile. Astra
confirmed that the emitted packed K dot instructions use the same K register
for two different queries. The archived batch of three queries still uses two
x tiles over the same cache, one of them with a padded column. The archive
contains 712 matching launches in the 4K decode window (191.25 ms summed CUDA
time) and 727 in the 30K decode window (1,264.84 ms).

The [standalone CUDA probe](../../tools/benchmarks/q8-attention-verifier.cu)
instantiates the unchanged P01 kernel for two and three columns in a single
binary. The variant reduces the x dimension from two CTAs to one per KV
partition and head. It preserves P01's splits and combine order, with
128 threads per CTA, width 256, 24 query heads, four interleaved q8_0 KV
heads, and distinct causal masks. The 30K cases cover both sides of the
30,464-token padding boundary. Inputs are synthetic and use model strides.
One repeated cache and eight rotated caches cover different working sets.
For long contexts the timed interval includes the unchanged combine kernel.

A fresh independent Sol 6.2 Medium review found that legacy-stream poisoning
could race with the nonblocking test stream and once-only poisoning could
hide a missing write on later replicas. The revised probe synchronizes setup
and poisons each replica on the measurement stream. The reviewer rechecked
the revised tensor layouts, bounds, split indexing and graph dependencies
and found no further concrete issue. Direct outputs from all replicas and
the final graph state passed byte-for-byte checks on the partial output,
softmax metadata and combined output. The checks also enforce finite active
values and untouched guards and inactive buffers.

Both kernels use 255 registers per thread. The two-column stack is 80 bytes
per thread and the three-column stack is 128 bytes. The assembler reported
zero spill loads and stores for both. Both orders retained four excluded
warmup pairs and twelve timed pairs per shape and working set, with CUDA
events around 16 graph-scheduled calls per arm. The table shows median
paired change in event time and the full observed paired range. Negative
values indicate less time.

| Live KV tokens | KV replicas | Forward change [min, max] | Reverse change [min, max] |
| ---: | ---: | ---: | ---: |
| 125 | 1 | +18.0% [+17.0%, +18.7%] | +18.0% [+7.6%, +18.7%] |
| 4,117 | 1 | −27.7% [−32.9%, −17.4%] | −27.8% [−39.1%, −27.6%] |
| 4,117 | 8 | −21.6% [−25.3%, −21.0%] | −22.5% [−31.0%, −4.2%] |
| 30,417 | 1 | −23.5% [−27.0%, −13.1%] | −25.9% [−40.5%, −18.8%] |
| 30,417 | 8 | −23.8% [−29.2%, −15.1%] | −28.0% [−45.8%, −18.5%] |
| 30,480 | 1 | −22.6% [−35.3%, −4.5%] | −23.5% [−29.4%, −18.4%] |
| 30,480 | 8 | −22.0% [−35.2%, −13.4%] | −18.7% [−24.6%, −10.7%] |

Keep the 4K and 30K technique for a later combined candidate. The archived
4K and 30K traces imply about 1.23 weighted percentage points across the
two text tracks even if those CUDA launches disappeared completely, using
their summed durations as a first-order estimate. Applying the isolated
reductions gives roughly 0.3 weighted percentage points across those
tracks. This is a projection from archived trace attribution. CUDA event
times for the synthetic probe do not measure API latency or physical K/V
traffic. The short-context penalty rules out applying the change by query
width alone. Any later integration should gate on the KV length and check
that dispatch preserves the baseline split and passes API parity.

The unchanged kernel source is from P01 commit
`3fb2ef4397c824fc9b5537a7bd714cdc816cf692`. The two instantiations and the
test harness are the variant at the commit introducing the probe. Run
`bash results/bonsai-inference-p01-followup/E24-E25/run-e24.sh build` and
`bash results/bonsai-inference-p01-followup/E24-E25/run-e24.sh run` with the
verified P01 source tree and native runtime available. The retained runner
uses the local pinned CUDA 12.8 compiler image and checks the E22 source
inventory before and after the build. The local `summary.json` binds source,
build, raw timings, parity, telemetry and archived traces. SHA256
`99f6477ffeda73e969945ead9685551e4999922d586a44617acea758bff4f85a`.

## E25 P01 verifier hardware counters

Nsight Compute 2025.1.1 targeted the unchanged P01
`mul_mat_vec_ptq1_0_pt` kernel in the three-column E23 real-weight
diagnostic. It connected to the diagnostic on CUDA0, returned
`ERR_NVGPUCTRPERM` and exited with status 1. Eligible warps, active
warps, physical DRAM reads and L2 hit rate are unavailable on the
current Windows-driver configuration. The application timing rows in
the profiler log are excluded.

The profiler was run with `--devices 0 --kernel-name regex:mul_mat_vec_ptq1_0_pt
--launch-skip 6 --launch-count 1 --cache-control none --clock-control none
--metrics smsp__warps_eligible.avg.per_cycle_active,sm__warps_active.avg.pct_of_peak_sustained_active,dram__bytes_read.sum,lts__t_sector_hit_rate.pct
--csv` on the retained E23 diagnostic and the pinned model. The raw failure
is `results/bonsai-inference-p01-followup/E24-E25/E25-ncu-first.log`, SHA256
`843f83515329a5c8cded7596b4addc49b23e9409995b378dcc1a0235472a4433`.
A repeat requires counter access on the host. Astra recommends including
issue rate and an L2 read-sector-specific metric if the driver exposes them.
[NVIDIA explains how Windows administrators control access](https://developer.nvidia.com/nvidia-development-tools-solutions-err_nvgpuctrperm-permission-issue-performance-counters).

## E26 exact 1,024-token boundary

The E24 probe at parent commit `17ea910` gains a separate `1024` mode.
It uses three causal queries in exactly 1,024 live and padded KV tokens.
The probe reproduces P01's batch-invariant launch calculation using its
compiled two-column kernel. It selects three splits at four KV tiles,
46 SMs and a two-block resident capacity. Both arms use those splits.
An independent Sol 6.2 Medium review confirmed the launch calculation,
mask and CLI behavior and reported no concrete defect. The eight rotated
caches total 17,825,792 bytes, below this GPU's L2 capacity.

Both orders retain four excluded warmup pairs and twelve timed pairs per
working set. Direct outputs, final graph outputs and guards pass the
same checks as E24. Timing is per attention call plus its combine, with
samples taken around batches of sixteen CUDA graph-scheduled calls.

| KV replicas | Order | Two columns, median | Three columns, median | Paired time change [min, max] |
| ---: | --- | ---: | ---: | ---: |
| 1 | Forward | 46.18 µs | 32.56 µs | −29.4% [−29.6%, −28.9%] |
| 1 | Reverse | 47.33 µs | 33.57 µs | −29.0% [−31.9%, −28.6%] |
| 8 | Forward | 45.61 µs | 32.19 µs | −29.4% [−52.7%, −29.0%] |
| 8 | Reverse | 45.48 µs | 32.07 µs | −29.5% [−29.8%, −5.2%] |

Retain the result for a future long-context dispatch experiment. At exactly
1,024 tokens the isolated gain is measurable in both orders. The dispatch
crossover below 1,024 live tokens and API impact remain unmeasured.
P01 stays selected. The previously stored E24 and Prism measurements
supply their respective controls.

Run `bash results/bonsai-inference-p01-followup/E26/run-e26.sh build` and
`bash results/bonsai-inference-p01-followup/E26/run-e26.sh run`. The runner
checks the same E22 source inventory as E24. The local E26
`summary.json` binds source, timings, parity, telemetry and the E24 archive.
SHA256 `42b908bfe88fe16ca91d3d0932795cbc241c8f351d771fc9d90ac62f8f1a3270`.

## E27 exact 512-token measurement

The probe at parent commit `06a8845` gains a separate `512` mode.
It uses three causal queries in exactly 512 live and padded KV tokens.
The P01 split calculation selects two splits at two KV tiles. The
standalone comparison uses the same four excluded warmup pairs and twelve
timed pairs per order and working set as E26. Direct and final graph
outputs passed the bytewise, finite-value and guard checks in both orders.

| KV replicas | Order | Two columns, median | Three columns, median | Paired time change [min, max] |
| ---: | --- | ---: | ---: | ---: |
| 1 | Forward | 29.86 µs | 22.41 µs | −24.9% [−30.9%, +13.5%] |
| 1 | Reverse | 29.83 µs | 22.41 µs | −24.8% [−28.1%, −24.1%] |
| 8 | Forward | 29.80 µs | 22.31 µs | −25.2% [−25.3%, −24.8%] |
| 8 | Reverse | 29.81 µs | 22.35 µs | −25.0% [−25.9%, −24.6%] |

The candidate was faster in 47 of 48 timed pairs. Retain the single slower
pair in the observed range. E27 extends the isolated advantage to 512
live tokens. The crossover between the measured 125 and 512 cases and
the API impact remain unmeasured. Keep P01 as the selected runtime.

Run `bash results/bonsai-inference-p01-followup/E27/run-e27.sh build` and
`bash results/bonsai-inference-p01-followup/E27/run-e27.sh run`. The probe
uses the same source inventory and compiler as E26. The local E27
`summary.json` binds source, timings, parity and telemetry.
SHA256 `8def50bc28aaa99e5caa1808e4f7363acb314078a6030001439cc1b77a19d98d`.

## E28 short-context boundary measurements

The probe at parent commit `e6e84df` adds a `short` mode for 125, 128 and
256 live KV tokens, with three causal queries in each case. The P01 cache
rounds these lengths to a 256-token tile and the split calculation selects
one split for both arms. Leave the kernel, cache representation and warm
measurement procedure unchanged. Each shape uses one KV address and four
excluded warmup pairs followed by twelve timed pairs in each order. Direct
and final graph outputs passed the bytewise, finite-value and guard checks.

| Live KV tokens | Order | Two columns, median | Three columns, median | Paired time change [min, max] |
| ---: | --- | ---: | ---: | ---: |
| 125 | Forward | 16.48 µs | 19.44 µs | +17.9% [+17.1%, +20.4%] |
| 125 | Reverse | 16.52 µs | 19.52 µs | +18.0% [−69.8%, +19.5%] |
| 128 | Forward | 16.51 µs | 19.42 µs | +17.6% [+16.8%, +18.8%] |
| 128 | Reverse | 16.59 µs | 19.55 µs | +17.9% [+14.4%, +19.4%] |
| 256 | Forward | 16.58 µs | 19.55 µs | +17.9% [+17.1%, +19.4%] |
| 256 | Reverse | 16.55 µs | 19.42 µs | +17.1% [+16.5%, +18.5%] |

The 125-token repeat reproduces the E24 median effect. The candidate was
slower in 71 of 72 timed pairs. Retain the single 64.51 µs control sample
at 125 tokens in the reverse range. The measured change in direction falls
between 256 and 512 live tokens and coincides with the change to two KV
splits at the measured 512-token shape. The 257–511 range and production
dispatch behavior remain unmeasured.

Run `bash results/bonsai-inference-p01-followup/E28/run-e28.sh build` and
`bash results/bonsai-inference-p01-followup/E28/run-e28.sh run`. The local
E28 `summary.json` binds source, timings, parity and telemetry.
SHA256 `e3984c157e9c496a7a79d364aa1515864144a09a28d6e0fa8fff46b3a204e109`.

## E29 reproducibility at 256 and 512 tokens

The probe at parent commit `a6c00cb` adds a direct `256` mode. Repeat
the 256- and 512-token comparisons three times each. Each repetition
starts a fresh CUDA process per size and order, for twelve processes in
total. Flip the shape and order sequence in the second repetition.
Preserve one KV split at 256 and two at 512, with one repeated KV address
at 256 and one repeated or eight rotated addresses at 512. Retain four
excluded warmup pairs and twelve timed pairs per order and working set.
Direct and final graph output checks passed in every process.

| Repetition | 256 tokens, paired median [min, max] | 512 tokens, paired median [min, max] |
| ---: | ---: | ---: |
| 1 | +17.8% [+16.9%, +19.8%] | −25.1% [−58.3%, −23.8%] |
| 2 | +17.8% [+17.1%, +20.3%] | −25.0% [−27.3%, −23.6%] |
| 3 | +17.8% [+16.7%, +18.9%] | −24.9% [−55.1%, +12.9%] |

The candidate was slower in all 72 pairs at 256 and faster in 141 of
144 pairs at 512. The 512-token median remains consistent across
repetitions with all outliers retained. This confirms the isolated effect
at the two measured points. The dispatch crossover and API gain remain
unmeasured.

Run `bash results/bonsai-inference-p01-followup/E29/run-e29.sh build` and
`bash results/bonsai-inference-p01-followup/E29/run-e29.sh run`. The E29
`summary.json` binds source, timings, parity, telemetry and prior evidence.
SHA256 `ac089da48655fb0dbaa1169859c9f48f2ad13391285d987c6fec864ff449d5b2`.

## Decision

Keep P01 as the selected engine. E20 and E21 fail the endpoint screen,
the isolated E19 benefit remains within the pooled observed spread, and
E22 and E23 supply kernel findings without a qualifying runtime change.
E24, E26 and E27 improve isolated attention at 512, 1,024 and the measured
longer shapes and are retained for a later combined candidate. E25 is
blocked by counter access. E28 reproduced the short-context regression and
extended it to the 128- and 256-token shapes. E29 confirms the opposite
medians at 256 and 512 across all three independent repetitions.
The saved P01-to-Prism comparison remains 7.1% lower weighted endpoint
time. The archived full runs are retained for future candidates.
