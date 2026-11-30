# Blackwell batch tuning on the RTX 5070 Ti Laptop GPU

This experiment tunes the Bonsai 2 PTQ1_0 MTP Lean deployment on the
12,227 MiB RTX 5070 Ti Laptop GPU under WSL2. It follows the baseline,
hardware estimate, one-variable experiments and interleaved controls from
the [inference optimisation skill](https://github.com/sybil-solutions/inference-optimisation-skill/tree/fda968e7fc1996aa23c67139c755fe541c9d4be0/skills/inference-optimisation).
The deployment retains batch 2,048 and microbatch 512. None of the three
candidate settings met the throughput and regression criteria.
The earlier [joint batch/microbatch experiments](../../RECHERCHE.md#corrected-30000-token-batch-comparison--october-3-2026)
used a different image and changed both settings together.

## Protocol

All trials used the existing local `1.8.0` image
`sha256:011a682412ffa20e58ed4c185d62e41bc1d66b2f35b1b1059561f93f89bbf4d8`.
Its build label records a dirty checkout. The image is immutable and every
trial uses this exact image, the same model and projector SHA256 values,
and the same native SM120 executable. The host used NVIDIA driver 617.14.
The LLM-only containers use one slot,
32,000 context tokens, MTP-2, Flash Attention, q8_0 main/draft K/V, CUDA0 for
LLM state, CPU BF16 vision, and batch-invariant CUDA arithmetic. The host
remained on AC. A sequenced user-space GPU lock and an 11,600 MiB global
VRAM watchdog protected the run.

Each container ran two excluded short warmups and six measured 192-token
decode requests with medium reasoning and greedy sampling. The fixed budget
measures decode throughput and can end inside reasoning. An initial setup
attempt required a visible answer in that budget and rejected legitimate
reasoning output. The timing analysis excludes that attempt. Separate prompts
near 4,096 and 30,400 tokens have one excluded warmup and one measured request
per shape and container. Every measured request starts with an empty prompt
cache on the warmed runtime. The API reports 4,112 and 30,429 prompt tokens
for the respective measured requests, including chat formatting.
Each retrieval request has three seeded codes at 8%, 50% and 92% of the
document and requires an exact, normally completed answer. API counters
separate prompt processing and generation. The client measures full request
latency independently.

The decision rule requires winning against both adjacent 2,048/512 controls
on the target metric, with at most about 3% regression on any other measured
throughput metric. The 4,096 batch result receives a fresh A/B/A repeat.

## Measured hardware reference

CUDA events measured 369.88 GB/s median device-copy bandwidth, counting
read and write traffic. Dense FP16 cuBLAS GEMM with FP32 accumulation reached
49.90 TFLOP/s at size 4096 and 42.08 TFLOP/s at size 8192. These medians come
from five repetitions per size. The checkpoint stores 5.379 GB of target
body, 0.278 GB of output head and 0.351 GB of MTP block tensors. The sixteen
target full-attention layers use approximately 34,816 bytes of q8_0 KV per
token, or 1.114 GB at 32,000 tokens before padding and draft cache.

The pinned skill calculator estimates about 65 short-context decode tokens/s
for a target-only pass. At an illustrative 2.1 emitted tokens per speculative
step it gives about 112 tokens/s with two drafts. The estimate excludes
recurrent state and runtime overhead. The FP16 GEMM figure describes dense
FP16 arithmetic. Quantized PTQ prefill uses a different arithmetic path, so
the skill's 50%-of-FP16-peak heuristic falls below observed prefill here. A
follow-up dense INT8 microbenchmark gave medians of 44.34 and 44.42 TOPS at
sizes 4096 and 8192. Those measurements characterize the cuBLAS probe and
the actual inference logs characterize the fused PTQ path.

## Initial measurement sequence

Decode is the median of six samples. Each prefill figure is one timed
request. VRAM is the maximum sampled global GPU memory, including WSL2
desktop use. All throughput values are in tokens per second.

| Run | Batch | Microbatch | Decode | Prefill ~4,096 | Prefill ~30,400 | Peak MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Control 1 | 2,048 | 512 | 51.37 | 675.62 | 618.84 | 9,740 |
| Microbatch trial 1 | 2,048 | 1,024 | 51.31 | 668.54 | 581.64 | 10,325 |
| Control 2 | 2,048 | 512 | 51.04 | 664.11 | 580.29 | 9,869 |
| Microbatch trial 2 | 2,048 | 256 | 48.99 | 692.34 | 581.23 | 9,943 |
| Control 3 | 2,048 | 512 | 49.32 | 677.50 | 596.18 | 9,792 |
| Batch trial | 4,096 | 512 | 50.43 | 724.14 | 578.29 | 9,762 |
| Control 4 | 2,048 | 512 | 50.63 | 672.13 | 607.34 | 9,806 |

Microbatch 1,024 failed to beat both controls on either prefill length and
raised peak global memory by 456–585 MiB. Microbatch 256 gained 2.2–4.3% at
4,096 tokens and lost 4.0% decode speed relative to the preceding control.
Batch 4,096 gained 6.9–7.7% at 4,096 tokens, with 4.5–5.9% shorter full
request latency. At 30,400 tokens its prefill throughput fell 3.0–4.8% and
the request took 2.7–4.3% longer.

## Fresh logical-batch repeat

| Run | Batch | Microbatch | Decode | Prefill ~4,096 | Prefill ~30,400 | Peak MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Before | 2,048 | 512 | 51.07 | 667.42 | 618.35 | 9,795 |
| Candidate | 4,096 | 512 | 50.88 | 682.79 | 611.86 | 9,923 |
| After control | 2,048 | 512 | 51.21 | 701.81 | 605.42 | 9,883 |

Batch 4,096 was 2.3% faster than the preceding control at 4,112 tokens and
2.7% slower than the following control. The corresponding request took
7.94 s against 8.26 s and 7.76 s. Long-prefill throughput fell within the
controls' range. Across both sequences, the short-prompt gain depended on
the control, and the initial long-prefill regression exceeded the 3% limit.
The experiment therefore leaves the default batch sizes in place.

All 20 measured retrieval requests completed normally with each code exact.
All eight measured responses per candidate matched each adjacent control's
visible response and reasoning text, including the fixed-length decode
samples. The audit verified 406 checksummed files across ten distinct
containers with identical model and projector checksums and no prefix cache
hits. GPU telemetry stayed below the 11,600 MiB cap in every trial.

## Reproduction and evidence

Run on the WSL2 benchmark host with external power, idle Podman and GPU, the
existing Bonsai weights in `models/`, and the exact local image from the
protocol. Use fresh output directories. The runner takes an exclusive lock,
launches one temporary LLM-only container per trial, and removes it afterward.

```bash
benchmark_image=sha256:011a682412ffa20e58ed4c185d62e41bc1d66b2f35b1b1059561f93f89bbf4d8

python3 -B tests/benchmark-blackwell-prefill.py \
    --image "$benchmark_image" --output results/blackwell-prefill-aba-repro

python3 -B tests/benchmark-blackwell-prefill.py \
    --image "$benchmark_image" --output results/blackwell-batch-aba-repro \
    --batch 2048 4096 2048
```

The raw microbatch sweep, initial logical-batch comparison and fresh repeat
live in `results/blackwell-prefill-aba-20261130/`,
`results/blackwell-batch-aba-20261130/` and
`results/blackwell-batch-repeat-20261130/`. The first logical-batch trial
uses the final control of the microbatch sequence as its preceding control.
Each suite retains its command plan, request and response JSON, server
logs, GPU telemetry and checksum index. Calibration sources and outputs
live separately in `results/blackwell-batch-calibration-20261130/`.

The comparison covers one local WSL2 system and one slot. It measures
non-streaming whole-request latency and server-reported phase throughput.
Each prefill shape has one timed observation per trial. Unmeasured cases
include streaming TTFT, image-serving traffic and multi-client throughput.
