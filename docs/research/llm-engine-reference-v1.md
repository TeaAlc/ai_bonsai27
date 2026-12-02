# LLM inference reference protocol v1

Use this protocol to compare runtime or engine candidates on the same host.
The stored reference below uses Bonsai 2. Compare engines running Bonsai 2.5
with matched Bonsai 2.5 weights. The primary profile is one streaming request
at a time on the WSL2 RTX 5070 Ti Laptop GPU. Run the fixed text workload and
its acceptance probes with the image-generation service disabled. Vision
qualification uses the LLM's BF16 projector. Parallel serving, agentic coding,
image generation and independent cold startup require their own workload.

## Reference identity and controlled changes

- The reference uses Bonsai-compatible Prism llama.cpp with native CUDA
  SM120, Bonsai 2 27B PTQ1_0 MTP Lean, BF16 vision and model ID `bonsai2-27b`.
- The reference launch uses 32,000 context tokens, one slot, logical batch
  2,048, microbatch 512, MTP depth 2, Flash Attention, q8_0 main and draft K/V,
  all LLM state on CUDA0, vision on CPU, and batch-invariant CUDA math.
- The reference image digest is
  `sha256:011a682412ffa20e58ed4c185d62e41bc1d66b2f35b1b1059561f93f89bbf4d8`.
  The installed image is labeled 1.8.0 and records a dirty build. Its
  `llama-server` SHA256 is
  `dc20438e545a174a75d035ade11f33a69b0e3efdd7cfdb3714b681a5776484f4`.
  Use the saved results from this image for routine candidate comparisons.
- For Bonsai-Inference development, P01 is the selected control. Use its
  stored text and Vision blocks for changes relative to the selected engine.
  The original Prism results continue to anchor comparisons with llama.cpp.
  [Selected Bonsai-Inference identity and evidence](../../data/research/bonsai-inference-20261201/selected-reference.json)
- For an engine-only comparison, lock weight and projector digests, tokenizer,
  rendered chat template, context, reasoning, and effective sampler settings.
  Compare effective tokenization on the frozen prompts. Report config,
  cache precision, speculation and offload differences. A converted or
  differently quantized checkpoint is a deployment comparison with those
  differences recorded, and its result cannot isolate the engine.
- Use the same host and driver, AC power and power profile, loopback transport,
  and a dedicated GPU with no concurrent model service. Record GPU utilization,
  temperature, SM and memory clocks, power, and global used VRAM at roughly
  one-second intervals on the reference host. Record idle and peak VRAM
  separately. The 11,600 MiB guard covers global GPU usage, including the desktop.

## Frozen requests and block order

The [v1 fixture](../../data/research/llm-engine-reference-v1/plan.json.gz)
contains complete payloads, scope labels, and retrieval oracles. Its
uncompressed SHA256 is
`c77cb2f0450befcfdd56520335917f198238f6e94475f195523bc03bcd93e199`.
Replay the same messages in case order in each block. Engine-specific API
field mapping may preserve request semantics when field names differ. Include
the exact payload and mapping in the evidence. Text streaming enables medium
reasoning, temperature 0, seed 4711, and final usage. Fresh chats are independent.

| Group | Input and output | Excluded requests per block | Measured requests per block |
| --- | --- | ---: | ---: |
| Decode | Short code and prose prompts, 192 completion tokens, cache off | 2 | 6 |
| Prefill 4K | About 4,096 input tokens, up to 384 completion tokens, cache off | 2 | 3 |
| Prefill 30K | About 30,400 input tokens, up to 384 completion tokens, cache off | 2 | 3 |
| Cache hit 4K | Three exact repeats after three independent primes, up to 384 completion tokens | 2 warmup pairs and 3 measured-case primes | 3 hits |
| Context qualification | About 16,000 and 31,400 input tokens, up to 384 completion tokens, cache off | — | Acceptance only, once per arm |

The phase labels select each group's primary metric. Keep the server warm
while disabling the prompt cache for the uncached groups. The long-text prompts
use seeded unique prefixes. Record zero cached tokens in uncached groups
when counters are available. An engine without these counters must provide
evidence that prompt caching was disabled for the uncached groups. Each
cache prime may match at most 5% of the prompt. The following
request must reuse at least 90%, verified through counters. A runtime without
verifiable hit counts has an unqualified cache track. Pad and size documents
once using the reference tokenizer and store the exact messages. The target
bands allow ±48 tokens including chat formatting. Record actual API input
counts, including chat formatting and cache hits, and check the same-model
tokenizer/template contract before attributing a speed difference to the engine.

Use a fresh server per block, wait for readiness and run the prescribed
warmups. The recorded reference has three sequential blocks of the same
engine. During candidate testing and optimization, run candidate blocks and
compare them with all three stored reference blocks on the same host. Keep
warmup, cache-prime, and startup observations in the raw evidence. The reported
medians exclude those rows. Startup time is a diagnostic from launch to healthy
on the existing host state.

