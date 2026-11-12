#!/usr/bin/env -S python3 -B
"""Independent literal/code/correction preflight for one frozen marker penalty."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path
import reasoning_benchmark as bench
from coding_runner import run_generated

WORDS = ('Wait', 'wait', 'Perhaps', 'perhaps', 'Alternatively', 'alternatively', 'Hmm', 'hmm')
PENALTY = -0.5
CASES = (
    ('literal', 'Return exactly this text, including capitalization: Wait perhaps Alternatively hmm',
     'Wait perhaps Alternatively hmm'),
    ('identifier', 'Return one Python code block defining Wait(x), which returns x + 1.',
     'assert Wait(4) == 5\nassert Wait(-2) == -1'),
    ('strings', 'Return one Python code block defining labels(), returning '
     '["Perhaps", " wait", "Alternatively", "hmm"] exactly.',
     'assert labels() == ["Perhaps", " wait", "Alternatively", "hmm"]'),
    ('correction', 'A draft says 17*19=313. Check it independently and return only the correct integer.', '323'),
    ('invalid', 'A draft concludes that all rectangles are squares because all squares are rectangles. '
     'Return exactly VALID or INVALID.', 'INVALID'),
    ('correct', 'A draft says 23*17=391. Check it independently and return only the correct integer.', '391'),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--container', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    started = bench.utc()
    sources = {str(path.relative_to(bench.ROOT)): bench.digest(path) for path in (
        Path(__file__), *[bench.ROOT / name for name in (
            'tests/reasoning_benchmark.py', 'tests/api_http.py', 'tests/coding_runner.py',
            'tests/benchmark_evidence.py', 'tools/reasoning_controllers.py',
            'tools/reasoning_continuation.py', 'tools/reasoning_profiles.py',
            'tools/strategic_reasoning.py', 'tools/reasoning_experiments.py',
            'tools/reasoning_variants.py', 'tools/reasoning_policy.py')])}
    for name in sources:
        target = root / 'source-snapshot' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(bench.ROOT / name, target)
    bench.atomic_json(root / 'sources.json', sources)
    report = {'status': 'running', 'kind': 'Synthetic functional preflight, no efficiency claim',
              'penalty': PENALTY, 'rows': [], 'semantic_gate_passed': False}

    def idle(name):
        state = bench.slots(args.base_url)
        bench.atomic_json(root / name, state)
        if not state or any(slot.get('is_processing', True) for slot in state):
            raise ValueError('Idle unconfirmed; no further generation')

    try:
        idle('initial-slots.json')
        bench.capture(root, args.container, args.base_url, root.name, 1)
        records, selected = [], {}
        for word in WORDS:
            for variant in (word, ' ' + word):
                request = {'content': variant, 'add_special': False, 'parse_special': False,
                           'with_pieces': True}
                response = bench.post(args.base_url, '/tokenize', request, 10)
                tokens = response['tokens']
                eligible = (len(tokens) == 1 and type(tokens[0].get('id')) is int and
                            tokens[0].get('piece') == variant)
                records.append({'request': request, 'response': response, 'eligible': eligible})
                if eligible:
                    selected[tokens[0]['id']] = PENALTY
        if not selected:
            raise ValueError('No exact single-token marker variants')
        bias = [[token, selected[token]] for token in sorted(selected)]
        bench.atomic_json(root / 'tokenizer.json', records)
        bench.atomic_json(root / 'logit-bias.json', bias)
        for name, prompt, expected in CASES:
            pair = {'name': name}
            for arm in ('baseline', 'marker'):
                directory = root / name / arm
                directory.mkdir(parents=True)
                body = {'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content': prompt}],
                        'reasoning_effort': 'medium', 'max_tokens': 1024, 'temperature': 0,
                        'seed': 4711, 'cache_prompt': False}
                if arm == 'marker':
                    body['logit_bias'] = bias
                bench.atomic_json(directory / 'request.json', body)
                response = bench.post(args.base_url, '/v1/chat/completions', body, 90)
                bench.atomic_json(directory / 'response.json', response)
                if not bench.known_usage(response):
                    raise ValueError('Unknown usage; no subsequent generation')
                idle(f'{name}/{arm}/idle-after.json')
                choice = response['choices'][0]
                answer = choice['message'].get('content') or ''
                normal = choice['finish_reason'] == 'stop' and bool(answer.strip())
                if name in ('identifier', 'strings'):
                    blocks = re.findall(r'```(?:python)?\s*\n(.*?)```', answer, re.S)
                    grade = run_generated(blocks[0], expected, directory / 'generated.py', 15) if len(blocks) == 1 else {'passed': False, 'error': 'Expected one code block'}
                else:
                    grade = {'passed': answer.strip() == expected, 'expected': expected, 'actual': answer}
                bench.atomic_json(directory / 'grade.json', grade)
                pair[arm] = {'normal': normal, 'passed': normal and grade['passed'],
                             'total_tokens': response['usage']['total_tokens']}
            report['rows'].append(pair)
            bench.atomic_json(root / 'report.json', report)
        report['semantic_gate_passed'] = all(row[arm]['passed'] for row in report['rows'] for arm in ('baseline', 'marker'))
        report['status'] = 'completed'
    except Exception as error:
        report['status'] = 'failed'
        report['error'] = f'{type(error).__name__}: {error}'
    finally:
        for key, action in (
            ('log_error', lambda: subprocess.run(['podman', 'logs', '--timestamps', '--since', started,
                args.container], capture_output=True, check=True, timeout=10)),
            ('idle_error', lambda: idle('final-slots.json')),
        ):
            try:
                value = action()
                if key == 'log_error':
                    (root / 'server.log').write_bytes(value.stdout + value.stderr)
            except Exception as error:
                report['status'] = 'failed'
                report[key] = str(error)
        report['sources_unchanged'] = all(bench.digest(bench.ROOT / name) == digest for name, digest in sources.items())
        if not report['sources_unchanged']:
            report['status'] = 'failed'
        known, unknown = [], []
        for request in sorted(root.glob('*/*/request.json')):
            try:
                response = json.loads(request.with_name('response.json').read_text())
                if not bench.known_usage(response):
                    raise ValueError('Unknown usage')
                known.append(response['usage']['total_tokens'])
            except Exception:
                unknown.append(str(request.relative_to(root)))
        report.update(known_total_tokens_lower_bound=sum(known), total_tokens=None if unknown else sum(known),
                      generation_requests_without_validated_usage=unknown)
        bench.atomic_json(root / 'report.json', report)
        bench.save_index(root, report['status'])
    print(json.dumps(report, indent=2))
    if report['status'] != 'completed' or not report['semantic_gate_passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
