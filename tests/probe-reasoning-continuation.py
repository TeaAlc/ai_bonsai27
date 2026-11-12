#!/usr/bin/env -S python3 -B
"""Independent synthetic assistant-prefix API contract preflight."""
import sys
sys.dont_write_bytecode = True
import argparse
import copy
import json
import shutil
import subprocess
from pathlib import Path
import reasoning_benchmark as bench
from reasoning_continuation import content_request


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--container', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    started_at = bench.utc()
    state = bench.slots(args.base_url)
    bench.atomic_json(root / 'initial-slots.json', state)
    if not state or any(slot.get('is_processing', True) for slot in state):
        raise ValueError('Server not idle; no generation permitted')
    bench.capture(root, args.container, args.base_url, root.name, 1)
    paths = [Path(__file__), bench.ROOT / 'tools/reasoning_continuation.py',
             *[bench.ROOT / name for name in ('tests/reasoning_benchmark.py', 'tests/api_http.py',
                 'tests/benchmark_evidence.py', 'tests/coding_runner.py', 'tools/reasoning_policy.py',
                 'tools/strategic_reasoning.py', 'tools/reasoning_profiles.py',
                 'tools/reasoning_experiments.py', 'tools/reasoning_variants.py')]]
    sources = {str(path.relative_to(bench.ROOT)): bench.digest(path) for path in paths}
    bench.atomic_json(root / 'sources.json', sources)
    for path in paths:
        target = root / 'source-snapshot' / path.relative_to(bench.ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    report = {'kind': 'Synthetic continuation contract only; no benchmark quality or latency claim',
              'status': 'running', 'rows': []}
    try:
        for index, (prompt, prefix) in enumerate((
            ('Compute 237*419. Give only the integer result.', '993'),
            ('Write plus_one(x), returning x+1. Return one Python code block.', '```python\ndef plus_one(x):\n    ret'),
            ('Write label() returning exactly the string Zürich 🦊. Return one Python code block.', '```python\ndef label():\n    return "Zü'),
            ('Copy exactly Zürich 𠮷 🦊, without other text.', 'Zürich 𠮷 '),
        )):
            directory = root / f'case-{index}'
            directory.mkdir()
            outer = {'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content': prompt}],
                     'reasoning_effort': 'medium', 'max_tokens': 544,
                     'temperature': 0, 'seed': 4711, 'cache_prompt': False}
            # This is a declared synthetic prefix, not a falsely measured API
            # attempt. Its token counts only exercise deterministic cap arithmetic.
            synthetic = {'choices': [{'finish_reason': 'length', 'message': {
                'reasoning_content': 'Follow the requested format and finish the answer.', 'content': prefix}}],
                'usage': {'prompt_tokens': 7, 'completion_tokens': 32, 'total_tokens': 39}}
            body = content_request(outer, synthetic)
            bench.atomic_json(directory / 'synthetic-prefix.json', {'measured': False, 'prefix': synthetic})
            bench.atomic_json(directory / 'request.json', body)
            response = bench.post(args.base_url, '/v1/chat/completions', body, 90)
            bench.atomic_json(directory / 'response.json', response)
            if not bench.known_usage(response) or response['choices'][0]['finish_reason'] != 'stop':
                raise ValueError('Synthetic continuation incomplete; no further generation')
            message = response['choices'][0]['message']
            content = message.get('content') or ''
            row = {'case': index, 'prefix': prefix, 'prefix_returned_once': content.startswith(prefix)
                   and content.count(prefix) == 1, 'actual_usage': response['usage'],
                   'returned_content': content, 'returned_reasoning': message.get('reasoning_content')}
            report['rows'].append(row)
            state = bench.slots(args.base_url)
            bench.atomic_json(directory / 'idle-after.json', state)
            if not state or any(slot.get('is_processing', True) for slot in state):
                raise ValueError('Server not confirmed idle; no further generation')
            if not row['prefix_returned_once']:
                raise ValueError('API does not return exactly one complete assistant content prefix')
            if any(tag in content for tag in ('<think>', '</think>', '<|im_start|>', '<|im_end|>')):
                raise ValueError('Structural delimiter leaked in synthetic continuation')
            expected = {0: '99303', 3: 'Zürich 𠮷 🦊'}.get(index)
            if expected is not None and content.strip() != expected:
                raise ValueError('Independent arithmetic/copy contract failed')
        # A real returned length cap is a separate functional check. Its actual
        # first and second usage blocks both count; no synthetic usage is used.
        outer = {'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content':
            'Return one Python code block defining alphabet(), returning a list of all '
            '26 lowercase English letters. Write each letter on a separate source line.'}],
            'reasoning_effort': 'medium', 'max_tokens': 8192, 'temperature': 0,
            'seed': 4711, 'cache_prompt': False}
        first = dict(copy.deepcopy(outer), max_tokens=64, reasoning_budget_tokens=16,
                     reasoning_budget_message='')
        returned = None
        for name in ('real-first', 'real-continued'):
            directory = root / ('case-' + name)
            directory.mkdir()
            body = first if name == 'real-first' else content_request(outer, returned)
            bench.atomic_json(directory / 'request.json', body)
            response = bench.post(args.base_url, '/v1/chat/completions', body, 180)
            bench.atomic_json(directory / 'response.json', response)
            if not bench.known_usage(response):
                raise ValueError('Real-cap request has unknown usage')
            state = bench.slots(args.base_url)
            bench.atomic_json(directory / 'idle-after.json', state)
            if not state or any(slot.get('is_processing', True) for slot in state):
                raise ValueError('Real-cap server idle unconfirmed')
            report['rows'].append({'case': name, 'actual_usage': response['usage'],
                'finish_reason': response['choices'][0]['finish_reason']})
            if name == 'real-first':
                returned = response
                # Validate phase and cap before permitting another generation.
                content_request(outer, returned)
            else:
                content = response['choices'][0]['message'].get('content') or ''
                prefix = returned['choices'][0]['message']['content']
                if (response['choices'][0]['finish_reason'] != 'stop' or not content.startswith(prefix)
                        or content.count(prefix) != 1):
                    raise ValueError('Real-cap continuation failed the full-prefix contract')
                report['real_cap_returned_reasoning'] = response['choices'][0]['message'].get('reasoning_content')
        report['status'] = 'passed'
        report['contract'] = 'Response content includes the reconstructed prefix once; no client concatenation or separator.'
    except Exception as error:
        report['status'] = 'failed'
        report['error'] = f'{type(error).__name__}: {error}'
    finally:
        try:
            logs = subprocess.run(['podman', 'logs', '--timestamps', '--since', started_at,
                                   args.container], capture_output=True, timeout=5, check=True)
            (root / 'server.log').write_bytes(logs.stdout + logs.stderr)
        except Exception as error:
            report['status'] = 'failed'
            report['log_error'] = str(error)
        try:
            if any(bench.digest(bench.ROOT / name) != expected for name, expected in sources.items()):
                raise ValueError('Source changed during preflight')
        except Exception as error:
            report['status'] = 'failed'
            report['source_error'] = str(error)
        try:
            state = bench.slots(args.base_url)
            bench.atomic_json(root / 'final-slots.json', state)
            if not state or any(slot.get('is_processing', True) for slot in state):
                raise ValueError('Final server idle unconfirmed')
        except Exception as error:
            report['status'] = 'failed'
            report['finalization_error'] = str(error)
        unknown, known = [], []
        for path in sorted(root.glob('case-*/request.json')):
            try:
                response = json.loads(path.with_name('response.json').read_text())
                if not bench.known_usage(response):
                    raise ValueError('Unknown actual usage')
                known.append(response['usage']['total_tokens'])
            except Exception:
                unknown.append(str(path.relative_to(root)))
        report['generation_requests_without_validated_usage'] = unknown
        report['known_total_tokens_lower_bound'] = sum(known)
        report['total_tokens'] = None if unknown else sum(known)
        bench.atomic_json(root / 'report.json', report)
        bench.save_index(root, report['status'])
    print(json.dumps(report, indent=2))
    if report['status'] != 'passed':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
