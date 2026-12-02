# Bonsai-Inference design

Started 2026-11-30 19:16:29 UTC. Stop new experiments by 21:56:29 UTC.
Finish by 22:16:29 UTC (23:16:29 CET). Development branch: `bonsai-inference`.

## Architecture and hardware

Bonsai-Inference will be an opt-in, target-specific source fork of the pinned Prism
runtime. Reuse its native HTTP/SSE server, GGUF loader, tokenizer, chat template,
sampling, MTP verification, and state lifecycle. This gives the first version
the same normal OpenAI-compatible endpoint for text and multimodal chat. Build
a separate executable and expose its identity distinctly from the installed
Prism control. Keep the existing deployment and reference image selectable.
The fork will change actual inference execution, with independent variants
for individual optimizations. Writing a new GGUF, recurrent, MTP, and Vision
stack from scratch in this window would displace correctness testing.

Model: Bonsai 2 27B PTQ1_0 MTP Lean, with separate BF16 multimodal GGUF.
The target is the RTX 5070 Ti Laptop GPU (SM120, 12,227 MiB) in WSL2, NVIDIA
driver 617.14 in the saved baseline, CUDA 12.8.1 toolchain as pinned in
`tools/backend-profiles.json`, and rootless Podman. Confirm live access outside
the sandbox. Control: image and executable pinned in the v1 protocol, Prism
source `f13265492743209a0fbedc2a2781af3f5f0eab13`. Keep 32,000 context, one slot,
Flash Attention, 2,048 / 512 batch sizing, MTP depth two, and q8_0 K/V for
target and draft. Place weights, embeddings, language state and KV on CUDA0.

Text uses the pinned tokenizer/template and hybrid attention/recurrent graph.
Vision accepts the existing inline PNG/JPEG API path, decodes and projects
through the pinned CPU BF16 projector, then inserts embeddings with the
existing position and attention rules. Text generation shares the same
CUDA path after image embeddings. No image-generation service will be loaded.

## Bottlenecks and hypotheses

The saved device copy calibration is 369.88 GB/s of read plus write traffic.
Dividing by roughly 6.3 GB of stored model data gives an optimistic scale of
59 model scans/s, before KV, state, MTP, or other traffic. Some tensors are
read with different cadence, so profile before estimating the actual decode
ceiling. The 42–50 TFLOP/s dense FP16 calibration is a different arithmetic
path from fused PTQ; it cannot bound effective PTQ prefill. The saved 4K and
30K rates differ by about 17%; use a focused profile to inspect PTQ MMQ,
recurrent prefill, and long-context q8_0 attention. Short decode should show
the balance of PTQ MMVQ, target/draft verification, the output head, and host
sampling or synchronization. Long-context decode should also expose q8_0 KV
traffic. Prioritize improvements that preserve numerics, kernel launch shape
and tensor/state semantics. Prior negative batch sweeps count as evidence
against repeating that search with the same settings.

## Measurement and acceptance

Assume a single interactive client with an equal weighting for short prompts
and 4K retrieval, and less frequent near-limit retrieval and image chat.
Freeze the primary score as 35% short decode, 35% 4K retrieval, 15% 30K
retrieval, 15% vision, applied to each case group's median end-to-end ratio
against the stored or newly matched control. Use the v1 frozen text plan,
including cache and context gates. Record actual prompt and output token
counts; fixed-cap decode must produce 192 tokens and normal-finish probes
must match their case-specific accepted output lengths for an engine-only
speed claim. Keep the cache track separate from the primary score.

Use the existing image-dependent vision acceptance pair, or freeze a dedicated
same-question image pair before collecting timing samples. Pin the exact image
bytes, questions, answer oracle, sampler and budget. If v1 has no compatible
timed vision stream, run the exact pinned reference for this new track once
and preserve v1 unchanged. On the same WSL2 host, use a fresh server per arm,
exclude at least two warmups per shape, retain three blocks with at least six
short decode samples per block, and show median plus min–max. Preserve raw
requests and streamed responses, both phase boundary timestamps, GPU
telemetry and immutable binary, model, projector and fixture identities.
Reuse saved v1 text controls during tuning.

Prefill counts newly evaluated input up to the first token sampled; native
decode uses accepted tokens after the first until the final generation
update. TTFT uses client request start to first generated SSE delta.
Vision TTFT uses the same boundary, including the image upload and processing.
If the runtime exposes them, report image decode/preprocessing and encoder
durations independently, with their scopes. Record launch-to-ready separately
and monitor peak global GPU use against 11,600 MiB. Capture host RAM as well
when observable. Use reference-level text and image answers, retrieval at
16K and 31K, and compare greedy token outputs on fixed diagnostic prompts
where claiming lossless changes. Keep changed precision outside the primary
comparison. Require a reproducible profile E2E gain beyond block spread and
at least 3%, with individual phase rates and regressions disclosed. Include
the existing API and tool acceptance probes. Only independently reviewed and
fully qualified commits can become the best verified version.

## Astra High design review and decision

Astra agreed with the opt-in source fork. Bind loaded shared-library hashes
in addition to the executable, and carry the reference's reasoning-controls
patch to keep generation semantics. Ship a first version with explicit
engine identity and Vision stage timing while retaining the reference
inference arithmetic. Stage measurements must be diagnostic and must not
change timing boundaries or output counts.

Archived 4K teacher-forced, MTP-off Nsight evidence attributes 66.96% of CUDA
kernel time to PTQ MMQ, 12.53% to GDN, 3.13% to FWHT, and 1.97% to Q8
preparation. This is a lead for profiling, not an MTP=2 performance estimate.
Skip the scale-shuffle regression and deprioritize adjacent Q8 reuse. Inspect
the MTP prefill path for repeated NextN embedding lookup/synchronization per
prompt row first. This is a small C++ candidate with a fallback and leaves
CUDA arithmetic unchanged if its indexing can be proven. For decode collect
a current MTP=2 trace before choosing between PTQ gate activation reuse and
the q8_0 Flash Attention path. The archived FWHT/MMQ fusion is a secondary
prefill option with standalone tests but no production timing. Add a 3% ceiling
for acceptable per-track E2E regression. Cap both overall memory and the
latency score as above.
