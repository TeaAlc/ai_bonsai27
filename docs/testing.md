# User tests and benchmarks

[Back to README](../README.md). Run commands from the repository root.

## Smoke tests and image generation

Start the desired service mode, wait for `/health` to return HTTP 200, then
follow the [README smoke tests](../README.md#test-the-running-container).
`simple_request.sh` exercises LLM vision without generating an image.
`simple_image_request.sh` generates and saves an image;
`simple_image_benchmark.sh` runs two excluded warmups per shape before three
timed requests, with separate quality renders. See the
[image test scripts](image-generation.md#run-the-two-example-scripts) for
parameters, output files and memory-counter limitations.

## Text conversation benchmark

Both example clients connect directly, ignoring inherited HTTP(S) proxy variables. Connection errors list failures for every resolved IPv4/IPv6 address. For a remote hostname, the server must publish port 8080 on its LAN interface and the firewall must allow access. The project’s `run.sh` publishes on `0.0.0.0` by default. Use the server’s LAN hostname/address in clients, not `0.0.0.0`. A refused IPv4 connection followed by unreachable IPv6 addresses indicates server/network configuration, not an invalid hostname argument.

With a running server, run `simple_text_benchmark.sh`:

```bash
./simple_text_benchmark.sh                 # localhost:8080
./simple_text_benchmark.sh notebook        # notebook:8080
./simple_text_benchmark.sh notebook:8081   # notebook:8081
```

It simulates **20 messages: 10 user prompts and 10 assistant answers**, retaining
all previous user prompts and final answers in each request. The conversation
develops a community library plan. It uses `/v1/chat/completions` with model
`bonsai2-27b`, temperature zero, **thinking enabled**, explicit **`medium`**
reasoning, prompt caching, and up to **4,096 output tokens per answer**, including
reasoning. It verifies nonempty `reasoning_content`, a final answer, and normal
completion for every exchange. Python 3 is the only client dependency.

The target is approximately **16,000 cumulative input + output tokens**, measured
from the API's `usage` fields across the ten requests. Repeated history counts
again on every request. This is not 16k distinct conversation tokens or a test
that fills the entire context window. The script applies the server's chat
template and tokenizer to budget neutral planning notes, adjusts after each
response, and checks that the prompt plus completion allowance fits the
advertised context. Full reasoning and retained history can exceed the target;
a total outside ±5% prints a warning and sets `within_5_percent=false`. Actual
usage is preserved. Failed inference, missing reasoning, empty answers, or
truncation still fail the benchmark and preserve partial evidence.

The standard is exactly **32,000 context tokens** in the image, `run.sh`,
and backend benchmarks. Increase it only when the individual
request needs more room, and check VRAM capacity first. A cumulative total above
16k across ten requests does not itself require a 32k context.

The terminal shows every answer and each request's usage, followed by an
indented summary. `decode_tokens_per_second` uses the server's generation
timings, when available, including reasoning and final-answer tokens;
`output_tokens_per_wall_second` includes HTTP,
template/tokenizer requests, and prompt processing. Missing decode timings
produce `null`, rather than an estimated generation speed.

Thinking-token counts are reported per exchange and in the JSON summary as
`reasoning_tokens`. The script prefers the API's
`usage.completion_tokens_details.reasoning_tokens`. If absent, it uses the
server tokenizer on returned `reasoning_content` without special tokens.
This fallback is marked `reasoning_tokens_are_estimated=true` because decoded
text boundaries may differ from the original generation. Each exchange records
`reasoning_tokens_source`; missing counts remain `null`, including the aggregate
if any exchange lacks a count. Completion-token usage already includes thinking;
do not add `reasoning_tokens` to the usage total again.

Prompt-cache results are printed per exchange and in the JSON summary.
Each exchange prints one compact statistics line, highlighted in bold cyan on
terminals (unless `NO_COLOR` is set); redirected output contains no ANSI escapes.
Message labels use bold yellow for the user and bold green for the assistant;
message text retains the normal terminal color.
For example: `Tokens: 37 in | 85 out (+1483 (est.) reasoning) | Cache: 33 cached + 4 processed; hit rate 89.19% | 12.16s`.
The displayed `out` count excludes reasoning: API completion tokens minus reasoning
tokens. `(est.)` marks retokenized reasoning, so the answer-token difference is
also estimated. If reasoning is unavailable or exceeds completion usage, `out`
is `unknown`. JSON completion usage retains the original API count, including reasoning.
`cached_prompt_tokens` counts reused input tokens, `processed_prompt_tokens`
counts input tokens that required processing, and `cache_hit_rate_percent`
expresses the reused fraction. The total rate is token-weighted:
`100 × sum(cached_prompt_tokens) / sum(prompt_tokens)`, including the first
request. Output tokens are excluded; this is not the percentage of requests
with a cache hit. The server's `timings.cache_n` supplies the counter, with
`usage.prompt_tokens_details.cached_tokens` as a fallback. Each exchange records
`cache_metrics_source`. Missing or invalid counters produce `null`; an
incomplete set of counters also produces a `null` aggregate rather than a
misleading partial rate. `cache_metrics_exchanges` shows how many completed
requests provided valid counters.

`BONSAI_BASE_URL` can select the endpoint (with or without `/v1`); an explicit
hostname argument overrides it. The full transcript, per-request timing and
usage, and summary are saved to a unique JSON file under
`results/text-benchmark/`. Set `BONSAI_BENCHMARK_RESULT=/path/report.json` to
choose the output file. Full API responses, including reasoning, are saved
beside that file under `<report-name>/responses/`, with actual chat requests
under `<report-name>/requests/`. The Python implementation is in
`tests/text_benchmark.py`; the public command stays unchanged. Existing report
paths are rejected rather than overwritten. Reports include a schema version
and `completed`, `failed`, `cancelled`, or `timed-out` status. Failed inference saves the completed exchanges as a
partial report. Start the server separately and wait for `/health` to return
HTTP 200 before benchmarking.

`longcontext.msg` contains exactly 30,000 tokens according to the tested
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
See the [corrected measurement record](../data/research/longcontext-30k-tokens-20261003.json).
Local raw requests, responses, tokenizer outputs, container identities,
checksums, server logs, the frozen benchmark driver, and concurrent GPU samples
are under `results/longcontext-30k-tokens-20261003T170547Z/`.
GPU sampling targeted 200 ms plus query overhead and includes other host GPU
memory; short peaks may be missed. Baseline runs preceded candidate runs,
so this is a scoped single-prompt comparison, not a general performance claim.
The [earlier 30,000-character measurement](../data/research/longcontext-batch-20261003.json)
is retained as historical evidence; its prompt snapshot is in the earlier
raw-results directory, rather than the current `longcontext.msg`.
