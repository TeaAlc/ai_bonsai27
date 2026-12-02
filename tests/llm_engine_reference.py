#!/usr/bin/env -S python3 -B
"""Frozen requests and streaming measurements for LLM engine reference v1."""
import sys
sys.dont_write_bytecode = True

import argparse
import gzip
import json
import random
import statistics
import time
import urllib.request
from pathlib import Path

from api_http import urlopen
from benchmark_evidence import atomic_json
from reasoning_benchmark import known_usage, post, utc

PROTOCOL = 'llm-engine-reference-v1'
MODEL = 'bonsai2-27b'
DECODE_PROMPTS = (
    'Explain the trade-offs of sorting algorithms with detailed examples.',
    'Write a detailed guide to building a Python arithmetic interpreter.',
    'Describe a staged plan for improving transport in a growing city.',
    'Implement an incremental CSV reader in Python, with tests and edge cases.',
    'Explain strategies for maintaining a collaborative archive across organisations.',
    'Write a guide to debugging a slow Python service, with code examples.',
)


def messages(prompt):
    return [{'role': 'user', 'content': prompt}]


def case(name, group, prompt, cap, warmup=False, codes=None, cache=False):
    return {'id': name, 'group': group, 'warmup': warmup, 'codes': codes,
            'payload': {'model': MODEL, 'messages': messages(prompt), 'temperature': 0,
                        'seed': 4711, 'reasoning_effort': 'medium',
                        'chat_template_kwargs': {'enable_thinking': True},
                        'max_tokens': cap, 'cache_prompt': cache, 'stream': True,
                        'stream_options': {'include_usage': True}}}


def archive_prompt(base, target, label):
    rng = random.Random(f'{PROTOCOL}/{target}/{label}')
    codes = [f'K{rng.randrange(10_000_000, 99_999_999)}' for _ in range(3)]
    prefix = f'Archive {codes[0][-6:]}-{label}. Read this document.\n'
    suffix = 'Return the verification codes for A, B and C in order, separated by spaces. Return only these three codes.'
    rows_count = target // 14
    for _ in range(5):
        rows = [f'Record {i:05d}: common transport archive reference and status noted.\n'
                for i in range(rows_count)]
        for fraction, name, code in ((.92, 'C', codes[2]), (.50, 'B', codes[1]), (.08, 'A', codes[0])):
            rows.insert(int(rows_count * fraction), f'Verification code {name} is {code}.\n')
        prompt = prefix + ''.join(rows) + suffix
        length = len(post(base, '/tokenize', {'content': prompt}, 20)['tokens'])
        if abs(length - target) <= 16:
            return prompt, codes
        rows_count = round(rows_count * target / length)
    raise RuntimeError(f'Cannot construct prompt near {target} tokens')


def make_plan(base):
    decode_warmups = ('Describe how to revise a historical novel in detail.',
                      'Write a tutorial about designing and testing a Python search index.')
    cases = [case(f'decode-{index}', 'decode', prompt, 192, index < 2)
             for index, prompt in enumerate(decode_warmups + DECODE_PROMPTS)]
    for target in (4096, 30400):
        for index in range(5):
            name = f'prefill-{target}-{index}'
            prompt, codes = archive_prompt(base, target, name)
            cases.append(case(name, f'prefill-{target}', prompt, 384, index < 2, codes))
    for index in range(5):
        name = f'cache-4096-{index}'
        prompt, codes = archive_prompt(base, 4096, name)
        cases.append(case(f'{name}-prime', 'cache-prime', prompt, 384, True, codes, True))
        cases.append(case(f'{name}-hit', 'cache-hit', prompt, 384, index < 2, codes, True))
    qualification = []
    for target in (16000, 31400):
        name = f'retrieval-{target}'
        prompt, codes = archive_prompt(base, target, name)
        qualification.append(case(name, name, prompt, 384, codes=codes))
    return {'protocol': PROTOCOL, 'cases': cases, 'qualification': qualification}


