#!/usr/bin/env -S python3 -B
"""One-shot attribution after the failed semantic continuation preflight."""
import sys
sys.dont_write_bytecode = True
import argparse
import ast
import copy
import json
import re
import shutil
import subprocess
from pathlib import Path
import reasoning_benchmark as bench
from reasoning_continuation import content_request


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--container', required=True)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    started = bench.utc()
    paths = [Path(__file__), bench.ROOT / 'tools/reasoning_continuation.py',
             *[bench.ROOT / name for name in (
                 'tests/reasoning_benchmark.py', 'tests/api_http.py', 'tests/coding_runner.py',
                 'tests/benchmark_evidence.py', 'tools/reasoning_profiles.py',
                 'tools/strategic_reasoning.py', 'tools/reasoning_variants.py',
                 'tools/reasoning_experiments.py', 'tools/reasoning_policy.py')]]
    sources = {str(path.relative_to(bench.ROOT)): bench.digest(path) for path in paths}
    for path in paths:
        target = root / 'source-snapshot' / path.relative_to(bench.ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    bench.atomic_json(root / 'sources.json', sources)
    report = {'status': 'running', 'kind': 'Independent functional diagnosis; original semantic gate remains failed',
              'rows': [], 'real_cap_contract': False}

    def idle(name):
        state = bench.slots(args.base_url)
        bench.atomic_json(root / name, state)
        if not state or any(slot.get('is_processing', True) for slot in state):
            raise ValueError('Idle unconfirmed; no subsequent generation')

    def call(name, body):
        directory = root / name
        directory.mkdir()
        bench.atomic_json(directory / 'request.json', body)
        response = bench.post(args.base_url, '/v1/chat/completions', body, 180)
        bench.atomic_json(directory / 'response.json', response)
        if not bench.known_usage(response):
            raise ValueError('Unknown usage; no subsequent generation')
        idle(name + '/idle-after.json')
        return response

    def request(prompt, cap=8192):
        return {'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content': prompt}],
                'reasoning_effort': 'medium', 'max_tokens': cap, 'temperature': 0,
                'seed': 4711, 'cache_prompt': False}

    try:
        idle('initial-slots.json')
        bench.capture(root, args.container, args.base_url, root.name, 1)
        outer = request('Return one Python code block defining alphabet(), returning a list of all '
                        '26 lowercase English letters. Write each letter on a separate source line.')
        first = call('real-first', dict(copy.deepcopy(outer), max_tokens=64,
                     reasoning_budget_tokens=16, reasoning_budget_message=''))
        continued = call('real-continued', content_request(outer, first))
        prefix = first['choices'][0]['message']['content']
        choice = continued['choices'][0]
        content = choice['message'].get('content') or ''
        report['real_cap_contract'] = (choice['finish_reason'] == 'stop' and
            content.startswith(prefix) and content.count(prefix) == 1 and
            not any(tag in content for tag in ('<think>', '</think>', '<|im_start|>', '<|im_end|>')))
        if not report['real_cap_contract']:
            raise ValueError('Real returned-cap full-prefix contract failed')
        # Public synthetic requirement only, evaluated as data without execution.
        blocks = re.findall(r'```(?:python)?\s*\n(.*?)```', content, re.S)
        valid_alphabet = False
        if len(blocks) == 1:
            try:
                tree = ast.parse(blocks[0])
                fn = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                          and node.name == 'alphabet')
                returned = next(node for node in fn.body if isinstance(node, ast.Return))
                valid_alphabet = ast.literal_eval(returned.value) == list('abcdefghijklmnopqrstuvwxyz')
            except (SyntaxError, ValueError, StopIteration):
                pass
        report['real_cap_public_alphabet_requirement'] = valid_alphabet
        previous = bench.ROOT / 'results/strategic-20261112/continuation-preflight'
        report['prior_index_sha256'] = bench.digest(previous / 'evidence-index.json')
        for number, prompt in (
            (2, 'Write label() returning exactly the string Zürich 🦊. Return one Python code block.'),
            (3, 'Copy exactly Zürich 𠮷 🦊, without other text.'),
        ):
            baseline = call(f'unicode-baseline-{number}', request(prompt, 544))
            prior = json.loads((previous / f'case-{number}' / 'response.json').read_text())
            report['rows'].append({'case': number,
                'baseline_content': baseline['choices'][0]['message'].get('content'),
                'prior_continuation_content': prior['choices'][0]['message'].get('content'),
                'baseline_normal': baseline['choices'][0]['finish_reason'] == 'stop'})
        report['status'] = 'completed'
    except Exception as error:
        report['status'] = 'failed'
        report['error'] = f'{type(error).__name__}: {error}'
    finally:
        def capture_logs():
            result = subprocess.run(
                ['podman', 'logs', '--timestamps', '--since', started, args.container],
                capture_output=True, check=True, timeout=5)
            return (root / 'server.log').write_bytes(result.stdout + result.stderr)
        for name, action in (
            ('log_error', capture_logs),
            ('source_error', lambda: all(bench.digest(bench.ROOT / name) == expected
                                         for name, expected in sources.items())),
            ('idle_error', lambda: idle('final-slots.json')),
        ):
            try:
                if action() is False:
                    raise ValueError('Source changed during diagnosis')
            except Exception as error:
                report['status'] = 'failed'
                report[name] = str(error)
        known, unknown = [], []
        for path in sorted(root.glob('*/request.json')):
            try:
                response = json.loads(path.with_name('response.json').read_text())
                if not bench.known_usage(response):
                    raise ValueError('Unknown usage')
                known.append(response['usage']['total_tokens'])
            except Exception:
                unknown.append(str(path.relative_to(root)))
        report.update(known_total_tokens_lower_bound=sum(known), total_tokens=None if unknown else sum(known),
                      generation_requests_without_validated_usage=unknown)
        bench.atomic_json(root / 'report.json', report)
        bench.save_index(root, report['status'])
    print(json.dumps(report, indent=2))
    if report['status'] != 'completed':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
