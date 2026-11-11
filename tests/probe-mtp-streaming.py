#!/usr/bin/env -S python3 -B
"""Identified streaming, Unicode coverage and cancellation diagnostics."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
import shutil
import subprocess
import time
import urllib.request
import urllib.error
from pathlib import Path
import reasoning_benchmark as bench


def idle(base, timeout=10):
    deadline = time.monotonic() + timeout
    while True:
        state = bench.slots(base)
        if state and not any(slot.get('is_processing', True) for slot in state):
            return state
        if time.monotonic() >= deadline:
            raise TimeoutError('Server remained busy after stream closure')
        time.sleep(0.1)


def stream(base, body, cancel=False, path='/completion'):
    request = urllib.request.Request(base + path, json.dumps(body).encode(),
                                     {'Content-Type': 'application/json'})
    events = []
    with bench.urlopen(request, timeout=30) as response:
        for line in response:
            if line.startswith(b'data: '):
                data = line[6:].strip()
                if data == b'[DONE]':
                    break
                event = json.loads(data)
                events.append(event)
                if cancel:
                    break
    return events


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--container', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    bench.atomic_json(root / 'initial-slots.json', idle(args.base_url))
    bench.capture(root, args.container, args.base_url, root.name, 1)
    paths = [Path(__file__), *[bench.ROOT / name for name in (
        'tests/reasoning_benchmark.py', 'tests/api_http.py', 'tests/benchmark_evidence.py',
        'tests/coding_runner.py', 'tools/reasoning_policy.py', 'tools/strategic_reasoning.py',
        'tools/reasoning_confidence.py')]]
    sources = {str(path.relative_to(bench.ROOT)): bench.digest(path) for path in paths}
    bench.atomic_json(root / 'sources.json', sources)
    for path in paths:
        target = root / 'source-snapshot' / path.relative_to(bench.ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    rows = []
    report = {'status': 'running', 'kind': 'Functional diagnostics; no timing or quality claim', 'rows': rows}
    try:
        common = {'n_predict': 48, 'temperature': 0, 'seed': 4711, 'cache_prompt': False,
                  'n_probs': 20, 'post_sampling_probs': False, 'return_tokens': True}
        bodies = [dict(common, prompt='A short story about a clockmaker in Zürich:\n'),
                  dict(common, prompt='Print this character: 𠮷\n', grammar='root ::= "𠮷"'),
                  dict(common, prompt='Print this character: 𠮷\n', grammar='root ::= "𠮷"', n_predict=1),
                  dict(common, prompt='Print hello world', grammar='root ::= "hello world"', stop=['ello']),
                  dict(common, prompt='Print hello world', grammar='root ::= "hello world"', stop=['hello world'])]
        for number, body in enumerate(bodies):
            artifact = root / f'{number:02d}'
            bench.atomic_json(artifact / 'request.json', body)
            raw = bench.post(args.base_url, '/completion', body, 30)
            bench.atomic_json(artifact / 'response.json', raw)
            streaming_body = dict(body, stream=True)
            bench.atomic_json(artifact / 'stream-request.json', streaming_body)
            try:
                stream(args.base_url, streaming_body)
                raise ValueError('Probability stream unexpectedly accepted')
            except urllib.error.HTTPError as error:
                rejection = {'status': error.code, 'body': error.read().decode()}
                bench.atomic_json(artifact / 'stream-rejection.json', rejection)
                if error.code not in (400, 501) or 'non-streaming' not in rejection['body']:
                    raise ValueError('Probability stream did not fail explicitly')
            plain = dict(body, n_probs=0)
            bench.atomic_json(artifact / 'plain-request.json', plain)
            ordinary = bench.post(args.base_url, '/completion', plain, 30)
            bench.atomic_json(artifact / 'plain-response.json', ordinary)
            if any(raw[key] != ordinary[key] for key in ('content', 'tokens', 'tokens_predicted', 'stop_type')):
                raise ValueError('Probability reporting changed generation')
            records = raw['completion_probabilities']
            coverage = (len(records) == raw['tokens_predicted'] == len(raw['tokens'])
                        and [record['id'] for record in records] == raw['tokens']
                        and all(len(record['top_logprobs']) == 20 for record in records))
            if not coverage:
                raise ValueError('Raw per-token probability coverage is incomplete')
            if number == 1:
                fragment_records = [record for record in records if record['bytes'] and
                                    bytes(record['bytes']).decode('utf-8', errors='ignore').encode() != bytes(record['bytes'])]
                if len(fragment_records) < 2 or raw['content'] != '𠮷':
                    raise ValueError('Unicode case did not exercise multiple UTF-8 fragment tokens')
            if number == 2:
                if raw['tokens_predicted'] != 1 or not records[0]['bytes']:
                    raise ValueError('Mid-UTF-8 truncation did not preserve its raw record')
                try:
                    bytes(records[0]['bytes']).decode('utf-8')
                except UnicodeDecodeError:
                    pass
                else:
                    raise ValueError('Truncation case did not split UTF-8')
            if number >= 3 and raw['stop_type'] != 'word':
                raise ValueError('Custom stop was not exercised')
            if number >= 3:
                pieces = [bytes(record['bytes']) for record in records]
                emitted = b''.join(pieces)
                stop = body['stop'][0].encode()
                start = emitted.find(stop)
                if start < 0:
                    raise ValueError('Suppressed stop bytes absent from raw records')
                boundaries = []
                offset = 0
                for piece in pieces:
                    offset += len(piece)
                    boundaries.append(offset)
                spans = any(start < edge < start + len(stop) for edge in boundaries)
                if spans != (number == 4):
                    raise ValueError('Stop case did not exercise its declared token boundary')
            # Plain streaming remains supported. Its buffered visible text must
            # agree, even when stop strings or Unicode delay emitted chunks.
            streaming_body = dict(plain, stream=True)
            bench.atomic_json(artifact / 'plain-stream-request.json', streaming_body)
            events = stream(args.base_url, streaming_body)
            bench.atomic_json(artifact / 'stream-events.json', events)
            final = [event for event in events if event.get('stop')]
            tokens = [token for event in events if not event.get('stop') for token in event.get('tokens', [])]
            probabilities = [row for event in events if not event.get('stop')
                             for row in event.get('completion_probabilities', [])]
            same = len(final) == 1 and ''.join(event.get('content', '') for event in events if not event.get('stop')) == raw['content']
            rows.append({'case': ('ascii', 'unicode_split', 'unicode_truncated', 'stop_inside_token', 'stop_across_tokens')[number],
                         'same_plain_stream_visible_text': same,
                         'complete_probability_coverage': coverage,
                         'generated_tokens': raw['tokens_predicted'],
                         'nonstream_probability_entries': len(raw['completion_probabilities']),
                         'stream_emitted_token_ids': len(tokens)})
            if not same:
                report.setdefault('plain_stream_differences', []).append(rows[-1]['case'])
        chat = {'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content':
                'What is 17 * 19? Put only the result on the last line.'}],
                'reasoning_effort': 'medium', 'max_tokens': 4096, 'temperature': 0,
                'seed': 4711, 'cache_prompt': False, 'logprobs': True, 'top_logprobs': 20}
        bench.atomic_json(root / 'chat/request.json', chat)
        raw = bench.post(args.base_url, '/v1/chat/completions', chat, 30)
        bench.atomic_json(root / 'chat/response.json', raw)
        chat_stream = dict(chat, stream=True, stream_options={'include_usage': True})
        bench.atomic_json(root / 'chat/stream-request.json', chat_stream)
        try:
            stream(args.base_url, chat_stream, path='/v1/chat/completions')
            raise ValueError('Chat probability stream unexpectedly accepted')
        except urllib.error.HTTPError as error:
            rejection = {'status': error.code, 'body': error.read().decode()}
            bench.atomic_json(root / 'chat/stream-rejection.json', rejection)
            if error.code not in (400, 501) or 'non-streaming' not in rejection['body']:
                raise ValueError('Chat probability stream did not fail explicitly')
        chat_stream.pop('logprobs')
        chat_stream.pop('top_logprobs')
        bench.atomic_json(root / 'chat/plain-stream-request.json', chat_stream)
        events = stream(args.base_url, chat_stream, path='/v1/chat/completions')
        bench.atomic_json(root / 'chat/stream-events.json', events)
        probabilities = [row for event in events for choice in event.get('choices', [])
                         for row in (choice.get('logprobs') or {}).get('content', [])]
        usage = [event['usage'] for event in events if event.get('usage')]
        complete = len(raw['choices'][0]['logprobs']['content']) == raw['usage']['completion_tokens']
        message = raw['choices'][0]['message']
        for field in ('content', 'reasoning_content'):
            if ''.join(choice.get('delta', {}).get(field, '') or '' for event in events for choice in event.get('choices', [])) != message.get(field, ''):
                raise ValueError('Plain chat stream changed text or reasoning')
        if not usage or usage[-1] != raw['usage']:
            raise ValueError('Plain chat stream changed usage')
        rows.append({'case': 'openai_chat', 'complete_probability_coverage': complete,
                     'same_plain_stream_text_reasoning_usage': True,
                     'generated_tokens': raw['usage']['completion_tokens'],
                     'stream_probability_entries': len(probabilities), 'stream_usage': usage[-1] if usage else None})
        body = dict(common, n_probs=0, n_predict=4096, prompt='Continue counting integers from 1 indefinitely:\n1,', stream=True)
        bench.atomic_json(root / 'cancel/request.json', body)
        events = stream(args.base_url, body, cancel=True)
        bench.atomic_json(root / 'cancel/events.json', events)
        if not events or any(event.get('stop') for event in events):
            raise ValueError('Cancellation did not interrupt an active generation')
        bench.atomic_json(root / 'cancel/idle-after.json', idle(args.base_url))
        recovery = dict(common, n_predict=8, prompt='The sum of2and3is')
        bench.atomic_json(root / 'recovery/request.json', recovery)
        bench.atomic_json(root / 'recovery/response.json', bench.post(args.base_url, '/completion', recovery, 30))
        report['cancellation_and_slot_reuse'] = 'passed'
        report['raw_probability_contract'] = 'passed' if all(row['complete_probability_coverage'] for row in rows) else 'failed'
        report['status'] = 'passed' if report['raw_probability_contract'] == 'passed' and not report.get('plain_stream_differences') else 'failed'
    except Exception as error:
        report['status'] = 'failed'
        report['error'] = f'{type(error).__name__}: {error}'
    finally:
        bench.atomic_json(root / 'final-slots.json', idle(args.base_url))
        logs = subprocess.run(['podman', 'logs', '--timestamps', args.container], capture_output=True, timeout=3, check=True)
        (root / 'server.log').write_bytes(logs.stdout + logs.stderr)
        if any(bench.digest(bench.ROOT / name) != expected for name, expected in sources.items()):
            report['status'] = 'failed'
            report['error'] = 'Diagnostic source changed during run'
        bench.atomic_json(root / 'report.json', report)
        bench.save_index(root, report['status'])
    print(json.dumps(report, indent=2))
    if report['status'] == 'failed':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
