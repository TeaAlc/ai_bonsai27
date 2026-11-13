"""Apply unchanged synthetic private software checks to one complete candidate."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tests')]
from synthetic_reasoning_suite import grade_software, validate
from coding_runner import run_generated
from synthetic_reasoning_benchmark import audit


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def source_name(path):
    resolved = path.resolve()
    try:
        return str(resolved.relative_to(ROOT))
    except ValueError:
        # Deployment evidence can be a sibling of the source checkout.
        return str(resolved)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('review', type=Path)
    args = parser.parse_args()
    audit_result = audit(args.candidate)
    report = json.loads((args.candidate / 'report.json').read_text())
    policy = 'bounded-punctuation-grace'
    if report['status'] != 'completed' or report['policy'] != policy:
        raise ValueError('Requires complete candidate; no partial grading')
    fixture_path = ROOT / 'tests/reasoning-data/synthetic60.json'
    fixture = json.loads(fixture_path.read_text())
    validate(fixture)
    if json.loads((args.candidate / 'fixtures.json').read_text()) != fixture:
        raise ValueError('Current private checks differ from frozen candidate fixture')
    answers_path = args.review / 'answers.jsonl'
    answers = [json.loads(line) for line in answers_path.read_text().splitlines() if line.strip()]
    expected = {policy + ':' + row['id'] for row in fixture['cases']}
    if len(answers) != 60 or {row['response_id'] for row in answers} != expected:
        raise ValueError('Missing full60 answer coverage')
    measured = {row['case_id']: row for row in report['rows'] if not row['warmup']}
    if len(measured) != 60:
        raise ValueError('Missing measured response coverage')
    for answer in answers:
        if answer['response_id'] != policy + ':' + answer['case_id']:
            raise ValueError('Response and case identity mismatch')
        row = measured[answer['case_id']]
        raw = json.loads((args.candidate / row['artifact'] / 'response.json').read_text())
        original = raw['choices'][0]['message'].get('content') or ''
        if answer['answer'] != original:
            raise ValueError('Grading answer differs from retained original response')
    output = args.review / 'software-evidence'
    output.mkdir(exist_ok=False)
    paths = [fixture_path, ROOT / 'tools/synthetic_reasoning_suite.py', ROOT / 'tests/coding_runner.py',
             answers_path, args.candidate / 'evidence-index.json']
    sources = {source_name(path): sha(path) for path in paths}
    image = json.loads(subprocess.check_output(['podman', 'image', 'inspect', 'docker.io/library/python:3.12-slim']))[0]
    save(output / 'sources.json', sources)
    save(output / 'grader-image.json', image)
    (output / 'executed-script.py').write_bytes(Path(__file__).read_bytes())
    preflight = run_generated('def identity(value):\n    return value',
                              'assert identity((1, 2)) == (1, 2)', output / 'preflight.py')
    save(output / 'preflight.json', preflight)
    if preflight.get('passed') is not True:
        raise RuntimeError('Restricted execution infrastructure failed trusted preflight')
    results = grade_software(fixture, answers, output / 'graded')
    expected_software = {policy + ':' + row['id'] for row in fixture['cases'] if row['domain'] == 'software'}
    if len(results) != 20 or {row['response_id'] for row in results} != expected_software:
        raise ValueError('Missing software coverage')
    for row in results:
        result = row['functional_result']
        if not result['passed'] and result.get('stderr', '').lstrip().startswith('Error:'):
            raise RuntimeError('Possible infrastructure failure; preserve unknown pending inspection')
    if any(sha(path) != sources[source_name(path)] for path in paths):
        raise ValueError('Changed source or evidence during grading')
    image_after = json.loads(subprocess.check_output(['podman', 'image', 'inspect', 'docker.io/library/python:3.12-slim']))[0]
    if image['Id'] != image_after['Id']:
        raise ValueError('Grader image changed')
    summary = {'kind': 'offline-private-software-checks-only', 'status': 'completed',
        'execution_audit': audit_result,
        'policy': policy, 'tasks': 20, 'passed': sum(row['functional_result']['passed'] for row in results),
        'grader_image_id': image['Id'], 'whole_suite_quality': None,
        'notice': 'Unchanged assertions and extraction. Twenty software tasks only; prose quality separate.'}
    save(output / 'summary.json', summary)
    files = {str(path.relative_to(output)): sha(path) for path in sorted(output.rglob('*')) if path.is_file()}
    save(output / 'evidence-index.json', {'status': 'completed', 'files': files})
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
