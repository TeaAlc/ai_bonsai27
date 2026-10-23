# Historical image integration baselines

[Back to README](../../README.md). Run commands from the repository root.

## Ternary image generation through REST and MCP

The container also includes a separate CUDA runtime for **Ternary Bonsai Image
4B**, using the pinned GemLite INT2 pack, HQQ text encoder and BF16 VAE.
`llama-server` serves the language model. With image generation enabled, a
small gateway serves the common OpenAI-compatible API on port 8080 and forwards
LLM requests to a loopback-only llama-server on port 8082. The Streamable HTTP
MCP adapter offers `image_status` and `generate_image` by calling the same REST
image service; it never loads another model or CUDA context. Image weights
are downloaded only when enabled, after actual CUDA initialization, and verified
against pinned revisions and SHA256 checksums. The default remains LLM-only.

The [image generation guide](../image-generation.md) covers startup modes,
REST/MCP clients, output storage and both example scripts.

Current image-only REST measurements on the RTX 5070 Ti Laptop GPU, using the
selected native encoder and four steps:

| Resolution | Warm median | Warm reserved VRAM peak | Quality |
| --- | ---: | ---: | --- |
| 512 × 512 | 3.65 s | 3.01 GB | 33/40; unchanged comparison images |
| 1024 × 1024 | 8.39 s | 3.01 GB | Byte-identical timing images |

Each shape used two excluded warmups and three timed requests. Quality was
reviewed on four complex 512-square prompts. Cold preparation/warmups reached
3.43 GB reserved CUDA memory; image-process RAM was approximately 7.25 GB RSS.
CUDA allocator counters exclude some driver/context allocations; these are not
whole-device or combined LLM/image memory figures. GB means decimal GB.

The [resolution/aspect-ratio screen](../../RECHERCHE_IMAGE_FORMATS.md) additionally
completed 225/225 images across 22 new presets and three controls, with all
100 complex quality images inspected. Its per-shape reserved CUDA peaks stayed
within 3.035 GB on the already prepared image-only service. Useful candidates
were 384 square for small previews, 768 square for detail/time, 384×512 for
compact portraits, and 1024×512 for wide scenes. These fixed-seed checklist
results are not a general quality ranking; larger sizes did not consistently
follow prompts better. The existing service default is unchanged.

A [separate small-format follow-up](../../RECHERCHE_IMAGE_FORMATS.md#supplement-320x480-and-480x320)
passed 18/18 generations at 320×480 and 480×320. Both measured 3.12 s warmed,
3.007 GB reserved CUDA peak and approximately 7.307 GB process RSS; the four
complex motifs scored 33/40 and 34/40 respectively. These are useful small
previews, with no demonstrated VRAM reduction or reliable semantic superiority.

A [matched-seed follow-up](../../RECHERCHE_IMAGE_FORMATS.md#follow-up-seed-sensitivity-at-512x1024)
found no persistent 512×1024-specific disadvantage: five new seed sets averaged
31.8/40 there, versus 29.0 at 448×896 and 31.6 at 576×1024. The earlier 30/40
was a weaker selected set; 87/87 generations passed and the old images replayed
exactly. All new images were reviewed with resolution labels hidden. These
four-motif results do not establish universal quality or a formal outlier.

Historical warmed comparisons on the RTX 5070 Ti Laptop GPU (three timed
requests per resolution after two excluded warmups; request-time medians):

| Variant | 512 time s | 512 allocated GB | 1024 time s | 1024 allocated GB | Complex 512 quality |
| --- | ---: | ---: | ---: | ---: | --- |
| Baseline / native / all resident | 2.07 | 5.25 | 6.69 | 7.16 | 33/40; reference, count/text/pet errors |
| Staged native / full VAE | 8.26 | 3.12 | 12.94 | 3.12 | 33/40; byte-identical to reference |
| Staged native / tiled VAE | 8.17 | 3.12 | 13.31 | 3.12 | 33/40; same content, colour/contrast shift |
| Staged small CPU encoder / full VAE | 3.48 | 1.76 | 8.13 | 2.74 | 27/40; more shape/count/placement errors |

Quality uses four separate, complex 512-square prompts with ten visible
criteria each; this is prompt compliance, not an aesthetic or statistical
ranking. An unclear small-encoder lettering check counts as unconfirmed.
The native full-VAE outputs match all ten baseline timing/quality PNGs exactly.
The 3.12 GB native allocated peaks are the same at both warmed resolutions;
its warmed reserved peak is about 3.17 GB. Startup/warmup peaks are separate.
See [the full protocol, ranges and visual observations](../../RECHERCHE_IMAGE.md).

The selected default is now `host-cache-hidden`: native encoder, prepared
weights retained in system RAM, hidden-state-only encoding and full VAE decode.
Paired warmed medians are **3.69 s / 512 square** and **8.60 s / 1024 square**,
with 2.984 GB allocated / 3.007 GB reserved GPU peak at both resolutions.
The maximum reserved peak including cold preparation/warmups was 3.431 GB;
process RAM reached 7.25 GB, including 4.53 GB of cached weights. All ten
comparison PNGs were byte-identical to the selected reference (33/40 checks).
See [performance evidence and limitations](../../RECHERCHE_IMAGE_PERFORMANCE.md).
`BONSAI_IMAGE_ENGINE=reference-v1` retains the frozen staged reference.
