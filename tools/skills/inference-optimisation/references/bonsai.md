# Bonsai 2 observations from Prism `llama-server`

Optional evidence from the Bonsai deployment. This skill copy is based on
[Sybil Solutions revision `fda968e`](https://github.com/sybil-solutions/inference-optimisation-skill/tree/fda968e7fc1996aa23c67139c755fe541c9d4be0).
The inference measurements below used the Bonsai-compatible Prism fork of
llama.cpp and its `llama-server` executable. They apply to the pinned builds,
hardware, model files and workloads in the linked reports. Other engines,
including stock llama.cpp builds, can dispatch different kernels, expose
different timing boundaries or handle caches and speculation differently.
Use the observations as hypotheses for those engines and verify their
measurement boundaries and results independently.

- **Logical batch and microbatch can move different workloads in opposite
  directions.** On the WSL2 RTX 5070 Ti Laptop GPU, the 2,048 / 512 control
  remained the best supported single-slot setting. Moving only batch to
  4,096 raised 4K prefill by 6.9–7.7% in the initial sequence and slowed
  30K prefill by 3.0–4.8%. The 4K gain did not beat both adjacent controls
  in the repeat. At batch 2,048, a microbatch of 1,024 added 456–585 MiB
  of sampled global VRAM without a prefill win over both controls.
  [Batch sweep and repeat](../../../../docs/research/blackwell-batch-tuning-20261130.md)
- **Dense GEMM is a calibration with a different arithmetic path.** On that
  GPU, the skill's 50%-of-FP16-peak heuristic fell below observed PTQ1_0
  prefill. The follow-up cuBLAS INT8 probe characterized dense INT8. The
  fused PTQ path uses its own preparation, matrix kernels, attention and
  recurrent-state work. Its performance ceiling is still open.
  [Hardware and calibration results](../../../../docs/research/blackwell-batch-tuning-20261130.md#measured-hardware-reference)
- **PTQ1_0 and PQ2_0 had equivalent stored weights for the two audited
  Bonsai 2 pins.** Every decoded main-weight code and FP16 scale matched,
  along with the remaining tensor spans and metadata, including MTP. The
  codec layout and dispatched kernels differ. The pinned Prism revision
  already uses branch-free PTQ unpacking and wide MMQ tiles, so older PQ2
  prefill tables are weak predictors for that build. The local 30K runs
  showed a small PTQ lead against an earlier stored reference and did not
  establish universal throughput or floating-point equivalence.
  [Packing audit and kernel review](../../../../RECHERCHE.md#packing-recheck-and-ptq-kernel-review--october-3-2026)
- **The native backend and speculation results have explicit scope.** In
  three clean, paired WSL2 conversation runs, native SM120 with MTP depth 2
  improved mean decode by 8.6% and reduced conversation time by 5.1% versus
  the then-published Blackwell bundle. Bonsai DFlash2 at depth 7 accepted
  19.65% of drafts and decoded more slowly on that conversation. In its
  three small coding probes it accepted 80.95–91.84% and passed execution
  assertions. Prism selects DFlash1/DFlash2 from the draft metadata under
  the same `draft-dflash` strategy name. Repeating `--spec-type` appends,
  so a DFlash-only experiment replaces the existing MTP strategy. In this
  revision PTQ1_0 verification uses MMVQ for up to four columns and MMQ
  above four. A depth change can cross that dispatch boundary.
  [Backend and DFlash results](../../../../docs/research/20261002-performance-and-integration.md#clean-repetitions-after-competing-gpu-load-stopped)
- **Medium reasoning changed which MTP depth led on Blackwell.** In one
  ten-turn test per depth, MTP depth 2 decoded 9.3% faster than depth 1
  and produced identical reasoning and answer text. Depth 1 led on an
  earlier thinking-off measurement with different budgets and padding.
  The thinking-off measurement cannot establish the isolated effect of
  turning reasoning on.
  [MTP depth results](../../../../docs/research/20261002-performance-and-integration.md#blackwell-mtp-with-reasoning-enabled--october-2-2026)
- **GPU sampling failed on the tested Ada source build.** Main-model GPU
  sampling caused an illegal CUDA memory access on the third exchange on the
  RTX 4070 Ti SUPER. This is a version-specific rejected trial. Its partial
  timing has no usable throughput result.
  [Ada speed results](../../../../docs/research/20261002-performance-and-integration.md#measured-speed-results)
- **A specific draft-load exception came from automatic tensor splitting
  at zero free VRAM.** The pinned Prism code normalized a zero-sized
  one-device split and raised `vector::_M_range_check`. An explicit
  `--split-mode none --tensor-split 1` fixes placement for the single-device
  configuration. Extra VRAM still has to be available for the draft, caches
  and temporary buffers. With the competing GPU workload stopped, DFlash1
  and DFlash2 ran with CUDA PDL enabled.
  [Failure reproduction](../../../../docs/research/20261002-performance-and-integration.md#dflash-compatibility-and-failure-diagnosis)
- **Prism exposes native phase timers in the final SSE frame.** On the
  pinned revision `prompt_n` counts newly evaluated input after reuse,
  `prompt_ms` ends when the final prompt batch samples the first token, and
  `predicted_ms` is the elapsed time from there to the final generation
  update. `predicted_n` includes the first generated token. These scopes
  provide native phase rates alongside client TTFT. The project keeps a
  frozen, warmed reference for routine candidate comparisons and documents
  when to refresh it.
  [Bonsai reference protocol and evidence](../../../../docs/research/llm-engine-reference-v1.md)
- **Include 8,192 text tokens in Bonsai threshold sweeps.** Keep that
  measurement even when the suspected boundary is much lower. Record whether
  8,192 denotes the starting live context for decode or newly evaluated input
  for prefill. Prefill may split the input into smaller physical microbatches.
  Vision encoder thread sweeps use the actual image-token count.
