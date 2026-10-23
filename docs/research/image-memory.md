# Ternary Bonsai Image 4B: CUDA integration and memory experiments

[Research index](README.md) · [Current image API](../image-generation.md)

This report retains dated research and measurements. Earlier experiment settings
and API descriptions are historical; use the current guide for public behavior.

[Resolution/aspect-ratio screening](image-formats.md) adds 225 successful
renders across 22 new formats plus three controls, with 100 reviewed complex
images, per-shape warm timings and bounded CUDA memory. Fixed-seed compliance
did not increase monotonically with resolution; read the framing/artifact notes
alongside the scores.

The selected native host-cache engine and shared OpenAI-compatible REST/MCP
service are documented in [native image performance study](image-performance.md).
Warmed medians: 3.69 s at 512 square, 8.60 s at 1024 square; 3.01 GB reserved
CUDA peak warmed, 3.43 GB including cold preparation; about 7.25 GB process RAM.
All ten comparison images match the accepted native reference byte-for-byte.
The older tables below remain historical measurements.

Research started 2026-10-23, before implementation and model downloads.
This document separates upstream claims, implementation findings, hypotheses,
and measurements from this host. GB means 10^9 bytes; GiB means 2^30 bytes.
The acceptance target is **4,000,000,000 bytes peak**, including loading and
prompt encoding, with 512×512 required and 1024×1024 desirable. Allocated and
reserved CUDA peaks and sampled whole-device memory must be reported separately.

## Architecture and deployment choice

