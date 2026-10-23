# Recorded LLM measurements — October 2026

[Research index](../research/README.md) · [Testing guide](../testing.md)

These are retained measurements, not new runs. Preserve the dates, hardware,
protocols and limitations when comparing them.

## Long-context batch comparison

`tests/fixtures/longcontext.msg` contains exactly 30,000 tokens according to the tested
backend's `/tokenize` endpoint (`add_special=false`, `parse_special=false`),
not 30,000 characters. It is 135,577 characters; the medium-thinking chat
template produces 30,009 API prompt tokens. Each fresh measurement container
verified both counts before inference.

On this WSL2 RTX 5070 Ti Laptop host, three fresh-container runs using image
1.5.0 processed the full prompt in 55.21 ± 0.89 seconds with backend defaults
(batch 2048, microbatch 512). Three further runs adding
`./run.sh --batch-size 4096 --ubatch-size 2048` took 58.85 ± 1.53 seconds
(sample SD): 6.60% longer mean prompt-processing time in this test.
Sampled global VRAM peaks rose from 10,715 to 11,333 MiB (+618 MiB).
All runs retained 32,000 context, MTP=2, medium thinking, a 4096-token completion
cap, CPU BF16 vision and `GGML_CUDA_BATCH_INVARIANT=1`; each had zero cached
input tokens. Only 1,991 context tokens remained for completion, but all six
answers stopped normally without truncation or context overflow.

Times are server prompt-processing timings, excluding answer generation.
See the [corrected measurement record](../../data/research/longcontext-30k-tokens-20261003.json).
Local raw requests, responses, tokenizer outputs, container identities,
checksums, server logs, the frozen benchmark driver, and concurrent GPU samples
are under `results/longcontext-30k-tokens-20261003T170547Z/`.
GPU sampling targeted 200 ms plus query overhead and includes other host GPU
memory; short peaks may be missed. Baseline runs preceded candidate runs,
so this is a scoped single-prompt comparison, not a general performance claim.
The [earlier 30,000-character measurement](../../data/research/longcontext-batch-20261003.json)
is retained as historical evidence; its prompt snapshot is in the earlier
raw-results directory, rather than the current `tests/fixtures/longcontext.msg`.

## PQ2 image validation

The local `1.5.1` PQ2 test image passed fresh API/vision/coding QA (18 audit
checks). Three uncached 30,000-token runs averaged 57.499 s prefill, compared
with the earlier PTQ baseline of 55.209 s; PQ2 took 4.15% longer here. Global
VRAM peaks were 11,398 versus 10,715 MiB; they include other host GPU use.
The baseline was not interleaved. PTQ1_0 therefore remains the default.
A full codec audit confirms equal main weight codes/scales and equal remaining
tensor spans for these exact PTQ/PQ pins. The pinned backend already contains
the newer PTQ prefill optimizations; older throughput tables are not a universal
packing ranking.
See [packing research and measured limits](../../RECHERCHE.md) and
[identified results](../../data/research/pq2-0-mtp-20261003/measurements.json).


## Earlier integration validation

The imported changes passed fresh GPU/API QA on this WSL2 notebook: 18/18
checks, vision, coding, and 16k/8k context verification. See the
[dated integration validation](../validation.md#local-integration-verification--2026-10-02).
