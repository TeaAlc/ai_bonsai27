# Bonsai Image resolution and aspect-ratio screening

[Research index](README.md) · [Current image API](../image-generation.md)

This report retains dated research and measurements. Earlier experiment settings
and API descriptions are historical; use the current guide for public behavior.

## Scope and evidence

This is a local follow-up to the proposed 256–1024-pixel preset table, using the
accepted native ternary engine. The fixed plan is
`data/research/image/format-plan-20261023.json`.

The [official PrismML demo](https://github.com/PrismML-Eng/Bonsai-Image-Demo#generatesh--one-shot-no-server)
explicitly lists 576×384, 384×576, 704×352 and 352×704 as fast rectangular sizes.
Those four are excluded from this follow-up as requested. Documentation of an
example proves it is an intended format, not a comparative local quality score.
The [CUDA model card](https://huggingface.co/prism-ml/bonsai-image-ternary-4B-gemlite-2bit#best-practices)
identifies 1024 square as the native target, 512 square as a preview size and
multiples of 32 as supported. General divisibility support is not per-format
quality verification.

Twenty-two remaining presets are new screening cases. Three existing local
sizes (256, 512 and 1024 square) are refreshed controls; in particular, earlier
256-square SDK checks were technical checks with simple prompts rather than a
complex-scene quality assessment. No new inference result is claimed for the
four excluded official-demo formats.

## Fixed protocol

- Runtime: `host-cache-hidden`, staged native HQQ encoder, full BF16 VAE,
  four steps, guidance 1.0, 512 conditioning tokens, 3500 MB CUDA allocator cap.
- Image-only service: no loaded LLM. Record container/image identity, deployed
  source snapshot and initial status before the first generation.
- For every exact width/height pair, two successful, excluded warmups precede
  three timing requests and four separate quality requests: 9 images per shape,
  225 images over 25 shapes. A warmup at the same width but a different height
  does not count.
- Timing prompts/seeds are the existing fox, three-object and bonsai cases,
  seeds 42/43/44. Quality prompts are the unchanged four complex cases in
  `tests/image-cases.json`, seeds 101–104: five-object spatial relations,
  person/clothing/object binding, bookshop text/counts and scoped breakfast
  counts/placements.
- Validate decoded PNG dimensions/checksums and the actual metadata. Save raw
  requests/responses and PNGs under `outputs/image-formats-20261023/`; benchmark
  timing ends before local evidence writes. Poll whole-device NVIDIA telemetry
  separately every 0.5 seconds.
- The reported request median/range uses only the three timing requests. Per-
  shape memory maxima include all nine renders, including warmups. Process RSS
  is not whole-container/private/Windows memory; allocated/reserved CUDA counters
  do not fully include driver/context allocations. Whole-device counters include
  other applications and cannot be attributed entirely to this service.
- Inspect every quality image at its actual aspect ratio. The same 40 visible
  criteria apply at every shape; fail and unclear receive zero points. This is
  fixed-seed prompt compliance, not an aesthetic score, a blinded review or a
  statistical guarantee. Distinguish model/prompt failures from technical errors.

## Results

All **225/225 generations succeeded**: 22 new formats plus three controls.
All 100 complex quality images were visually inspected. The identified evidence
and bound quality audit passed. The run used image
`61d3c0a96fe6fcc0ad087c3a6cb672d6ce192da288dc0443ffe5d5a5298559d6`
on the RTX 5070 Ti Laptop GPU under WSL2, from **10:23:18 to 10:42:11 UTC on
2026-10-23**. The 512-square quality images matched the earlier reviewed native
reference byte-for-byte; its 33/40 rubric was carried forward. All other shapes
received a new review at their actual dimensions.

| Size | Role | Warm median s (min–max) | Allocated / reserved CUDA GB | Max sampled RSS GB | Prompt checks |
| --- | --- | --- | --- | --- | --- |
| 256 × 256 | control | 2.65 (2.59–2.69) | 2.984 / 3.007 | 7.258 | 30/40 |
| 384 × 384 | new | 3.02 (3.02–3.03) | 2.984 / 3.007 | 7.260 | 35/40 |
| 512 × 512 | control | 3.54 (3.46–3.61) | 2.984 / 3.007 | 7.261 | 33/40 |
| 640 × 640 | new | 4.51 (4.18–4.58) | 2.984 / 3.007 | 7.267 | 35/40 |
| 768 × 768 | new | 5.54 (5.49–5.80) | 2.984 / 3.007 | 7.273 | 35/40 |
| 896 × 896 | new | 6.86 (6.71–6.97) | 2.984 / 3.035 | 7.281 | 34/40 |
| 1024 × 1024 | control | 8.49 (8.16–8.64) | 2.984 / 3.007 | 7.306 | 33/40 |
| 512 × 384 | new | 3.33 (3.22–3.41) | 2.984 / 3.007 | 7.306 | 34/40 |
| 768 × 576 | new | 4.64 (4.49–4.68) | 2.984 / 3.007 | 7.306 | 32/40; 1 unclear |
| 1024 × 768 | new | 6.74 (6.44–6.76) | 2.984 / 3.007 | 7.306 | 33/40 |
| 384 × 512 | new | 3.29 (3.20–3.41) | 2.984 / 3.007 | 7.306 | 36/40 |
| 576 × 768 | new | 4.78 (4.57–4.81) | 2.984 / 3.007 | 7.306 | 32/40; 1 unclear |
| 768 × 1024 | new | 6.61 (6.24–6.86) | 2.984 / 3.007 | 7.307 | 33/40 |
| 768 × 512 | new | 4.43 (4.38–4.51) | 2.984 / 3.007 | 7.307 | 32/40 |
| 960 × 640 | new | 5.67 (5.48–5.76) | 2.984 / 3.007 | 7.307 | 32/40 |
| 512 × 768 | new | 4.22 (4.07–4.27) | 2.984 / 3.007 | 7.307 | 32/40 |
| 640 × 960 | new | 5.39 (5.38–5.54) | 2.984 / 3.007 | 7.307 | 34/40 |
| 512 × 288 | new | 3.09 (3.04–3.12) | 2.984 / 3.007 | 7.307 | 33/40; 1 unclear |
| 1024 × 576 | new | 5.63 (5.49–5.76) | 2.984 / 3.007 | 7.307 | 32/40 |
| 288 × 512 | new | 3.07 (3.02–3.07) | 2.984 / 3.007 | 7.307 | 24/40; 1 unclear |
| 576 × 1024 | new | 5.47 (5.42–5.57) | 2.984 / 3.007 | 7.307 | 35/40 |
| 896 × 448 | new | 4.36 (4.32–4.36) | 2.984 / 3.007 | 7.307 | 33/40 |
| 1024 × 512 | new | 5.02 (4.99–5.24) | 2.984 / 3.007 | 7.307 | 35/40 |
| 448 × 896 | new | 4.35 (4.30–4.47) | 2.984 / 3.007 | 7.307 | 32/40 |
| 512 × 1024 | new | 5.00 (4.96–5.21) | 2.984 / 3.007 | 7.307 | 30/40 |

GB means decimal GB. Memory columns are maxima across all nine requests at that
shape; timings use the three post-warmup performance requests only. The existing
service already held prepared CPU weights, so this is **not a cold-process or
first-weight-packing test**. The previously established cold reserved peak of
3.43 GB remains separate. Maximum reserved peak in this shape screen was
3.035 GB; active tensor allocation stayed at about 2.984 GB. All 225 requests
returned to exactly **9,571,328 retained CUDA tensor bytes** afterward.

Current process RSS increased from approximately 7.258 GB after the first shape
to 7.307 GB after the larger shapes, then stayed at that level for the remaining
sequence. This bounded run does not establish indefinite stability. Driver/
context memory is not fully in the allocator counters; whole-device background
usage is not this application's own allocation. No physical 4 GB GPU was used.

The 40-point score is **prompt compliance in four fixed scenes**, not aesthetic
quality. Four small-sign readings were unclear (at 768×576, 576×768, 512×288 and
288×512) and count as zero. One-point differences should not be treated as a
reliable ranking. Changing resolution also changes the sampled latent layout;
this sequential, nonrandomized one-seed-per-prompt screen does not separate
resolution effects from stochastic draw, caching, thermal or order effects.

## Visual findings by format

| Size | Findings beyond the numeric result |
| --- | --- |
| 256 × 256 | Severe shape/color binding failure in the object case despite a correct breakfast case. Small lettering is unreliable; suitable only for small previews. |
| 384 × 384 | Good object/people binding in these seeds, but small text and counting remain failure points. |
| 512 × 512 | All four image SHA256 values match the earlier visually inspected native 512 originals; original 33/40 review is carried forward, not an independent rescore. |
| 640 × 640 | Readable text and correct object binding, but top-cropped cylinder, cat/dog substitution, wrong croissant count and an extra cut strawberry. Checklist score does not fully capture framing/unrequested extras. |
| 768 × 768 | Clean object framing and convincing dog/attribute binding. Extra strawberry/star and napkin placement still fail; no evidence of uniformly better quality than smaller sizes. |
| 896 × 896 | Good detail, but a duplicated purple object, cropped cylinder and open umbrella show that larger pixel counts do not guarantee prompt compliance. |
| 1024 × 1024 | Fine detail and good base composition, but title, umbrella and placement failures remain. This is a new native-size quality review, not the earlier 512-only 33/40 review. |
| 512 × 384 | Efficient 4:3 preview with readable signs, but spatial binding, pet identity and counting errors remain. |
| 768 × 576 | No technical fault, but this seed set has text/count/spatial failures despite more pixels than the 512x384 preview. |
| 1024 × 768 | Good detail in breakfast, but duplicated/cropped object, missing cat and wrong umbrella/posture. Additional napkin not reflected in the checklist total. |
| 384 × 512 | Strong small portrait result for people and lettering in this seed set; duplicated cylinder and food count/napkin placement remain. |
| 576 × 768 | Major semantic artifact: detached cat head and floating umbrella. Increasing portrait resolution did not preserve the cleaner 384x512 scene. |
| 768 × 1024 | Good portrait framing but badly malformed shop title and fruit fusion. More pixels do not cure the semantic errors. |
| 768 × 512 | Several object/food binding defects and top cropping despite clear shop title; extra fork and glazed door are additional unscored deviations. |
| 960 × 640 | Useful wide framing for people, but incorrect text/star count and a single croissant; cropped juice glass is an extra framing issue. |
| 512 × 768 | Readable stacked lettering but extra purple/metal objects, wrong pet and open umbrella. Does not preserve the cleaner smaller portrait result. |
| 640 × 960 | Good people/object framing but wrong title, berry/croissant counts and open umbrella. |
| 512 × 288 | Fast wide preview with useful scene coverage, but small lettering, extra cylinder, wrong pet and pastry count; some lower-frame cropping. |
| 1024 × 576 | Technical 16:9 success, but larger width did not prevent title/count/posture failures in these seeds. |
| 288 × 512 | Most severe fidelity loss in this small fixed-seed screen: fused/missing sphere, lettering/count failures and cramped cutlery composition. |
| 576 × 1024 | Strong tall people/object composition, but shop title loses a word and counts/napkin placement still fail. Better candidate than 288x512 for detailed tall scenes. |
| 896 × 448 | Good wide people framing, but duplicate cone, many extra stars and food-placement/count errors. |
| 1024 × 512 | Good 2:1 object/shop results in these seeds, with remaining umbrella and breakfast failures. Useful wide preset candidate, not a general quality winner. |
| 448 × 896 | People/lettering work in tall format, but object duplication is pronounced; cropped right food/knife edge and count errors remain. |
| 512 × 1024 | Tall people/object framing succeeds, but narrow shop lettering and cropped/cramped breakfast layout lose multiple requirements. |

Detailed per-case verdicts, observations and each reviewed PNG checksum are
retained in `data/research/image/format-screen-20261023.json`. Original images,
raw requests/responses, copied runtime sources and checksums are under
`outputs/image-formats-20261023/`. Seven labeled contact sheets are under
`outputs/image-format-review-sheets/`; ambiguous original-pixel crops are under
`outputs/image-format-review-crops/`. Local image evidence is excluded from Git.

## Practical preset candidates

These choices combine this small screen's compliance, framing and runtime;
they do not change the existing 512-square service default.

- **Small square preview: 384×384.** 3.02 s, 35/40 here, with clean object/people
  scenes; still fails berry/croissant/star counts. 256 square lost the blue
  sphere entirely in the same complex prompt.
- **Square detail/time compromise: 768×768.** 5.54 s, 35/40, fully framed objects
  and correct dog/attribute binding. 640 square scored the same but cropped its
  cylinder; 896 square added an extra purple object. 1024 square remains the
  upstream native detail target, but scored 33/40 here rather than improving
  all prompt constraints.
- **Compact portrait: 384×512.** 3.29 s, 36/40, the highest checklist score in
  this particular screen; strong people and readable signs. Duplicated cylinder,
  extra berry and misplaced napkin remain. It is not established as a universal
  optimum. 576×768 instead produced a detached cat head/floating umbrella.
- **Wide scenes: 1024×512.** 5.02 s, 35/40, strong objects and shop text/basket
  binding. Its breakfast count/cutlery failures and open umbrella still matter.
- **Detailed 9:16 portrait: 576×1024.** 5.47 s, 35/40, good people/object framing.
  Shop title collapsed to MOOKS; exact typography still needs inspection.
  288×512 scored only 24/40 with fused/missing objects, making it a poor default
  for complex scenes in this tested set.
- **4:3 preview: 512×384** (3.33 s, 34/40); **larger 4:3: 1024×768**
  (6.74 s, 33/40). More pixels gave better visible detail, not a higher checklist
  score. For 3:2, 768×512 and 960×640 both scored 32/40; the larger version has
  no demonstrated compliance advantage here.
- **1:2 requires scene-specific review.** 448×896 scored 32/40 but duplicated
  spheres/cones; 512×1024 scored 30/40 with cramped/cropped breakfast placement
  and malformed shop lettering. No automatic advantage from the larger size was
  established.

No tested shape is error-free. Objects, counts, animal identity, exact lettering
and requested closed umbrellas fail at multiple sizes. Crop/extra-object notes
must be read alongside the score: the ten criteria per scene do not exhaust all
prompt requirements. A clean technical generation is not a claim that its
semantic or visual result is correct.

## Reproduce and audit

Use an already started image-only service with the selected engine and enough
system RAM. The fixed input plan identifies which four documented rectangles
are excluded and which three sizes are controls:

```bash
python3 -B tests/benchmark-image-formats.py \
  --base-url http://127.0.0.1:8080 \
  --container bonsai-image-ready-20261023 \
  --output-dir "$PWD/outputs/image-formats-new-run"
python3 -B tests/audit-image-formats.py outputs/image-formats-new-run
```

The output directory must be new. Do not edit scripts/imports during a run.
After a new manual review is bound to the new image checksums, use
`--require-quality`. A saved-evidence audit does not generate new images.
`tests/test-image-formats.py` rejects missing, failed, late, duplicate and
wrong-height warmups, including shapes with the same width but different heights.

## Supplement: 320x480 and 480x320

A separate follow-up used the same image-only native engine, prompts, seeds,
four steps and independent two-warmup/three-timing/four-quality protocol.
All **18/18 images** succeeded; all eight complex images were inspected. The
original 225-image dataset was preserved rather than pooled with this run.

| Shape | Aspect | Warm median s (min–max) | Allocated / reserved CUDA GB | Max sampled RSS GB | Prompt checks |
| --- | --- | --- | --- | --- | --- |
| 320×480 | 2:3 | 3.12 (3.08–3.16) | 2.984 / 3.007 | 7.307 | 33/40; one unclear |
| 480×320 | 3:2 | 3.12 (3.10–3.18) | 2.984 / 3.007 | 7.307 | 34/40 |

The model was already prepared; these are not cold-start timings or whole-device
memory figures. All 18 requests returned to 9,571,328 retained CUDA tensor bytes.
The small image sizes did not lower the encoder-dominated reserved CUDA peak.

**320×480:** The five-object arrangement and readable MOON BOOKS/OPEN signs
worked. The white pet reads as a cat, and the breakfast has two whole berries
and one croissant instead of three/two. Bike overlaps the window front; cat/
basket enclosure is ambiguous and counts as unconfirmed. An extra red canopy/
fabric fragment appears beside the seated woman. The napkin is below the gap.

**480×320:** Five shapes, readable title/sign and the breakfast work; breakfast
satisfies all ten criteria. Purple cylinder is behind the wrong object; umbrella
is detached from the woman's hand, dog stands instead of sitting, and four stars
replace three. Cat sits outside the basket; bicycle overlaps the window front.
The red sign is in the window rather than door, an additional unscored deviation.

Both are usable small preview presets. The one-point difference is not evidence
of a general landscape advantage. Counts, animal identity, placement and fine
semantic requirements remain unreliable; larger renders may offer more detail
but were not uniformly more compliant in the preceding screen. Their roughly
3.12-second latency is only modestly below the 3.29–3.33 seconds previously
measured for the differently proportioned 384×512 / 512×384 previews; these
separate sequences are not a controlled speed ranking.

Evidence: `outputs/image-formats-small-20261023/`, including copied runtime and
client, raw requests/responses, PNGs, telemetry and bound manual review. The
labeled review sheet is `outputs/image-formats-small-review-sheets/sheet-01.png`.
Retained measurements/verdicts: `data/research/image/format-screen-small-20261023.json`.
The fixed follow-up plan is `data/research/image/format-plan-small-20261023.json`.
Both the original and follow-up saved datasets passed the updated audit.

```bash
python3 -B tests/benchmark-image-formats.py \
  --plan data/research/image/format-plan-small-20261023.json \
  --output-dir "$PWD/outputs/image-formats-small-new-run"
python3 -B tests/audit-image-formats.py outputs/image-formats-small-new-run
```

`--plan` accepts a separate fixed preset plan without editing the original one.
Warmup, request order, memory, image-checksum and manual-review checks remain
unchanged; expected image counts derive from the selected plan.

## Follow-up: seed sensitivity at 512x1024

The original 30/40 result used four prompts with one fixed seed each. It was
selected for follow-up after observing the low score, so it must not be treated
as an unbiased estimate of average quality at this resolution.

The predeclared follow-up plan is
`data/research/image/format-plan-seeds-20261023.json`. It compares 512×1024 with
448×896 (same 1:2 ratio) and 576×1024 (wider 9:16 at the same height). Settings
and prompts remain unchanged: native host-cache engine, four steps, full VAE,
512 conditioning tokens, 3500 MB allocator ceiling and image-only operation.

Each shape receives two excluded warmups, three timing requests and 24 quality
images: the original seed set plus five additional sets (original per-case seeds
101–104 plus offsets 1000, 2000, 3000, 4000 and 5000). Total: 87 generations,
including 72 quality images. Original-seed PNG identity is checked against the
previous dataset. Its existing visual verdicts are preserved separately from
the 60 newly reviewed images; means for new seeds exclude the selected original.

The new quality contact sheets hide the resolution labels and randomize the
A/B/C assignments independently per seed set. Coded originals are available for
ambiguities; the assignment map stays unopened until verdicts are recorded.
This reduces label-driven expectation but is not full blinding: aspect ratios
remain visible and original pixel dimensions can be inferred from source views.
The same ten criteria per case apply; fail and unclear both score zero. Extra
objects/cropping beyond those criteria remain explicit observations.

Compare new-seed means and spreads, then paired score differences at matched
case/seed settings. Any bootstrap interval is conditional on these four prompts:
resample the five new seeds within each prompt, preserve resolution pairing and
equal prompt weights. A shared numeric seed does not imply identical latent
noise grids across resolutions. These experiments cannot prove universal image
quality or performance on arbitrary prompts and should not be reduced to a
single resolution ranking.

All **87/87 generations succeeded**. The original 12 quality PNGs match the
previous dataset byte-for-byte. All **60 additional quality images** were
reviewed with resolution labels hidden on coded sheets and selected coded
originals; the verdict file was written before opening the assignment map.
Its SHA256 is
`0202a114b15b406f727b5d6cad51a96c877a600d82f0e2a13b56dd5222a4adab`.

| Size | Original selected set | +1000 | +2000 | +3000 | +4000 | +5000 | New-set mean | New-set range |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 448x896 | 32/40 | 30 | 28 | 30 | 30 | 27 | 29.0/40 | 27–30 |
| 512x1024 | 30/40 | 32 | 31 | 31 | 31 | 34 | 31.8/40 | 31–34 |
| 576x1024 | 35/40 | 29 | 32 | 35 | 28 | 34 | 31.6/40 | 28–35 |

Each seed-set value is the total over four motifs, out of 40; the mean uses only
the five **new** sets (20 images per resolution), excluding the selected original.
The original 512×1024 result was 1.8 points below its new mean. This is a weaker
selected seed set, **not evidence of a persistent 512×1024-specific quality
problem**. It should not be described as a formally established statistical
outlier from only five additional sets. The original 35/40 wider control was
also favorable: its new mean is 31.6 rather than 35.

The matched new-set mean difference (512×1024 minus control) is **+2.8 points**
versus 448×896 and **+0.2** versus 576×1024. The exploratory paired, within-prompt
bootstrap intervals are **[+1.0, +4.6]** and **[−2.0, +2.6]** points respectively
(20,000 resamples, deterministic seed 20261023). Against the wider control there
is no clear advantage/disadvantage established by these data. These intervals
are conditional on four prompts, exclude the selected original, do not include
observer uncertainty and are not multiple-comparison adjusted. They are not a
universal quality ranking or a hardware/platform comparison.

| Motif | 448×896 new mean /10 | 512×1024 new mean /10 | 576×1024 new mean /10 |
| --- | ---: | ---: | ---: |
| Object/spatial relations | 8.0 | 9.2 | 8.8 |
| People/attribute binding | 8.4 | 9.0 | 8.8 |
| Shop text/counts/basket | 6.8 | 6.8 | 6.4 |
| Breakfast counts/placements | 5.8 | 6.8 | 7.6 |

The observed errors are real and repeat at multiple sizes: malformed shop
lettering, wrong star/food counts, cat/basket or dog/pose errors, and cutlery/
napkin placement. The original 512×1024 breakfast was particularly weak, but
similar composition failures occur in the controls; extra objects and cups
replacing blue spheres also occur outside the target resolution. There were no
technical failures or evidence that the REST/MCP interface changes image quality.
The experiment does not justify removing 512×1024 from the preset list.

Memory stayed inside the configured allocator budget; retained CUDA tensor
allocation returned to **9,571,328 bytes after every request**. This used an
already prepared image-only service and is not a new cold-start or physical-4GB
hardware test. No inference setting or default was changed.

Raw identified evidence and bound review:
`outputs/image-format-seeds-20261023/`. Coded sheets/originals and assignment map:
`outputs/image-seed-review-blind/`. Committed measurements, bootstrap settings
and all baseline/new verdicts:
`data/research/image/format-seed-study-20261023.json`.

To reproduce, use a new output directory and keep all scripts/imports unchanged
during the measured run:

```bash
python3 -B tests/benchmark-image-formats.py \
  --plan data/research/image/format-plan-seeds-20261023.json \
  --output-dir "$PWD/outputs/image-format-seeds-new-run"
```

The per-shape protocol remains two warmups and three timings; the plan extends
quality renders to six matched seed sets. `tests/image-seed-review-sheets.py`
creates coded review sheets using the bundled Pillow. Record verdicts before
opening its map. `tests/analyze-image-seeds.py` binds those verdicts to raw image
checksums and baseline replay, then performs the declared stratified paired
resampling. Finally audit with `tests/audit-image-formats.py --require-quality`.
The updated auditor also passed both previous 225-image and 18-image datasets;
only focused warmup/seed-schedule/benchmark tests were rerun, not LLM/GPU suites.

## Output codecs — October 23, 2026

The recommended 16 resolution presets are now listed in the README, image guide
and MCP tool description. Encoding is independent of those dimensions. The
native model still generates PNG; the shared REST owner performs CPU conversion
for both REST and MCP. PNG is unchanged, JPEG uses quality 95 / 4:4:4 with a white
alpha matte, and WebP is lossless with exact alpha retention. Compression controls
remain ignored and documented. No inference or model settings changed.

A fresh built container completed 19 real image generations: two excluded
warmups per size, then PNG/JPEG/WebP via REST and MCP at both 512 and 1024 square,
plus all three URL response formats at 512 square. All REST/MCP format pairs
were byte-identical; WebP decoded to exactly the original PNG RGBA pixels.
Synthetic RGBA and palette PNG tests also preserved partial and zero alpha
pixel-for-pixel. A visual 512-square PNG/JPEG comparison showed no obvious color
shift; this is one sample, not a general quality guarantee.

| Size | Format | CPU encoding time | Payload bytes | JPEG PSNR versus PNG |
| --- | --- | ---: | ---: | ---: |
| 512 × 512 | PNG | <1 ms | 401,528 | — |
| 512 × 512 | JPEG | 15 ms | 138,660 | 41.73 dB |
| 512 × 512 | WebP | 162 ms | 317,530 | Lossless |
| 1024 × 1024 | PNG | 2 ms | 1,713,384 | — |
| 1024 × 1024 | JPEG | 63 ms | 486,691 | 41.49 dB |
| 1024 × 1024 | WebP | 366 ms | 1,355,692 | Lossless |

These are individual warmed codec observations, not new speed benchmark medians.
Encoding time includes output hashing; inference time remains a separate counter.
All six recorded renders retained the same 3,007,315,968-byte CUDA reserved peak.
The model-side peak RSS counter reached 7,221,522,432 bytes; it is sampled before
CPU conversion and does not measure conversion's transient RAM peak.
Source pixel statistics in metadata describe the model PNG; `sha256` describes
the delivered file. The checksum-bound summary is
[`output-codecs-20261023.json`](../../data/research/image/output-codecs-20261023.json),
with original local evidence under `outputs/image-codecs-20261023/`.

OpenAI Python SDK 2.29.0 additionally generated both JPEG and WebP byte-identical
to the direct REST/MCP samples. A replay of the accepted baseline PNG matched
its original SHA256 exactly. Live MCP `tools/list` advertised all 16 recommended
sizes and the new `output_format` parameter. The public request script saved a
valid WebP using `--output-format webp`. Focused validation passed 11 API/codec/
proxy tests, the public-client fixture, six service-setting tests and shared
configuration consistency checks; unrelated LLM inference suites were not rerun.

## Reference-image experiment (2026-10-23)

Historical first screen, using the harness from commit `4e3b508` before the
reference tensor-layout correction. Its single-seed results are superseded for
capability conclusions by the [expanded research and corrected matrix](../image-references.md).
The measurements below remain preserved as originally recorded.

BFL documents up to four reference images for [FLUX.2 Klein](https://docs.bfl.ai/flux_2/flux2_overview). The [Prism ternary model card](https://huggingface.co/prism-ml/bonsai-image-ternary-4B-gemlite-2bit) and pinned CUDA wrapper expose text-to-image. This experiment adds the installed Diffusers Klein reference VAE normalization, packed tokens and separate T coordinates (10/20/30/40) through an isolated test harness; production inference is unchanged. The packing and prediction cropping were checked against the installed pipeline source.

**Protocol:** native encoder, staged host-cache-hidden, four steps, seed 42, four generated 512×512 source images (robot, teapot, boot, crane). Each configuration has two excluded warmups and three measured generations. Times are median model-call seconds including reference encoding and staging. Decimal GB; CUDA allocator peak reserved includes warmups; RAM is cumulative process peak RSS.

| References | Output | Median seconds | CUDA peak GB | RAM peak GB | Manual compliance |
|---|---|---:|---:|---:|---|
| 0 | 512×512 | 3.54 | 3.01 | 7.19 | Control |
| 1 | 512×512 | 5.03 | 3.01 | 7.22 | 8/8 |
| 2 | 512×512 | 6.60 | 3.01 | 7.23 | 2/8 |
| 3 | 512×512 | 8.22 | 3.01 | 7.23 | 0/8 |
| 4 | 512×512 | 10.11 | 3.18 | 7.23 | 3/8 |
| 4 (reversed) | 512×512 | 10.04 | 3.18 | 7.23 | 2/8 |
| 4 | 1024×1024 | 16.41 | 3.41 | 7.25 | 2/8 |

All 35 experiment calls completed without OOM. Timing repeats are checksum-bound in the retained evidence. One reference successfully preserves the robot while moving it to a beach plinth; without the reference the same prompt produces a turtle. Two to four references strongly blend identities and lose requested placement. Four references at 1024×1024 fit the measured allocator budget (3.414 GB), but produce four robot hybrids rather than the requested distinct objects. Reversing reference order changes pixels but does not restore object separation.

These are manual prompt-compliance checks against eight predeclared criteria per case, not aesthetic scores or a general model ranking. The three-reference hybrid receives no full criterion credit despite recognizable partial colors and shapes. The four-reference 512 case retains a bottom-left boot and rough top-left robot shape, but loses other identities. The reversed control adapts positional expectations to reversed inputs. A single seed and no BF16 comparison cannot establish whether the weakness comes from ternary quantization, prompting or this integration. Four 1024×1024 **reference inputs** were not tested.

Evidence: `data/research/image/reference-plan-20261023.json`, `data/research/image/reference-screen-20261023.json`; local raw requests/metrics and PNGs in `outputs/image-references-20261023/`. Reproduction harness: `tests/experiment-image-references.py`, run in an isolated image-only container using the bundled Python and mounted model cache. This is an experiment, not a public editing API: `/v1/images/edits` remains unsupported; REST generation and MCP remain text-to-image.

### Expanded corrected reference validation (2026-10-23)

The subsequent 65-call matrix used explicit object/role prompts, two excluded
warmups and three measured seeds per configuration. It exposed and corrected
an experimental VAE input-layout mismatch; official reference preparation and
denoising now match bit-exactly. Multiple-object quality failures persist.
The corrected four-reference 1024×1024 median is 16.47 seconds, with 3.414 GB
warmed CUDA allocator reservation and 7.258 GB cumulative peak process RSS.
These allocator measurements do not prove total application VRAM under 4 GB.
See [complete corrected results](../image-references.md) and the committed
checksum-bound `data/research/image/reference-matrix-fixed-20261023.json`.
The production text-to-image runtime and frozen baseline were not changed.