The [announcement](https://prismml.com/news/bonsai-image-4b) introduces binary
and ternary diffusion models. This project selects only the ternary CUDA pack:
[`prism-ml/bonsai-image-ternary-4B-gemlite-2bit`](https://huggingface.co/prism-ml/bonsai-image-ternary-4B-gemlite-2bit).
It is a FLUX.2 Klein diffusion transformer, not an autoregressive GGUF language
model. The published CUDA implementation uses PyTorch, Diffusers, GemLite,
HQQ and Triton. The existing pinned llama-server cannot load that pack or run
its diffusion scheduler/VAE. An independent MCP image service in the same
container is therefore the integration path. LLM-only, image-only and combined
operation must be explicit; image offloading must never change LLM placement.

The model is ternary although its CUDA storage uses two-bit slots. Replacing it
with binary weights or ordinary INT2 quantization is not equivalent. Preserve
the original pack, scales, supporting higher-precision weights and licenses.
The CUDA packed transformer file is 1,540,457,482 bytes, substantially larger
than the 1.21 GB representation quoted in the announcement. The native HQQ
encoder is 2,822,340,711 bytes; the VAE is 168,120,878 bytes. Disk size does not
include activations, workspaces, allocator reservations or the CUDA context.

## Pinned inputs and source inspection

- Model revision: `bf047aa80569f193d2c4960033af6ba2629988fa`.
- [Official image-studio CUDA source](https://github.com/PrismML-Eng/image-studio/tree/31b02171634c16b5da0eec6aea075e7489d5fb39/backend_gpu),
  revision `31b02171634c16b5da0eec6aea075e7489d5fb39`.
- [Official demo](https://github.com/PrismML-Eng/Bonsai-Image-Demo) selects
  GemLite on Linux; MLX is the Apple implementation and cannot be used as the
  CUDA backend here.

Important discrepancy: the model card describes text-encoder offload and tiled
VAE decode, but the inspected image-studio source keeps all components resident
and explicitly discards `tiled_vae`. Its default backend is binary. The project
must select ternary explicitly and establish a clearly named all-resident,
untiled baseline before introducing optimizations. The model card's quickstart
also mentions a `build_pipeline` helper absent from this source revision.
Do not assume examples match executable code.

The loader initially constructs a dense randomly initialized transformer.
Use meta construction and checkpoint assignment to avoid a large transient
system-RAM allocation; this changes loading only, not inference or weights.
GemLite's custom tensors and scalar device metadata require care when moving
modules: generic Diffusers offload hooks are not automatically compatible.

## Generation defaults

Use one RGB image, 512×512, four FlowMatch Euler steps, guidance 1.0, seed 42,
and the upstream empirical resolution-dependent schedule. Dimensions must be
multiples of 32. The distilled model does not need negative prompts or a second
CFG pass. More steps are not automatically higher quality. Native quality
evaluation should include 1024×1024, where the base model was designed to work.
Keep settings configurable through `BONSAI_IMAGE_` variables and record actual
settings with every generated image and benchmark.

## Optimization candidates, in order

The [official whitepaper](https://github.com/PrismML-Eng/Bonsai-Image-Demo/blob/main/bonsai-image-4b-whitepaper.pdf),
section 4.4/Table 5, reports a 6.8 GiB ternary 1024-square peak on RTX 3080.
Its smaller Apple figures in Appendix C are time-averaged active memory,
not CUDA peaks. The paper also describes encoder eviction, tiled decode and
Apple-specific fused kernels; these cannot establish a 4 GB CUDA result.
The full paper was inspected locally before the first generation.

1. **Stage residency**: encode once, release/offload encoder, denoise, then
   decode. Do not keep the 2.8 GB encoder beside the DiT during denoising.
   Native HQQ/GemLite kernels require CUDA, so CPU encoding cannot simply be
   enabled on that quantized encoder. CPU native BF16 would need different,
   larger weights and can exceed this host's RAM budget.
2. **VAE tiling**: actually call Diffusers' VAE tiling API. Decode activations
   grow strongly with resolution. Compare full and tiled images for seams and
   colour changes. Tiling/slicing are distinct: slicing helps batches, not a
   single image. CPU VAE decode is a further explicit time/memory tradeoff.
3. **Small text encoder**: Qwen3-0.6B plus AiArtLab's trained adapter, keeping
   the ternary transformer. See compatibility details below. Stage its weights
   separately from denoising; a smaller model alone does not bound VAE memory.
4. **Memory-efficient attention**: verify the actual SDPA processor and CUDA
   kernel. Avoid materializing quadratic attention. Do not combine attention
   slicing with an already efficient SDPA path without measurements.
5. **Small decoder**: Black Forest Labs'
   [FLUX.2-small-decoder](https://huggingface.co/black-forest-labs/FLUX.2-small-decoder)
   reduces decoder channels and supports Klein. This changes the decoder and
   requires a separate image-quality comparison. It is a candidate if tiling
   and stage residency are insufficient, not a substitute for the baseline.
6. **Block offload / allocator tuning**: move DiT blocks only if necessary.
   GemLite device fields and packed tensors need explicit handling. CUDA
   allocator settings can reduce fragmentation but cannot eliminate live
   tensors. Compilation and autotuning can themselves increase cold peaks;
   record cold and warm execution separately.

The [Diffusers memory guide](https://huggingface.co/docs/diffusers/optimization/memory)
documents component/group offload and VAE tiling. Those mechanisms must be
validated against this custom quantized implementation, not assumed to work.

## Smaller encoder feasibility and quality risks

The requested [MFLUX implementation](https://github.com/mflux-community/mflux/blob/main/src/mflux/models/flux2/README.md#small-text-encoder-experimental)
uses `Qwen/Qwen3-0.6B` plus
[`AiArtLab/qwen3-0.6b-4b-adapter`](https://huggingface.co/AiArtLab/qwen3-0.6b-4b-adapter).
The adapter has about 220M parameters and stays FP32 (about 0.88 GB).
It maps concatenated hidden layers 2/9/14/18/23/27 (6144 features) to Klein's
7680-feature conditioning, normally supplied by native layers 9/18/27.
This is architectural compatibility with the ternary model, not proof of
equivalent image quality. Keep its 256-token limit explicit; native supports
512. Retain FP32 adapter arithmetic unless separately validated.

The author reports identity/detail drift and the MFLUX implementation reports
style changes for tag prompts. Test natural scenes, exact counts/spatial
relations, signage, identity details and illustration style with identical
prompts/seeds. Compare to the native encoder; check dimensions, readable PNGs,
finite outputs, nonconstant pixels and manually inspect generated images.
Do not represent structural PNG checks as semantic quality certification.

The MFLUX RAM measurements are Apple unified-memory measurements and cannot
establish a CUDA VRAM result. A smaller encoder may run on CPU while the DiT
runs on CUDA; record system RAM and the extra encoding time in that case.

## Original measurement protocol (historical)

First complete three 512×512 and three 1024×1024 generations using native HQQ
encoding, all components resident, no VAE tiling, four steps and guidance 1.0.
Keep the LLM disabled and record image identity, model/source hashes, seeds,
prompts, request/response evidence, PNG checksums, UTC timestamps, wall time,
CUDA allocated/reserved peaks and sampled NVIDIA memory. First generation
includes compilation; subsequent generations are warm. Startup peak is separate
and must be included in acceptance. A failed/OOM generation is a failed attempt,
not a completed sample. Preserve baseline evidence before optimization.

Repeat the same six requests after each meaningful optimization. A 12 GB GPU
with allocator peaks under 4 GB is useful evidence but does not prove operation
on a physical 4 GB GPU: driver/context, non-PyTorch allocations and external
desktop consumers must be distinguished. WSL's reported process memory can be
unavailable; do not invent process-level counters from whole-device samples.

## Host preflight

2026-10-23: actual bundled libcuda probe compiled and called the WSL driver;
CUDA device 0 reported capability **12.0**. NVIDIA-SMI identified RTX 5070 Ti
Laptop GPU, 12,227 MiB total, driver 615.78.02 / Windows KMD 617.14. Initial
whole-device use was 1,817 MiB with desktop activity, no visible compute
processes. System RAM is approximately 15.3 GiB. These are preflight readings,
not generation measurements. No image-model weights were downloaded before
the successful actual CUDA probe.

## Current warmed timing and complex quality comparison

This comparison supersedes the original mixed cold/warm timing summaries below.
The original first 512-square request compiled shared encoder/DiT kernels; the
following first 1024-square request could reuse them and compile only new shape
kernels. Those sequential first requests were not comparable independent cold
starts. No cold request is included in the new timing or warmed-memory table.

`tests/run-image-benchmarks.sh` ran four fresh, isolated image-only containers
from the exact same image
`35b5fb7f07dbc317692b1fcfc4f9d04da23b059c19a44dfff7f17e151e96126e`.
Protocol 2, enforced by `tests/audit-image.py --require-warm`, records **two full
excluded warmup generations per variant and resolution**, followed by three
measured requests at that resolution. The four complex 512-square quality
requests also run after the 512 warmup. There were 56 successful generations:
16 excluded warmups, 24 timed requests and 16 quality images. Four CPU threads,
four diffusion steps, guidance 1.0 and the same prompts/seeds were used across
variants. The LLM stayed disabled. Kernel/allocator/file caches are warmed;
per-request component unloading/reloading in staged profiles remains inside
the request cost. Request timing stops before local evidence-file writes.

Timing requests deliberately retain the original three simple prompts for
comparability; quality uses a separate shared, more difficult prompt set.
The two real tokenizers verified the complete complex prompts at 134, 145,
142 and 151 tokens including the template, within both 512/256 token caps.
No small-encoder truncation confounds this comparison.

### Warmed results

Times are **medians of three** measured MCP round trips. Memory is the maximum
CUDA allocated-byte counter over those same three requests, in decimal GB.
Startup and excluded warmup peaks remain in raw evidence, not this table.

| Variant | 512 time s | 512 allocated GB | 1024 time s | 1024 allocated GB | Complex 512 quality |
| --- | ---: | ---: | ---: | ---: | --- |
| Baseline / native / all resident | 2.07 | 5.25 | 6.69 | 7.16 | 33/40; reference, count/text/pet errors |
| Staged native / full VAE | 8.26 | 3.12 | 12.94 | 3.12 | 33/40; byte-identical to reference |
| Staged native / tiled VAE | 8.17 | 3.12 | 13.31 | 3.12 | 33/40; same content, colour/contrast shift |
| Staged small CPU encoder / full VAE | 3.48 | 1.76 | 8.13 | 2.74 | 27/40; more shape/count/placement errors |

| Variant | 512 measured range s | 1024 measured range s | 512 reserved peak GB | 1024 reserved peak GB |
| --- | ---: | ---: | ---: | ---: |
| Baseline / native / all resident | 1.882–2.088 | 6.672–6.943 | 5.455 | 8.691 |
| Staged native / full VAE | 8.212–8.348 | 12.719–13.413 | 3.173 | 3.173 |
| Staged native / tiled VAE | 7.942–8.255 | 13.055–13.625 | 3.175 | 3.175 |
| Staged small CPU encoder / full VAE | 3.404–3.488 | 8.050–8.327 | 1.906 | 2.892 |

The staged native peak is now 3.121 GB allocated at **both** resolutions;
there is no misleading cold-512/warm-1024 difference. The native text-encoder
phase sets this maximum. Native tiled and full-VAE timing differences are small
relative to this three-sample experiment and do not demonstrate a useful tiled
speedup. The small encoder's warmed 512 peak is 1.758 GB, unlike the earlier
2.023 GB first-compilation peak; its 1024 peak is 2.738 GB.

### Complex prompt compliance at 512 square

The exact prompts, seeds and predeclared rubrics are in
[`tests/image-cases.json`](../../tests/image-cases.json). Each of four prompts has ten
binary, visible requirements. Codex inspected every saved original image and
used nearest-neighbour pixel inspection crops for ambiguous lettering/food
features. A failed or unclear requirement receives zero points. This is one
observer, four hand-selected scenes and one seed each: **not a blinded,
standardized, aesthetic or statistical model ranking**. Some criteria are
compound/dependent (for example the presence and placement of the required dog).

| Complex case | Baseline | Native full VAE | Native tiled VAE | Small CPU encoder |
| --- | ---: | ---: | ---: | ---: |
| Five objects, colour/shape and front/back/left/right bindings | 10/10 | 10/10 | 10/10 | 7/10 |
| Two people, clothes, held objects, pet and placement | 8/10 | 8/10 | 8/10 | 9/10 |
| Exact shop lettering, star count, bicycle/cat placement | 7/10 | 7/10 | 7/10 | 6/10 |
| Scoped food counts, assigned plates and utensil/napkin placement | 8/10 | 8/10 | 8/10 | 5/10 |
| **Total confirmed** | **33/40** | **33/40** | **33/40** | **27/40** |

Native/baseline examples: the shop has two stars rather than three, and its title
has malformed/duplicated lettering. The white pet reads as a cat rather than the
requested dog. A kiwi/strawberry hybrid does not satisfy the third whole
strawberry; the napkin is below the central gap rather than the white plate.
These are inherited model errors: **all ten comparable native full-VAE PNGs
(six timing images and four complex images) are byte-identical to baseline**.
Tiling keeps the same scene errors but visibly increases saturation/contrast.

Small-encoder examples: the yellow cone becomes an open tube/cup and the purple
cylinder moves behind the wrong object. The explicitly closed umbrella is open.
The food scene adds a blue plate, shows five strawberries instead of three and
misplaces the knife and napkin. The cat appears behind the shop window instead
of in the bicycle basket. The tiny OPEN label is the one unclear check and is
not counted as confirmed. Conversely, this encoder improves the dog identity
and the large MOON BOOKS title in these particular seeds. The result supports
keeping it optional; it does not establish that it is worse on every prompt.

All individual verdicts and observations are bound to PNG SHA256 identities in
`quality-review.json` within each run. The four strict warm/quality audits pass.
Evidence and a labelled 4x4 comparison sheet: `results/image-warm-quality-20261023/`
(`quality-grid.png`). Retained metrics and all observations:
[`data/research/image/warmed-comparison-20261023.json`](../../data/research/image/warmed-comparison-20261023.json).
CUDA reserved memory, driver/context memory and whole-device samples remain
separate quantities; a physical 4 GB GPU has not been tested.

## Historical original experiments: mixed cold/warm diagnostics

The following original results are retained as history. Their first samples
include compilation and must not be used as warmed comparison medians or as
independent cold starts at each resolution.

### Baseline completed before optimization

All six MCP requests passed on 2026-10-23. Image identity:
`0e1cb718ca73f011d87bb99c33c25fdd7b3a649eb7b3470986f0585d8880e3e9`.
Evidence: `results/image-baseline-20261023/` and
`results/image-baseline-build.json`. Native HQQ encoder, 512 conditioning tokens,
all components resident, full VAE decode; no LLM loaded.

| Output | Request wall seconds | CUDA allocated peak GB | CUDA reserved peak GB | Sampled whole GPU MiB |
| --- | ---: | ---: | ---: | ---: |
| 512×512 / seed 42 | 44.513 | 5.248 | 5.455 | 7273 |
| 512×512 / seed 43 | 1.999 | 5.248 | 5.455 | 7273 |
| 512×512 / seed 44 | 2.085 | 5.248 | 5.455 | 7273 |
| 1024×1024 / seed 42 | 21.244 | 7.164 | 8.691 | 10359 |
| 1024×1024 / seed 43 | 6.473 | 7.164 | 8.691 | 10359 |
| 1024×1024 / seed 44 | 6.815 | 7.164 | 8.691 | 10363 |

Loading alone peaked at 4.590 GB allocated / 4.620 GB reserved and took 9.041 s
inside the runtime constructor (excluding Python imports/download verification).
The first request at each resolution includes new kernel compilation. Whole-GPU
samples include the desktop and driver and are not process-only counters.
The baseline does not meet 4 GB at either resolution.

Manual inspection of all six images: fox scenes and geometric objects follow
colour/order instructions at both resolutions. Watercolor style and BONSAI text
are present. The 1024-square watercolor contains an extra second tree/pot,
showing that the baseline itself does not perfectly follow singular-object
instructions. Structural checks alone do not catch this semantic limitation.

### First optimization: staged native encoder with tiled VAE

All six requests passed. Evidence: `results/image-staged-native-20261023/`;
image `b9ce8af9247716a3a64f54b1b05b043dff4fe94d8175ff53bdf060165c90251f`.
The encoder and transformer are released before loading the next GPU component.
This experiment used overlapping 256-pixel VAE tiles, no allocator cap, and the
native 512-token HQQ conditioning.

| Output | Request seconds | Allocated peak GB | Reserved peak GB | Whole GPU MiB |
| --- | ---: | ---: | ---: | ---: |
| 512-1 | 53.661 | 3.141 | 3.431 | 5339 |
| 512-2 | 9.002 | 3.121 | 3.175 | 5099 |
| 512-3 | 8.035 | 3.121 | 3.175 | 5099 |
| 1024-1 | 27.689 | 3.121 | 3.175 | 5100 |
| 1024-2 | 12.671 | 3.121 | 3.175 | 5100 |
| 1024-3 | 12.377 | 3.121 | 3.175 | 5100 |

All twelve baseline/optimized images were inspected. Composition and text are
preserved, including the baseline extra-tree error, but tiling changes colour
and contrast. Pixel PSNR against the baseline is 25.67–33.32 dB across six
images (`results/image-native-comparison.json`). No obvious tile seams were
seen; this is not bit-equivalent rendering. Because the DiT is already evicted
before decode, full VAE decode is being tested next as a quality-preserving
alternative.

### Preferred optimization: staged native encoder, full VAE, 3500 MB allocator cap

All six requests passed with the original encoder and full VAE decode.
**Every PNG is byte-for-byte identical to its unoptimized baseline image.**
This removes the colour/contrast changes introduced by tiling. Evidence:
`results/image-native-full-20261023/`, `results/image-native-full-comparison.json`,
`results/image-capped-build.json`; image
`3ae3fd331e01cdfc086242bcdfbd926ebb887ce1ddba7e082bc009e35d88c6ea`.

| Output | Request seconds | Allocated peak GB | Reserved peak GB | Process peak RAM GB | Whole GPU MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| 512-1 | 52.630 | 3.141 | 3.431 | 3.559 | 5507 |
| 512-2 | 7.886 | 3.121 | 3.173 | 4.228 | 5219 |
| 512-3 | 7.803 | 3.121 | 3.173 | 4.273 | 5219 |
| 1024-1 | 27.109 | 3.121 | 3.173 | 4.295 | 5219 |
| 1024-2 | 12.675 | 3.121 | 3.173 | 4.295 | 5219 |
| 1024-3 | 12.697 | 3.121 | 3.173 | 4.295 | 5219 |

The CUDA allocator was explicitly limited to 3,500,000,000 bytes for the entire
process, including first-shape compilation. The first 512-square sample peaked
at 3.431 GB reserved; subsequent samples at 3.173 GB. The encode phase sets
the overall allocation peak; releasing the DiT before full VAE decode is enough
at both requested resolutions. Tiling and encoder replacement are unnecessary
for this measured CUDA allocator target. The default therefore uses staged
native conditioning and full decode, with optional tiling retained for larger
images or different devices. CPU threads were limited to four.

Peak process RSS is a process-lifetime high-water mark, not additional memory
allocated only for that image. Whole-GPU memory includes the Windows desktop.
Its first pre-generation sample was 2143 MiB; device memory deltas are only
estimates of incremental workload usage, not isolated process accounting.
Operation on a physical 4 GB GPU has not been tested.

### Optional small CPU encoder: Qwen3-0.6B plus FP32 adapter

All six requests passed with full VAE decode and the same 3500 MB CUDA cap.
Evidence: `results/image-small-20261023/` and `results/image-small-comparison.json`;
same built image as the capped native experiment. Qwen revision
`c1899de289a04d12100db370d81485cdf75e47ca`, adapter revision
`26a3064438fb32f5d51b482cfb1f7fa642ff0b0d`. The adapter runs in FP32 on CPU.
The author's five attention-sink template tokens are removed **after** constructing
text position IDs, preserving the remaining token positions. The input cap is
256, rather than the native encoder's 512. Four CPU threads were used.

| Output | Request seconds | Allocated peak GB | Reserved peak GB | Process peak RAM GB | Whole GPU MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| 512-1 | 41.859 | 2.023 | 2.171 | 4.482 | 4262 |
| 512-2 | 3.793 | 1.758 | 1.906 | 5.973 | 4012 |
| 512-3 | 3.406 | 1.758 | 1.906 | 5.975 | 4012 |
| 1024-1 | 22.985 | 2.738 | 2.892 | 5.975 | 5008 |
| 1024-2 | 8.011 | 2.738 | 2.892 | 5.978 | 4962 |
| 1024-3 | 8.293 | 2.738 | 2.892 | 5.978 | 4962 |

Manual review of all six small-encoder images: the fox and snowy scene remain
recognizable, but pose/composition change; the coloured objects retain correct
count and left-to-right order at both resolutions. Watercolor style and BONSAI
lettering remain, but the 512-square sign is partly hidden behind the pot. At
1024 square the blue pot is empty and the tree is in a second brown container,
a stronger spatial/detail failure. These are useful images, not quality
equivalence to native conditioning. Pixel comparisons are retained but PSNR
is not a semantic score for changed conditioning. The smaller encoder saves
VRAM and warm latency while increasing resident CPU RAM; it remains optional.

## Final integration validation

The final runtime build used for integration QA is
`edaa89a3f66892ae174894f24a1e2cd3a7aeb696d3b3124012b40ef0749e2310`
(`results/image-validation-build.json`). The complete offline regression suite
passed, including image settings, mode/port forwarding, actual process-group
cancellation, checksum failure preservation, driver-before-download ordering,
foreign-lock preservation and download-worker signal forwarding.

Real packaged-backend dependency checks passed. Image-only and combined modes
were also started without driver injection: both failed before downloads and
left the mounted cache empty. No host driver installation was performed.

The full fresh LLM QA suite passed: chat, long context, CPU BF16 vision, coding
in the existing restricted Python container, MTP evidence and the related 8k
context check. Identified evidence and passing audit are in
`results/runs/20261023T063153Z-79104/`; the 16k test window is a QA setting, not
a change to the 32,000-token runtime default.

### Combined operation on this host

The same final runtime completed six additional image generations with both
services resident. To fit this 12 GB GPU, this separate combined smoke test used
**512 LLM context tokens**, the **small CPU image encoder**, full VAE decode and
the 3500 MB image allocator cap. The LLM API answered correctly before and after
the series. Process evidence retains all-CUDA0 language-model/MTP/cache flags
and CPU BF16 vision. Evidence: `results/image-combined-20261023/`, including raw
LLM responses, `/props`, process arguments and both-service logs.

Whole-device use peaked at 11705 MiB during this combined test, including desktop, LLM and image runtime.
This is not a claim that combined 32,000-token LLM operation fits on this GPU.
Combined operation needs sufficient memory for both working sets; image-only
mode is the isolated development path. The default LLM context and placement
remain unchanged.

`tests/audit-image.py` successfully audited all five six-image experiments,
checking bound files, image/container identity, MCP requests and raw image
responses, PNG dimensions/checksums, measured settings, CUDA peaks and configured
allocator limits. Auditing saved evidence does not substitute for a fresh run or
semantic quality review.
