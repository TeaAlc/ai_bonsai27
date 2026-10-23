# Reference-image research and validation

## Intended capabilities

Bonsai Image 4B preserves the FLUX.2 Klein 4B architecture. The original Klein
supports up to four reference images, including object identity, scene
composition and style transfer. Prism's published Bonsai examples and reported
quality evaluations establish text-to-image performance; they do not establish
equivalent multi-reference quality after ternary compression.

References are not averaged. Each image is separately VAE-encoded, patchified
and normalized using the VAE batch-normalization statistics. Image tokens are
concatenated with the generated-image tokens at every denoising step; reference
coordinates use separate time indices 10, 20, 30 and 40. Only the generated
tokens are updated by the scheduler. The scheduler shift uses the generated
sequence length, excluding references.

For this distilled checkpoint, keep **four steps and guidance 1**. Generic
recommendations for 30–50 steps or high guidance concern other checkpoints.
There is no reference-strength setting required by this conditioning method.
Explicitly name each reference's role and important identity features in the
prompt. Multiple views of one subject and distinct objects in one scene are
different tasks; success on one does not establish the other.

For example, a role-based prompt can request the subject from image 1, the
background from image 2 and the illustration style from image 3. For distinct
objects, explicitly name the object, source number, placement and identifying
features. A reference is conditioning, not a guarantee of exact pixel copying.
The `n` generation parameter counts output images, not references. Passing a
filename or image number in a text-only prompt does not load image conditioning.
The public REST/MCP integration accepts at most two reference images; the four-input cases below are research only.

## Primary sources

