# Bonsai 2 versus Bonsai 2.5 27B coding comparison

## Release and artifact selection

PrismML released Ternary Bonsai 2.5 27B on November 24, 2026 under Apache 2.0.
It retains the Qwen3.8-27B hybrid-attention architecture and ternary
quantization. PrismML focused this release on multi-step coding, tool use, and
reducing repetitive reasoning. The model card lists a 262K context and
`medium` and `xhigh` reasoning, with `xhigh` as the model default. The
repository comparison uses its existing `medium` setting.
[Release announcement](https://prismml.com/news/bonsai-2-5-27b)
[Model card](https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF)

| PrismML benchmark | Bonsai 2 | Bonsai 2.5 |
| --- | ---: | ---: |
| SWE-bench Verified | 60.8 | 75.6 |
| Terminal-Bench 2.1 | 52.8 | 60.1 |
| DeepSWE | 0.0 | 27.0 |
| LiveCodeBench v6 | 83.8 | 83.0 |
| BigCodeBench | 57.2 | 60.3 |

These are vendor measurements. The first three emphasize agentic coding across
multiple actions. The last two are closer to direct code generation and show
smaller changes. [Technical report](https://github.com/PrismML-Eng/Bonsai-demo/blob/main/bonsai-2-5-27b-whitepaper.pdf)
[Model card results](https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF#benchmarks)

The Bonsai 2 arm of this benchmark uses the community PTQ1_0 MTP Lean file. The closest
official 2.5 artifact matches the 27B size class, PTQ1_0 packing, and integrated
MTP. PrismML publishes it as `-mtp` with its own draft head.
The 2.5 GGUF is 64,839,904 bytes smaller than the deployed 2.0 MTP Lean file.
PTQ1_0 and this MTP path require the PrismML llama.cpp fork.
[Format guide](https://github.com/PrismML-Eng/Bonsai-demo/blob/main/MODEL-FORMATS.md)
[Pinned release files](https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF/tree/28a7093cc25bc151cc2b284c5570f12ce343fdcf)

| Artifact | Bytes | SHA256 |
| --- | ---: | --- |
| `Ternary-Bonsai-2.5-27B-PTQ1_0-mtp.gguf` | 6,232,818,944 | `e0fc5f3d47b9c926d52677d303b19df356a2376614b3e1cb9973865fc04ca431` |
| `Ternary-Bonsai-2.5-27B-mmproj-BF16.gguf` | 931,145,856 | `e287342d92332fa3577ed1d42e921dac9370c08da58ba9337fa450f6cc76cfd7` |

The container's CUDA driver probe confirmed SM120 before the download. The
2.5 GGUF was downloaded with the repository's locked, resumable helper and
verified before publication in the local cache. The 2.5 BF16 projector's official
checksum matched the verified cached 2.0 file, so both filenames were provided
as hard links to the same bytes.

## Local protocol

The runner uses all ten tasks preclassified as hard software in the existing
[synthetic development suite](../../tests/reasoning-data/synthetic60.json).
Both models receive the same prompts, in the same order, with a fresh chat per
task. Each model runs in its own LLM-only container on the same WSL2 RTX 5070 Ti
Laptop GPU. Containers run sequentially, with 2.5 first. Two software warmups
per model are excluded from scores and timing. Both models use 32,000 context
tokens, one slot, thinking at `medium`, a 4,096-token completion cap,
temperature 0, seed 4711, and the same Blackwell backend. The server uses
CUDA0 for the LLM, flash attention, MTP-2, q8_0 main and draft K/V, and the
BF16 projector on CPU.

The image is the existing local `localhost/bonsai2-27b:1.8.0` build
(`sha256:011a682412ffa20e58ed4c185d62e41bc1d66b2f35b1b1059561f93f89bbf4d8`).
Its build labels record a dirty tree. Both arms use that exact image ID, and
the report records the executable SHA256 and the mounted weights for each arm.

Each task earns one point when the response contains reasoning, finishes
normally with visible code, and passes all of its private assertions in the
network-isolated, read-only Python container. Fixed and randomized assertions
exercise edge cases under the same oracle. Each prompt is a single code
generation request. This sample covers functional correctness for the selected
tasks. Agent tool use, repeated sampling, and image understanding are outside
the coding score.

With the four pinned GGUF filenames available in `models/` and the existing
Bonsai and Python Podman images, reproduce the run with:

```bash
python3 -B tests/compare-bonsai-coding.py --output results/bonsai-coding-reproduction
```

The run directory retains both container and model identities, prompts,
responses, executable grades, GPU telemetry, server logs, and a SHA256
evidence index. Request times exclude Python grading and container startup.

## Local results

| Task | Bonsai 2 | Bonsai 2.5 |
| --- | --- | --- |
| Weighted interval scheduling | Pass (32.17 s) | Pass (45.71 s) |
| Rollback union-find | Pass (45.68 s) | Pass (47.42 s) |
| Chunked binary frame decoder | Pass (17.55 s) | Pass (17.86 s) |
| Stable topological sort | Pass (17.79 s) | Pass (16.30 s) |
| TTL-aware LRU cache | Pass (35.46 s) | Pass (33.59 s) |
| Nested transaction store | Fail (72.59 s) | Token cap (71.42 s) |
| Strongly connected components | Pass (34.81 s) | Token cap (75.46 s) |
| Bounded coin change | Pass (53.45 s) | Pass (28.78 s) |
| Leftmost-longest replacement | Pass (24.73 s) | Pass (27.42 s) |
| Shortest-walk count | Pass (57.51 s) | Pass (50.26 s) |

| Metric | Bonsai 2 | Bonsai 2.5 |
| --- | ---: | ---: |
| Tasks passed | 9/10 | 8/10 |
| Normal completions with reasoning | 10/10 | 8/10 |
| Generated tokens including reasoning | 20,169 | 24,048 |
| Total request time (s) | 391.74 | 414.21 |
| Median request time (s) | 35.13 | 39.65 |
| Token-weighted server decode (tokens/s) | 51.94 | 58.54 |
| MTP acceptance | 12,058 / 16,226 | 14,929 / 18,228 |

Both models passed eight tasks. Bonsai 2 also passed strongly connected
components. Its transaction store raised `ValueError` on the first write
outside an explicit transaction. Bonsai 2.5 spent the entire 4,096-token
budget on reasoning for both failed tasks and returned empty visible answers.

Bonsai 2.5 decoded 12.7% more tokens per second in this run, generated 19.2%
more completion tokens, and took 5.7% longer across all ten measured
requests. Decode throughput uses the sum of server decode tokens divided by
the sum of server decode time. Request time includes generation and prefill.
The fixed model order produced different initial GPU temperatures (51 °C for
2.5 and 74 °C for 2.0, sampled before starting each container). The timing
difference describes these runs. One sample per task on a development suite
gives limited evidence for broader quality and latency comparisons.

The local evidence is in `results/bonsai-coding-20261130/`. An offline check
verified 118 file hashes, both container identities and the shared server
binary, all 24 requests and their real MTP counters, and the 20 scored outcomes.

## Vision smoke check

A separate Bonsai 2.5 LLM-only container with the same image and CPU BF16
projector passed both OpenAI-compatible vision requests in
[the existing vision test](../../tests/test-vision.py). It identified the red
square and the blue circle. The responses, fixture PNGs, model identity and
server log are under `results/bonsai-25-vision-20261130/`. This smoke check
covers image input compatibility.
