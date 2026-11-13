"""Prepare blinded component reviews or apply frozen isolated software checks."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import importlib.util
import json
import random
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'tools')]
from coding_runner import run_generated
from benchmark_evidence import atomic_json, digest
spec = importlib.util.spec_from_file_location('component', HERE / 'run-final-concision-component.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def answers(directories):
    result = []
    fixture = json.loads((HERE / 'final-concision-component-plan.json').read_text())
    rubrics = json.loads((HERE / 'final-concision-component-rubrics.json').read_text())
    for directory in directories:
        runner.audit(directory)
        if json.loads((directory / 'fixtures.json').read_text()) != fixture:
            raise ValueError('Changed private fixture')
        for name in ('final-concision-component-checks.json', 'final-concision-component-rubrics.json'):
            if digest(HERE / name) != digest(directory / 'source-snapshot' / HERE.relative_to(ROOT) / name):
                raise ValueError('Changed frozen grading input')
        report = json.loads((directory / 'report.json').read_text())
        rows = {row['case_id']: row for row in report['rows'] if not row['warmup']}
        for case in fixture['cases']:
            row = rows[case['id']]
            raw = json.loads((directory / row['artifact'] / 'response.json').read_text())
            answer = raw['choices'][0]['message'].get('content') or ''
            result.append({'response_id': directory.name + ':' + case['id'], 'case': case,
                           'answer': answer, 'normal_finish': row['normal_finish'],
                           'raw_sha256': digest(directory / row['artifact'] / 'response.json')})
    if len({row['response_id'] for row in result}) != len(result):
        raise ValueError('Duplicate response identity')
    return result, rubrics


def prepare(args):
    rows, rubrics = answers(args.runs)
    args.output.mkdir(parents=True, exist_ok=False)
    random.Random(4711).shuffle(rows)
    packet, key = [], []
    for number, row in enumerate(rows):
        if row['case']['domain'] == 'software':
            continue
        review_id = f'review-{number:03d}'
        name = row['case']['id'].split('/')[-1]
        checksum = hashlib.sha256(row['answer'].encode()).hexdigest()
        packet.append({'review_id': review_id, 'prompt': row['case']['prompt'],
                       'answer': row['answer'], 'answer_sha256': checksum,
                       'criteria': rubrics['prose'][name]['criteria']})
        key.append({'review_id': review_id, 'response_id': row['response_id'],
                    'answer_sha256': checksum, 'raw_sha256': row['raw_sha256'],
                    'normal_finish': row['normal_finish']})
    atomic_json(args.output / 'packet.json', {'rules': rubrics['common'], 'items': packet})
    atomic_json(args.output / 'private-key.json', key)
    atomic_json(args.output / 'source-bindings.json', {str(path): digest(path / 'evidence-index.json') for path in args.runs})
    (args.output / 'executed-prepare.py').write_bytes(Path(__file__).read_bytes())
    print(json.dumps({'prose_review_units': len(packet), 'arms': len(args.runs), 'packet_sha256': digest(args.output / 'packet.json')}))


def grade(args):
    rows, rubrics = answers(args.runs)
    args.output.mkdir(parents=True, exist_ok=False)
    checks_path = HERE / 'final-concision-component-checks.json'
    checks = json.loads(checks_path.read_text())['checks']
    image = json.loads(subprocess.check_output(['podman', 'image', 'inspect', 'docker.io/library/python:3.12-slim']))[0]
    atomic_json(args.output / 'grader-image.json', image)
    (args.output / 'executed-grader.py').write_bytes(Path(__file__).read_bytes())
    preflight = run_generated('def identity(x):\n    return x', 'assert identity(2) == 2', args.output / 'preflight.py')
    atomic_json(args.output / 'preflight.json', preflight)
    if not preflight['passed']:
        raise RuntimeError('Trusted restricted preflight failed')
    results = []
    for number, row in enumerate(rows):
        if row['case']['domain'] != 'software':
            continue
        code = row['answer'].strip()
        fenced = code.startswith('```') and code.endswith('```')
        if fenced:
            code = '\n'.join(code.splitlines()[1:-1])
        name = row['case']['id'].split('/')[-1]
        result = run_generated(code, checks[name], args.output / f'{number:03d}.py')
        if not result['passed'] and result.get('stderr', '').lstrip().startswith('Error:'):
            raise RuntimeError('Possible execution infrastructure failure; unknown pending inspection')
        results.append({'response_id': row['response_id'], 'answer': row['answer'],
                        'answer_sha256': hashlib.sha256(row['answer'].encode()).hexdigest(),
                        'raw_sha256': row['raw_sha256'], 'functional_result': result,
                        'normal_finish': row['normal_finish'], 'markdown_fenced': fenced,
                        'manual_criteria': rubrics['software_manual'][name]['criteria'],
                        'manual_scores': None, 'full_pass': None})
    atomic_json(args.output / 'functional-grades.json', results)
    if digest(checks_path) != digest(args.runs[0] / 'source-snapshot' / checks_path.relative_to(ROOT)):
        raise ValueError('Assertions changed during grading')
    after = json.loads(subprocess.check_output(['podman', 'image', 'inspect', 'docker.io/library/python:3.12-slim']))[0]
    if image['Id'] != after['Id']:
        raise ValueError('Grader image changed')
    atomic_json(args.output / 'source-bindings.json', {str(path): digest(path / 'evidence-index.json') for path in args.runs})
    files = {str(path.relative_to(args.output)): digest(path) for path in sorted(args.output.rglob('*')) if path.is_file()}
    atomic_json(args.output / 'evidence-index.json', {'status': 'completed', 'files': files})
    print(json.dumps({'software_outputs': len(results), 'functional_passes': sum(row['functional_result']['passed'] for row in results), 'manual_quality': 'pending'}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'grade'))
    parser.add_argument('--runs', nargs=2, type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    (prepare if args.action == 'prepare' else grade)(args)


if __name__ == '__main__':
    main()