A fresh reference is optional after candidate testing and optimization have
finished and the tested levers have plateaued. During earlier work, rerun it
only at the user's explicit request or after correcting a demonstrated error
in the reference identity, workload, or measurement. Preserve the previous
record and the correction. When an optional final comparison uses fresh
controls, collect at least four paired blocks with balanced A/B and B/A order
in the same hardware session.

## Measurement boundaries

The client timestamps complete SSE data events using a monotonic clock.
The engine uses its own clock for native phase timings. Differences are
computed within the same clock.

| Metric | Start | End | Calculation |
| --- | --- | --- | --- |
| Native prefill | Slot begins processing the prompt, after admission | Last prompt batch has supplied logits and the first generated token has been sampled | Newly processed prompt tokens divided by elapsed phase seconds |
| Native decode | First generated token has been sampled from the last prompt batch | Final accepted generation step has been timed by the server, including speculative verification | Accepted completion tokens **after the first** divided by elapsed phase seconds |
| Streaming TTFT | Immediately before the client opens the HTTP request | Receipt of the first complete SSE data event with a nonempty reasoning or content delta | End minus start |
| Time to first visible text | Same client start | Receipt of the first SSE event with a non-whitespace content delta | End minus start, or null if the case emits only reasoning |
| End-to-end latency | Same client start | Terminal SSE `[DONE]` received, after finish and usage | End minus start |
| Global peak VRAM | Start sampling before container launch | Stop sampling after all requests and qualification | Maximum of the sampled used MiB, with startup and idle observations retained |

