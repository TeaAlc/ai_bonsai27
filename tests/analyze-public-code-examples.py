#!/usr/bin/env -S python3 -B
"""Offline public-example checks of archived code; never calls the LLM."""
import sys
sys.dont_write_bytecode = True
import argparse
import datetime
import json
import re
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from reasoning_code_examples import extract_examples
from reasoning_diagnostics import analyze_run, sha
from bounded_coding_runner import run_generated


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + '\n')


def check_run(directory, output):
    diagnostic = analyze_run(directory)
    index = json.loads((directory / 'evidence-index.json').read_text())['files']

    def read(path):
        if str(path.relative_to(directory)) not in index:
            raise ValueError('Unindexed checker input')
        return json.loads(path.read_text())

    report = read(directory / 'report.json')
    rows = []
    for number, row in enumerate(report['rows']):
        if row['warmup'] or row['family'] != 'humaneval':
            continue
        artifact = directory / row['artifact']
        request = read(artifact / 'request.json')
        extracted = extract_examples(request['messages'][-1]['content'])
        response_path = artifact / 'attempt-00/response.json'
        observation = {'case_id': row['case_id'], 'public_examples': extracted,
                       'checked_attempt': 0, 'status': 'unsupported',
                       'sandbox_seconds': None, 'sandbox_result': None,
                       'first_attempt_selected': None, 'recorded_selected_grade': row['passed']}
        if (artifact / 'response.json').exists():
            selected = read(artifact / 'response.json').get('bonsai_controller', {}).get('selected_attempt', 0)
            observation['first_attempt_selected'] = selected == 0
        if not response_path.exists():
            observation['reason'] = 'No returned first attempt'
        elif not extracted['examples']:
            observation['reason'] = 'No supported public examples'
        else:
            response = read(response_path)
            answer = response['choices'][0]['message'].get('content') or ''
            blocks = re.findall(r'```(?:python)?\s*\n(.*?)```', answer, re.S)
            if len(blocks) != 1:
                observation['reason'] = 'Expected exactly one complete Python code block'
            else:
                code = blocks[0]
                assertions = '\n'.join(example['assertion'] for example in extracted['examples'])
                case_output = output / f'case-{number:02d}'
                case_output.mkdir()
                save(case_output / 'input.json', {'public_examples': extracted,
                    'raw_response_sha256': sha(response_path), 'code': code, 'assertions': assertions})
                before = time.monotonic()
                result = run_generated(code, assertions, case_output / 'generated.py', timeout=8)
                observation['sandbox_seconds'] = time.monotonic() - before
                observation['sandbox_result'] = result
                # A failed execution is a public-check rejection, not proof
                # of a mathematical counterexample or of the timeout's cause.
                observation['status'] = 'examples_passed' if result['passed'] else 'execution_rejected'
                save(case_output / 'result.json', observation)
        rows.append(observation)
    return {'run': str(directory), 'raw_index_sha256': diagnostic['evidence_index_sha256'],
            'raw_run_status': report['status'], 'coding_rows': len(rows),
            'supported_prompt_rows': sum(bool(row['public_examples']['examples']) for row in rows),
            'executed_rows': sum(row['sandbox_result'] is not None for row in rows),
            'public_check_rejections': sum(row['status'] == 'execution_rejected' for row in rows),
            'sandbox_seconds': sum(row['sandbox_seconds'] or 0 for row in rows), 'rows': rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, action='append', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    runs = [directory.resolve() for directory in args.run]
    output = args.output.resolve()
    if any(output.is_relative_to(directory) for directory in runs):
        parser.error('Keep derived experiments outside immutable raw runs')
    output.mkdir(parents=True, exist_ok=False)
    image = subprocess.check_output(['podman', 'image', 'inspect',
        'docker.io/library/python:3.12-slim', '--format', '{{.Id}}'], text=True).strip().removeprefix('sha256:')
    for directory in runs:
        analyze_run(directory)
        indexed = json.loads((directory / 'evidence-index.json').read_text())['files']
        if 'grader-image.json' not in indexed:
            raise ValueError('Sandbox image identity was not indexed')
        expected_image = json.loads((directory / 'grader-image.json').read_text())['image_id'].removeprefix('sha256:')
        if image != expected_image:
            raise ValueError('Python sandbox image differs from archived grading image')
    sources = [Path(__file__), ROOT / 'tools/reasoning_code_examples.py',
               ROOT / 'tools/reasoning_diagnostics.py', ROOT / 'tests/bounded_coding_runner.py']
    hashes = {str(path.relative_to(ROOT)): sha(path) for path in sources}
    for path in sources:
        target = output / 'source-snapshot' / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())
    started = time.monotonic()
    warmup = output / 'warmup'
    warmup.mkdir()
    before = time.monotonic()
    result = run_generated('def example(x): return x + 1', 'assert example(1) == 2', warmup / 'generated.py', timeout=8)
    save(warmup / 'result.json', {'excluded': True, 'seconds': time.monotonic() - before, **result})
    if not result['passed']:
        raise ValueError('Excluded sandbox warmup failed')
    summaries = []
    for number, directory in enumerate(runs):
        target = output / f'run-{number:02d}'
        target.mkdir()
        summaries.append(check_run(directory, target))
    if any(sha(ROOT / name) != expected for name, expected in hashes.items()):
        raise ValueError('Checker source changed during experiment')
    report = {'kind': 'Offline public-code-example experiment; no model inference or active policy change',
              'finished_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'sources': hashes, 'sandbox_image_id': image, 'model_tokens': 0,
              'elapsed_seconds_including_excluded_warmup': time.monotonic() - started,
              'limitations': ['Passing supported public examples is not general correctness.',
                  'Checks compare literal results using Python ==; they are not full doctest equivalence.',
                  'Execution rejection includes syntax/runtime errors or timeout, not only assertion counterexamples.',
                  'Archived selected grades are observations and do not select examples or drive execution.',
                  'These offline checks do not measure an active controller or establish its savings.'],
              'runs': summaries}
    save(output / 'report.json', report)
    save(output / 'evidence-index.json', {'files': {str(path.relative_to(output)): sha(path)
        for path in sorted(output.rglob('*')) if path.is_file() and path.name != 'evidence-index.json'}})
    print(json.dumps({**{key: value for key, value in report.items() if key != 'runs'},
        'runs': [{key: value for key, value in run.items() if key != 'rows'} for run in summaries]}, indent=2))


if __name__ == '__main__':
    main()
