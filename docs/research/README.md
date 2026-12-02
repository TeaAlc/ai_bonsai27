# Research and decision index

[User guide](../../README.md) · [Architecture](../architecture.md) ·
[Configuration](../configuration.md) · [Validation](../validation.md)

## Current implementation decisions

| Decision | Rationale and evidence |
| --- | --- |
| Separate image runtime and shared REST gateway | The ternary FLUX.2 model is not a second llama-server GGUF model. REST owns image CUDA; MCP calls REST. See [architecture](../architecture.md) |
| Native encoder, `host-cache-hidden`, full VAE | Retain the accepted images while reducing staged memory and repeated setup. See [native performance study](image-performance.md) |
| Four image steps, guidance 1.0 | Distilled model defaults; other settings are documented in [configuration](../configuration.md#image-service-variables) |
| Public maximum of two references | Product quality limit, not the model's architectural maximum. Detailed source-specific prompts are required; feature mixing can remain. See [reference study](../image-references.md) |
| Bonsai 2.5 MTP on CUDA0, BF16 vision projector on CPU | Both Blackwell engines use the same PTQ1_0 model. See [current model and runtime](model-and-runtime.md#current-bonsai-25-deployment). |

Use [image generation](../image-generation.md) for current API behavior and
recommended resolutions. Research reports preserve dated experiments and may
describe earlier implementations; they are not the configuration reference.
Allocator measurements do not prove total process/device VRAM or operation on a
physical 4 GB card. Combined LLM/image memory is not image-only memory.

## Image studies

| Report | Scope |
| --- | --- |
| [CUDA integration and memory](image-memory.md) | Primary sources, pinned artifacts, encoder feasibility, original diagnostics and warmed quality comparison |
| [Native engine and API acceptance](image-performance.md) | Accepted baseline, cache experiments, memory accounting and shared REST/MCP acceptance |
| [Resolutions and aspect ratios](image-formats.md) | Warmed format tests, checksum-bound visual review, seed follow-ups and output-codec validation |
| [Reference-image study](../image-references.md) | Official conditioning, BF16 tensor-layout correction, 1–4 reference research and public 1–2 reference integration |

The research retains measured observations, rejected approaches and limitations.
Cold compilation diagnostics remain separate from warmed timings. Visual scores
measure declared prompt compliance, not aesthetic quality or statistical model
rankings. Raw local images/reports live in ignored `outputs/` and `results/`;
retained metadata under `data/research/` binds evidence to checksums and identities.

## LLM studies and historical measurements

- [Bonsai 2.5 engine benchmark](bonsai-25-engine-benchmark-20261202.md) compares warmed text and Vision inference on standard llama-server and experimental P01.1.
- [Training-free reasoning efficiency](reasoning-efficiency.md): DeepConf and related research, opt-in request policies, a bounded paired mini suite and new measurements.
- [Strategic reasoning with retained paths](strategic-reasoning.md): Astra-reviewed proposal for calibrated early exits and optional targeted search; not implemented or measured.
- [Adaptive API prototype](strategic-reasoning-prototype.md): executable checked early answers, experimental routing, charged replay and MTP confidence coverage; separate from the proposed stateful search.
- [MTP confidence prerequisite](mtp-confidence-gap.md): optional pinned backend patch, actual CUDA coverage/alignment controls, and passive confidence windows; no active pruning.
- [Stratified reasoning suite](reasoning-suite.md): 60 measured tasks, three difficulty tiers and six coding tasks per tier, with a hard 20-minute ceiling.
- [Main research index](../../RECHERCHE.md): current LLM decisions and dated evidence.
- [Model and runtime](model-and-runtime.md): pins and deployment constraints.
- [October 2 performance/integration](20261002-performance-and-integration.md).
- [Long-context and PQ2 measurements](../history/llm-measurements-20261003.md).
- [Recorded container validation](../history/container-validation.md).
- [Earlier image baselines](../history/image-baselines.md).

## Maintaining this documentation

Update current instructions in the user/build/configuration guides. Append or
correct dated evidence in the relevant research report, preserving provenance
and clearly identifying corrections. Keep research reports here rather than adding root compatibility files.
Regenerate the documentation reader with
`node tools/build-docs.mjs` after changes.