def sse_events(response, clock=time.monotonic_ns):
    """Yield each complete SSE data event and its receipt timestamp."""
    lines = []
    for line in response:
        line = line.rstrip(b'\r\n')
        if not line and lines:
            yield clock(), b'\n'.join(lines).decode('utf-8')
            lines.clear()
        if line.startswith(b'data:'):
            line = line[5:]
            lines.append(line.removeprefix(b' '))


def positive_number(value):
    return type(value) in (int, float) and value > 0


def phase_metrics(timings):
    """Preserve llama-server's measured phase denominators and scopes."""
    result = {}
    for phase, prefix in (('prefill', 'prompt'), ('decode', 'predicted')):
        tokens, millis = timings.get(prefix + '_n'), timings.get(prefix + '_ms')
        result[phase] = None
        if phase == 'decode' and type(tokens) is int:
            # The first generated token is sampled from the last prompt batch.
            tokens -= 1
        if type(tokens) is int and tokens > 0 and positive_number(millis):
            result[phase] = {'tokens': tokens, 'seconds': millis / 1000,
                             'tokens_per_second': 1000 * tokens / millis}
    return result


def probe(base, item, directory, timing_adapter):
    body = item['payload']
    atomic_json(directory / 'request.json', body)
    request = urllib.request.Request(base + '/v1/chat/completions', json.dumps(body).encode(),
                                     {'Content-Type': 'application/json', 'Accept': 'text/event-stream'})
    usage, timings, finish, markers = {}, {}, None, {}
    content, reasoning = [], []
    started_at = utc()
    with (directory / 'events.jsonl').open('w', encoding='utf-8') as trace:
        start = time.monotonic_ns()
        with urlopen(request, timeout=180) as response:
            if response.headers.get_content_type() != 'text/event-stream':
                raise ValueError('Expected text/event-stream')
            for received, data in sse_events(response):
                elapsed = (received - start) / 1e9
                trace.write(json.dumps({'seconds': elapsed, 'data': data}) + '\n')
                if elapsed > 180:
                    raise TimeoutError('Streaming request exceeded its deadline')
                if data == '[DONE]':
                    markers['done'] = elapsed
                    break
                frame = json.loads(data)
                if frame.get('error'):
                    raise RuntimeError(f'Stream error in {item["id"]}')
                if frame.get('usage'):
                    usage = frame['usage']
                if frame.get('timings'):
                    timings = frame['timings']
                for choice in frame.get('choices', []):
                    delta = choice.get('delta', {})
                    visible = delta.get('content') or ''
                    thought = delta.get('reasoning_content') or ''
                    if thought or visible:
                        markers.setdefault('first_generated_delta', elapsed)
                        markers['last_generated_delta'] = elapsed
                    if visible.strip():
                        markers.setdefault('first_visible_delta', elapsed)
                    content.append(visible)
                    reasoning.append(thought)
                    if choice.get('finish_reason'):
                        finish = choice['finish_reason']
                        markers['finish'] = elapsed
    text, thought = ''.join(content), ''.join(reasoning)
    errors = []
    if 'done' not in markers or not finish or 'first_generated_delta' not in markers:
        errors.append('incomplete stream')
    if not known_usage({'usage': usage}):
        errors.append('missing or inconsistent usage')
    if not thought.strip():
        errors.append('missing separate reasoning')
    if item['codes'] is not None and (finish != 'stop' or text.split() != item['codes']):
        errors.append('incorrect retrieval')
    if item.get('vision_answer') is not None:
        answer = text.strip().casefold().removesuffix('.')
        if finish != 'stop' or answer != item['vision_answer']:
            errors.append('incorrect image-dependent answer')
    if item['group'] == 'decode':
        words = (thought + ' ' + text).split()
        shingles = list(zip(words, words[1:], words[2:], words[3:]))
        if len(shingles) < 10 or len(set(shingles)) / len(shingles) < .5:
            errors.append('short or repetitive decode')
        if finish != 'length' or usage.get('completion_tokens') != body['max_tokens']:
            errors.append('decode budget not filled')
    cache_count = (timings.get('cache_n', (usage.get('prompt_tokens_details') or {}).get('cached_tokens'))
                   if timing_adapter == 'llama.cpp' else
                   (usage.get('prompt_tokens_details') or {}).get('cached_tokens'))
    cached = cache_count if type(cache_count) is int and cache_count >= 0 else None
    phases = phase_metrics(timings) if timing_adapter == 'llama.cpp' else {'prefill': None, 'decode': None}
    prompt_tokens = usage.get('prompt_tokens', 0)
    if timing_adapter == 'llama.cpp':
        if (cached is None or any(value is None for value in phases.values())
                or timings.get('prompt_n', 0) + (cached or 0) != prompt_tokens
                or timings.get('predicted_n') != usage.get('completion_tokens')):
            errors.append('missing or unreconciled llama.cpp counters')
    if cached and not body['cache_prompt']:
        errors.append('unexpected cache hit')
    if item['group'] == 'cache-prime' and cached is not None and cached > .05 * prompt_tokens:
        errors.append('cache priming unexpectedly reused the document')
    if item['group'] == 'cache-hit' and (cached is None or cached < .90 * prompt_tokens):
        errors.append('cache hit below 90% or unknown')
    target = {'prefill-4096': 4096, 'prefill-30400': 30400, 'cache-hit': 4096,
              'cache-prime': 4096, 'retrieval-16000': 16000, 'retrieval-31400': 31400}.get(item['group'])
    if target and abs(prompt_tokens - target) > 48:
        errors.append('rendered prompt outside the reference band')
    result = {'id': item['id'], 'group': item['group'], 'warmup': item['warmup'],
              'started_at': started_at, 'usage': usage, 'cached_prompt_tokens': cached,
              'timing_adapter': timing_adapter, 'raw_timings': timings, 'phases': phases,
              'markers_seconds': markers, 'finish_reason': finish, 'content': text,
              'reasoning': thought, 'errors': errors}
    atomic_json(directory / 'result.json', result)
    print(f'{directory.parent.name}/{item["id"]} finish={finish} '
          f'prefill={phases["prefill"]} decode={phases["decode"]} errors={errors}', flush=True)
    return result


