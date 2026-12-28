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

Both example clients connect directly, ignoring inherited HTTP(S) proxy variables. Connection errors list failures for every resolved IPv4/IPv6 address. For a remote hostname, the server must publish port 8080 on its LAN interface and the firewall must allow access. The project’s `run.sh` publishes on all IPv4 and IPv6 interfaces by default. Use the server’s LAN hostname/address in clients, not `0.0.0.0`. A refused IPv4 connection followed by unreachable IPv6 addresses indicates server/network configuration, not an invalid hostname argument.

With a running server, run `simple_text_benchmark.sh`:

```bash
./simple_text_benchmark.sh                 # localhost:8080
./simple_text_benchmark.sh notebook        # notebook:8080
./simple_text_benchmark.sh notebook:8081   # notebook:8081
```

It simulates **20 messages: 10 user prompts and 10 assistant answers**, retaining
all previous user prompts and final answers in each request. The conversation
develops a community library plan. For both Bonsai and Neutrino-2 the client
discovers the model through `/v1/models` and sends the same workload to
`/v1/chat/completions` at temperature zero, with **thinking enabled**, explicit **`medium`**
reasoning, prompt caching, and up to **4,096 output tokens per answer**, including
reasoning. It verifies nonempty `reasoning_content`, a final answer, and normal
completion for every exchange. Python 3 is the only client dependency.

For an identified benchmark run, the same driver starts a fresh container
per repetition, records an excluded ten-exchange warmup, then runs the
measured conversation and the quality probes. Set the model selector in
the environment to test Neutrino-2. The benchmark uses LLM-only containers.

```bash
tests/benchmark-backends.sh bonsai localhost/bonsai2-27b:latest 1
BONSAI_LLM_MODEL=neutrino-2 tests/benchmark-backends.sh neutrino localhost/bonsai2-27b:latest 1
```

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

Each exchange and the full report include server-reported prefill tokens,
milliseconds and tokens per second. The aggregate divides the sum of server
prefill tokens by the sum of server prefill times. Cache hits are reported
separately. Missing prefill counters leave the corresponding rate unknown.

The standard is exactly **32,000 context tokens** in the image, `run.sh`,
and backend benchmarks. Increase it only when the individual
request needs more room, and check VRAM capacity first. A cumulative total above
16k across ten requests does not itself require a 32k context.

The terminal shows every answer and each request's usage, followed by an
indented summary. `decode_tokens_per_second` uses the server's generation
timings, including reasoning and final-answer tokens. The aggregate weights
native decode rates by decode duration so it preserves each engine's accounting
for the first generated token. `output_tokens_per_wall_second` includes HTTP,
template/tokenizer requests, and prompt processing. Missing decode timings
produce `null`.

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

## Recorded measurements

See [October 2026 long-context and PQ2 measurements](history/llm-measurements-20261003.md).
These results describe the recorded host and protocol, not a general speed guarantee.