- [BFL model overview](https://docs.bfl.ai/flux_2/flux2_overview): Klein capabilities and limits.
- [BFL sampling implementation](https://github.com/black-forest-labs/flux2/blob/main/src/flux2/sampling.py): reference coordinates, concatenation and scheduler.
- [BFL model configuration](https://github.com/black-forest-labs/flux2/blob/main/src/flux2/util.py): distilled four-step settings.
- [BFL prompting guide](https://github.com/black-forest-labs/skills/blob/master/skills/flux-image-best-practices/AGENTS.md): assign explicit roles to references.
- [Prism checkpoint](https://huggingface.co/prism-ml/bonsai-image-ternary-4B-gemlite-2bit): selected NVIDIA ternary model.
- [Prism demo](https://github.com/PrismML-Eng/Bonsai-Image-Demo): published text-to-image integration.
- [Prism whitepaper](https://github.com/PrismML-Eng/Bonsai-Image-Demo/blob/main/bonsai-image-4b-whitepaper.pdf): unchanged base architecture; reported DPG/HPS evaluations concern text-to-image.

## Expanded local protocol

The predeclared plan is `data/research/image/reference-matrix-plan-20261023.json`.
It covers one through four references at three difficulty levels, each with
two excluded warmups followed by seeds 42, 123 and 2026. Inputs are the same
four checksum-identified, clearly recognizable 512×512 objects from the initial
experiment. Easy cases request studio placement; medium cases transfer the
objects to a sunset scene; hard cases add reflections, material preservation,
spatial constraints and lettering. A final four-reference hard case tests
1024×1024 output. Timing includes reference encoding and component staging.

These measurements used an isolated research harness. The subsequent REST/MCP
integration enables up to two references; it does not expose four-input editing.
CUDA allocator peaks are reported separately from whole-process/device usage;
they do not prove a four-GB total VRAM limit for editing.

## Reference preprocessing correction

The expanded audit found a reproducible numerical mismatch in the isolated
reference harness. Its manual RGB conversion produced the same BF16 input
pixels as Diffusers, but a different batch stride: `(3, 1, 1536, 3)` instead of
`(786432, 1, 1536, 3)`. On this CUDA stack the two layouts select numerically
different VAE computations. Repeating either layout was deterministic; matching
the official stride restored exact reference-token agreement in the isolated
layout test. The maximum normalized-token difference before correction was
0.046875, with mean absolute difference about 0.0025.

The harness now uses the official `Flux2ImageProcessor` for normalization and
layout. This changes only experimental reference preparation, not the deployed
text-to-image runtime or frozen baseline. Reference time coordinates and
four-step denoising already matched the complete Klein pipeline bit-for-bit
when given identical tokens. All four VAE-only reconstructions retained their
objects, colors and distinctive markings. The correction must not be described
as a demonstrated solution to multi-object identity blending; the complete
warmed matrix was repeated after it.

## Corrected results (2026-10-23)

All **65/65 generations completed**, including 26 excluded warmups. All 39
measured outputs were visually reviewed. Each table time is the median of
three warmed requests with different seeds, including reference processing and
component staging. Quality describes prompt compliance, not an aesthetic score.

| References | Difficulty | Output | Median seconds | Warmed CUDA reserved GB | Process peak RSS GB | Visual result across three seeds |
|---:|---|---|---:|---:|---:|---|
| 1 | easy | 512×512 | 4.84 | 3.007 | 7.236 | Good: subject and defining markings preserved |
| 1 | medium | 512×512 | 4.99 | 3.007 | 7.236 | Good: subject and defining markings preserved |
| 1 | hard | 512×512 | 4.90 | 3.007 | 7.238 | Limited: recognizable concepts, but identity/detail/composition defects |
| 2 | easy | 512×512 | 6.47 | 3.007 | 7.238 | Limited: recognizable concepts, but identity/detail/composition defects |
| 2 | medium | 512×512 | 6.37 | 3.007 | 7.238 | Limited: recognizable concepts, but identity/detail/composition defects |
| 2 | hard | 512×512 | 6.46 | 3.007 | 7.238 | Limited: recognizable concepts, but identity/detail/composition defects |
| 3 | easy | 512×512 | 7.97 | 3.007 | 7.238 | Poor: repeated hybrids, missing identities or incorrect composition |
| 3 | medium | 512×512 | 8.15 | 3.007 | 7.238 | Poor: repeated hybrids, missing identities or incorrect composition |
| 3 | hard | 512×512 | 7.98 | 3.007 | 7.238 | Poor: repeated hybrids, missing identities or incorrect composition |
| 4 | easy | 512×512 | 10.19 | 3.179 | 7.238 | Limited: recognizable concepts, but identity/detail/composition defects |
| 4 | medium | 512×512 | 10.05 | 3.179 | 7.238 | Poor: repeated hybrids, missing identities or incorrect composition |
| 4 | hard | 512×512 | 9.91 | 3.179 | 7.238 | Poor: repeated hybrids, missing identities or incorrect composition |
| 4 | hard | 1024×1024 | 16.47 | 3.414 | 7.258 | Limited: recognizable concepts, but identity/detail/composition defects |

One reference preserved the robot and its markings in the easy/medium scenes;
the hard scene introduced anatomy, duplicate-object and lettering errors.
Two references were recognizable but lost markings or occasionally merged.
Three references repeatedly transferred legs, faces and markings between
objects. Four references sometimes produced four recognizable concepts in the
simple layout, but shared-scene prompts caused hybrids and duplicates. At
1024×1024, the four concepts became more readable, but all three seeds produced
a quadrant collage; two also attached teapot parts to the robot. This is not
faithful multi-object composition.

The preprocessing fix restores **bit-exact reference tokens and denoising**
against the complete Diffusers Klein implementation for one and four references.
It does not eliminate these repeated quality failures. No additional documented
configuration switch resolves them. There is no unquantized original-model
control, so these tests cannot attribute the failures specifically to ternary
compression or the compressed text encoder. The original single-seed conclusion
must not be generalized to all reference tasks.

Memory values are decimal GB. CUDA figures are **PyTorch allocator reservations**,
not complete process VRAM. The maximum across all calls, including warmups, was
3.431 GB. RSS is the cumulative process high-water mark,
not an independent RAM peak per configuration. Partial external device sampling
reached 5287 MiB (5.54 GB), including OS and unrelated use; this WSL setup does not
provide usable per-process driver memory attribution. Thus these editing tests
**do not establish compliance with a total application VRAM limit of 4 GB**.

These results concern four synthetic 512×512 object references, with three
seeds per prompt. They do not establish face identity, style-only conditioning,
multiple views of one subject or four 1024×1024 input images. Reference quality remains experimental; the text-to-image baseline is unchanged.
The subsequent public integration exposes at most two references through
REST `/v1/images/edits` and MCP.

## Reproducible evidence

- `tests/experiment-image-reference-matrix.py`: full warmed matrix.
- `tests/experiment-image-reference-conformance.py`: independent official preprocessing/denoising comparison and four VAE reconstructions.
- `data/research/image/reference-matrix-plan-20261023.json`: predeclared prompts, seeds and eight visual criteria.
- `data/research/image/reference-matrix-fixed-20261023.json`: corrected measurements, all 39 checksum-bound visual observations, container/image/script/model identities and memory limitations.
- `data/research/image/reference-layout-20261023.json`: numerical mismatch, correction, before/after conformance and reconstruction checksums.
- `data/research/image/reference-matrix-20261023.json`: retained pre-correction matrix, not the final benchmark.
- `data/research/image/reference-research-20261023.json`: primary-source provenance and findings.

Raw reports and rendered images are retained locally in
`outputs/image-reference-matrix-fixed-20261023/`; conformance evidence is in
`outputs/image-reference-matrix-20261023/conformance-fixed.json` and
`results/image-reference-conformance-fixed.log`. External telemetry and container
identity are retained in `results/image-reference-matrix-fixed-*`.

## Single improved-prompt follow-up (2026-10-23)

At the user's request, exactly one further four-reference image was generated
at 1024×1024, seed 42, four steps and guidance 1. No additional warmups or
benchmark samples were generated. The full prompt explicitly requests one
uninterrupted tabletop, a single left-to-right row, gaps, one camera perspective,
shared lighting and background, and object-specific markings and parts. It
explicitly excludes panels, collage, duplicates and additional objects.

Manual full-resolution inspection found a continuous table/lake scene rather
than a quadrant collage. However, an extra robot-headed teapot appears above
the row; the main teapot has a boot-shaped yellow-soled base, and the purple
boot has a handle. Exactly four separate, faithfully preserved objects were
not achieved. Thus the earlier quadrant instruction was a plausible prompt
confound for composition, while identity blending persists with the clearer
wording. This one sample does not establish a general improvement rate, and
scene/detail changes prevent attributing differences solely to layout wording.

The complete prompt, settings, checksum-bound observations and raw diagnostic
metadata are retained in
`data/research/image/reference-single-20261023.json`. The image is
`outputs/image-reference-single-20261023/result.png`; raw report and script are
retained beside it. Runtime timing is cold and is not a warmed benchmark.

### Reference-image policy

The product limit is **at most two reference images**, even though the underlying
Klein architecture can condition on four. Three/four-reference research runs are
historical experiments, not supported product configurations.

**Reference-image prompts must describe the desired result in very detailed
terms to obtain a good result.** Explicitly identify image 1/image 2 and each
image's role, the objects, colors and markings to retain, their placement and
relationship, and the shared scene, camera perspective and lighting. Detailed
prompts improve the chance of a good result; they do not guarantee identity
preservation or prevent objects from blending.

REST and MCP **accept one or two reference images** with the default
`host-cache-hidden` engine (also supported by `host-cache`). The frozen
`reference-v1` engine keeps its original text-only behavior. Status reports
`capabilities.reference_images.supported`, `max_images: 2` and prompt guidance.

Use `POST /v1/images/edits` with either:

- `multipart/form-data`: upload one `image` file or repeated `image[]` files,
  plus `prompt` and optional `size`, `output_format`, `n`, `steps`, `seed` and
  `response_format` fields.
- `application/json`: provide `images: [{"image_url": "data:image/png;base64,..."}]`
  with one or two entries and the same generation controls.

PNG, JPEG and WebP inputs are accepted, up to 10 MiB per image and 30 MiB per
request. Each input must have edges >=16 and at most 16,777,216 pixels. REST
applies EXIF orientation, composites transparency on white, and resizes inputs
within 512×512 with dimensions divisible by 16. Source order defines image 1
and image 2. Decoded references stay in request memory. Multipart uploads may
use temporary parser files, cleaned up after parsing; no reference files are
retained under models or outputs. Remote URLs, File API IDs and masks are
unsupported and rejected.

MCP `generate_image(reference_images=[...])` accepts one or two base64 image
data URLs and sends them to REST `/v1/images/edits`. Omit the list or pass an
empty list for text-to-image. More than two references are rejected before
CUDA inference. Editing and text-to-image share one serialized runtime and
the same PNG/JPEG/WebP output conversion, base64/URL responses and output policy.
`/v1/images/generations` remains text-only; use `/edits` for reference inputs.

Example (OpenAI-compatible multipart shape):

```bash
curl http://localhost:8080/v1/images/edits \
  -F 'model=bonsai-image-4b' \
  -F 'image[]=@reference-1.png' \
  -F 'image[]=@reference-2.png' \
  -F 'prompt=Place the robot from image 1 on the left and the teapot from image 2 on the right, separated on one wooden table. Preserve the robot blue eyes and cyan chest star exclusively on the robot, and the gold crescent exclusively on the turquoise teapot. Use one camera perspective, one continuous lake background and consistent sunset lighting.' \
  -F 'size=512x512' -F 'output_format=png'
```

The transport follows the [OpenAI image-edit API](https://developers.openai.com/api/reference/resources/images/methods/edit),
with the documented Bonsai limits and unsupported controls above. Quality
remains limited for multiple distinct identities; detailed prompts do not
eliminate feature transfer or blending.