def run_plan(base, plan, output, timing_adapter, qualify=False):
    cases = plan['cases'] + (plan['qualification'] if qualify else [])
    rows = []
    for item in cases:
        row = probe(base, item, output / item['id'], timing_adapter)
        rows.append(row)
        if item['warmup'] and row['errors']:
            raise RuntimeError(f'Failed warmup or cache priming request: {item["id"]}')
    atomic_json(output / 'report.json', {'passed': all(not row['errors'] for row in rows), 'rows': rows})
    return rows


def summary(rows):
    groups = {}
    for group in dict.fromkeys(row['group'] for row in rows if not row['warmup']):
        selected = [row for row in rows if not row['warmup'] and row['group'] == group]
        metrics = {}
        for name in ('prefill', 'decode', 'first_generated_delta', 'first_visible_delta', 'done'):
            values = [row['phases'][name]['tokens_per_second']
                      if name in row['phases'] and row['phases'][name] else row['markers_seconds'].get(name)
                      for row in selected if not row['errors']]
            known = [number for number in values if number is not None]
            metrics[name] = {'n': len(known), 'median': statistics.median(known) if known else None,
                             'min': min(known, default=None), 'max': max(known, default=None)}
        groups[group] = {'requests': len(selected), 'failed': sum(bool(row['errors']) for row in selected),
                         'metrics': metrics}
    return groups


def read_plan(path):
    with (gzip.open(path, 'rt') if path.suffix == '.gz' else path.open()) as source:
        return json.load(source)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--plan', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--timing-adapter', choices=('llama.cpp', 'none'), default='none')
    parser.add_argument('--qualify', action='store_true')
    args = parser.parse_args()
    plan = read_plan(args.plan)
    if plan['protocol'] != PROTOCOL:
        parser.error('Invalid protocol version')
    args.output.mkdir(parents=True)
    atomic_json(args.output / 'plan.json', plan)
    rows = run_plan(args.base_url.rstrip('/'), plan, args.output, args.timing_adapter, args.qualify)
    atomic_json(args.output / 'summary.json', summary(rows))
    return int(any(row['errors'] for row in rows))


if __name__ == '__main__':
    sys.exit(main())