For Prism llama.cpp, use the final stream's `prompt_n`, `prompt_ms`,
`predicted_n`, `predicted_ms` and `cache_n`. Prefill throughput is
`1000 * prompt_n / prompt_ms`. Decode throughput is
`1000 * (predicted_n - 1) / predicted_ms`. The decode denominator counts
elapsed time from first sample to the last generation timer update. With
MTP, updates can cover several accepted tokens in one verifier step.
Completion usage includes reasoning and may include boundary or stop tokens.
The numerator uses the engine's accepted generated tokens in that scope.
Rejected drafts and SSE frame counts do not contribute. The runner
cross-checks `prompt_n + cache_n = prompt_tokens` and
`predicted_n = completion_tokens` against final API usage. It retains the
raw phase counters alongside its calculations. Cache-hit prefill applies to
the remaining processed suffix. Report it separately from uncached prefill.
The timing boundaries are grounded in the pinned
[Prism server context](https://github.com/PrismML-Eng/llama.cpp/blob/f13265492743209a0fbedc2a2781af3f5f0eab13/tools/server/server-context.cpp)
and [slot counters](https://github.com/PrismML-Eng/llama.cpp/blob/f13265492743209a0fbedc2a2781af3f5f0eab13/tools/server/server-common.h#L345).

Map other engines' native timestamps and counters to the same boundaries
and state the timer scope. Report unknown phase metrics as null if the engine
cannot supply equivalent measurements. Streaming TTFT and end-to-end are
client measurements with transport and scheduling included. A separate
application-level throughput metric may divide completed output tokens by
end-to-end time, with its label stating that scope.

## Checks and reporting

- Require every fixed-budget decode request to reach 192 completion tokens
  with nonempty, non-repetitive reasoning. In this speed workload the length
  finish is expected. Prefill, cache and context prompts must finish normally
  and return the three planted codes in order, at roughly 8%, 50%, and 92% of
  the document. Save the original failures and their counts. Invalid
  warmup or prime checks invalidate the block.
- Run the existing nine API quality probes and two vision fixtures once per
  arm. Require a full tool round trip, including receipt of the actual tool
  result and verbatim reproduction of its verification code. The scoring
  code and text cases use the same test definitions for both arms. Run the
  separate [executable coding suite](bonsai-25-coding-20261130.md) when
  weights, decoding semantics, or a proposed deployment change warrant a
  coding-quality comparison.
- Report median, sample count and observed range per workload and per block.
  Keep all failed cases in the denominator of the success rate. For routine
  comparisons, compare the candidate's median of block medians with the
  stored reference's median of block medians and show the spread across
  blocks. Label the result as a stored-reference comparison. The phase metrics
  are native decode for the decode group and native prefill for each uncached
  prefill group.
  The client metrics are TTFT and end-to-end latency on every timed group,
  plus time to first visible text on the retrieval groups. Choose the
  primary metric and workload before running. Express throughput improvement
  as `(candidate - reference) / reference` and latency improvement as
  `(reference - candidate) / reference`. Use 3% improvement on the primary
  metric and at most 3% degradation on each other applicable metric as
  engineering thresholds. Treat changes within the observed block spread
  as inconclusive during tuning. A fresh paired comparison also requires a
  win in at least 75% of pairs and uses the median of paired improvements.
  A missing phase metric precludes a native-phase claim. Report quality,
  VRAM and failures independently.
- Retain the immutable image/engine identity and executable hash, effective
  launch settings, model and projector hashes, fixture and client hashes,
  exact requests, timestamped SSE frames, derived metrics, GPU samples,
  server logs, and quality artifacts with a SHA256 index. A compatibility
  comparison must also identify the candidate revision and runtime adapter.
  Use the top-level `evidence-index.json` for the overall completion status
  and artifact checksums. The nested `benchmark-index.json` files describe
  the initial identity capture.

## Running the reference

Run on the WSL2 GPU host with the pinned image and weights in the local
model cache. Use a fresh result directory.

```bash
python3 -B tests/run-llm-engine-reference.py \
    --plan data/research/llm-engine-reference-v1/plan.json.gz \
    --output results/llm-engine-reference-v1-llama-cpp-repro
```

For Bonsai 2.5, add `--model-generation 2.5 --image IMAGE_ID` and use the same
Blackwell image for both engines. Add `--experimental` to select its packaged
P01.1 executable. The runner checks the actual executable and PTQ1_0 weight
hash. For a fresh paired comparison, run one block at a time
(`--repetitions 1`) and alternate the engine order across pairs. Use the same
ordering for the companion `--vision-plan` blocks.

The [stream client](../../tests/llm_engine_reference.py) also replays one
block against an already-running compatible endpoint. The caller collects
the server identity, GPU telemetry and non-streaming qualification probes
when using this entry point. The current native timing adapter is for Prism
llama.cpp. The generic mode collects client timing and usage, leaving
non-equivalent native phase counters unknown.

```bash
python3 -B tests/llm_engine_reference.py \
    --base-url http://127.0.0.1:8080 \
    --plan data/research/llm-engine-reference-v1/plan.json.gz \
    --output results/llm-engine-reference-v1-candidate-block
```

The [batch tuning study](blackwell-batch-tuning-20261130.md) remains a
historical reference for its original non-streaming workloads. Use v1's
matched request timings for a v1 comparison.

## Stored Bonsai 2 reference, November 30, 2026

Three fresh LLM-only containers ran on the WSL2 RTX 5070 Ti Laptop GPU
with NVIDIA driver 617.14. All 45 timed requests passed. The table shows
pooled medians and observed ranges. Latencies are in seconds and native
rates are in tokens per second.

| Workload | Samples | Native prefill | Native decode | Streaming TTFT | First visible text | End-to-end |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Short decode | 18 | 95.4 [80.3–122.1] | 48.6 [41.6–61.3] | 0.226 [0.199–0.264] | 3.631 [3.022–4.354] | 4.167 [3.377–4.820] |
| Prefill, 4,114 input tokens | 9 | 683.1 [626.2–731.0] | 59.4 [58.5–65.7] | 6.028 [5.636–6.575] | 7.584 [7.239–8.177] | 8.003 [7.692–8.645] |
| Prefill, 30,414 input tokens | 9 | 569.3 [545.7–604.1] | 37.3 [32.9–38.7] | 53.450 [50.372–55.766] | 56.069 [53.538–59.188] | 56.756 [54.209–59.892] |
| Cache hit, 4,114 input tokens | 9 | Four-token suffix | 58.9 [50.7–65.2] | 0.192 [0.184–0.231] | 1.811 [1.697–2.090] | 2.269 [2.087–2.600] |

Only six short decode samples emitted visible text before their cap. All
nine timed cache hits reused 4,110 of 4,114 input tokens (99.90%). Global
VRAM peaked at 9,938 MiB with 1,595–1,641 MiB idle before the three blocks.
The recorded memory includes the desktop.

Use the [stored reference data](../../data/research/llm-engine-reference-v1/baseline-20261130.json)
for the exact block medians. These are the primary rates and cache-hit TTFT
from each block. Block spread is visible even on the same image.

| Block | Short decode, tokens/s | 4K prefill, tokens/s | 30K prefill, tokens/s | Cache-hit TTFT, s | Peak global VRAM, MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 51.23 | 682.65 | 569.31 | 0.223 | 9,929 |
| 2 | 42.88 | 643.74 | 556.45 | 0.191 | 9,938 |
| 3 | 46.20 | 692.61 | 585.10 | 0.188 | 9,812 |
| Median of block medians | 46.20 | 682.65 | 569.31 | 0.191 | — |

Both context qualifiers returned all three codes at 16,013 and 31,415
input tokens. The nine API and two vision checks passed. The standalone
tool round trip reproduced the verification code from the tool response.
This reference covers the single-slot warmed workload on this WSL2 host.

Raw evidence is in `results/llm-engine-reference-v1-llama-cpp-20261130/`.
The audit verified 301 files, 47 scored streams, three container identities,
the frozen payloads, and native phase calculations against the engine's
reported rates. The top-level `evidence-index.json` has SHA256
`b8e4eb6f70cd4b4f6e54bf4bb823e972c92f42fa1a99184f100b87304e6d2f81`.
