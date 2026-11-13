"""Grade every software answer after the complete reference inference cohort."""
import sys
sys.dont_write_bytecode = True
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path('/home/codex/develop/bonsai27/source')
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'tests')]
from synthetic_reasoning_suite import grade_software, validate
from coding_runner import run_generated

RAW = Path('/home/codex/develop/bonsai27/results/synthetic-reference-cohort')
review = RAW / 'offline-review'
review.mkdir(exist_ok=False)
answers = []
for policy in ('baseline', 'bounded-delimiter'):
    folder = RAW / policy
    report = json.loads((folder / 'report.json').read_text())
    assert report['status'] == 'completed'
    for row in report['rows']:
        if row['warmup']:
            continue
        response = json.loads((folder / row['artifact'] / 'response.json').read_text())
        answers.append({'response_id': policy + ':' + row['case_id'], 'case_id': row['case_id'],
                        'answer': response['choices'][0]['message'].get('content') or ''})
(review / 'answers.jsonl').write_text(''.join(json.dumps(x) + '\n' for x in answers))
fixture_path = ROOT / 'tests/reasoning-data/synthetic60.json'
fixture = json.loads(fixture_path.read_text())
validate(fixture)
policies = ('baseline', 'bounded-delimiter')
expected = {p + ':' + c['id'] for p in policies for c in fixture['cases']}
if len(answers) != 120 or {a['response_id'] for a in answers} != expected:
    raise ValueError('Incomplete original answers')
for policy in policies:
    report = json.loads((RAW / policy / 'report.json').read_text())
    if report['status'] != 'completed':
        raise ValueError('No partial-cohort grading')

out = review / 'software-evidence'
out.mkdir(exist_ok=False)
files = [fixture_path, ROOT / 'tools/synthetic_reasoning_suite.py', ROOT / 'tests/coding_runner.py']
checksums = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
image = json.loads(subprocess.check_output(['podman', 'image', 'inspect', 'docker.io/library/python:3.12-slim']))[0]
(out / 'grader-image.json').write_text(json.dumps(image, indent=2) + '\n')
(out / 'sources.json').write_text(json.dumps(checksums, indent=2) + '\n')
(out / 'executed-script.py').write_bytes(Path(__file__).read_bytes())
probe = run_generated('def identity(value):\n    return value',
                      'assert identity((1, 2)) == (1, 2)', out / 'preflight.py')
(out / 'preflight.json').write_text(json.dumps(probe, indent=2) + '\n')
if probe.get('passed') is not True:
    raise RuntimeError('Restricted execution infrastructure did not pass trusted preflight')
results = grade_software(fixture, answers, out / 'graded')
software = {p + ':' + c['id'] for p in policies for c in fixture['cases'] if c['domain'] == 'software'}
if len(results) != 40 or {r['response_id'] for r in results} != software:
    raise ValueError('Missing software task result')
for row in results:
    if (not row['functional_result']['passed'] and
            row['functional_result'].get('stderr', '').lstrip().startswith('Error:')):
        raise RuntimeError('Possible container infrastructure failure: retain unknown pending inspection')
for p in files:
    if hashlib.sha256(p.read_bytes()).hexdigest() != checksums[str(p.relative_to(ROOT))]:
        raise ValueError('Grading source changed')
image_after = json.loads(subprocess.check_output(['podman', 'image', 'inspect', 'docker.io/library/python:3.12-slim']))[0]
if image_after['Id'] != image['Id']:
    raise ValueError('Grader image changed')
summary = {'kind': 'offline-private-software-checks-only', 'status': 'completed',
           'grader_image_id': image['Id'], 'sources': checksums,
           'policies': {p: {'tasks': 20, 'passed': sum(r['functional_result']['passed'] for r in results if r['response_id'].startswith(p + ':'))} for p in policies},
           'whole_suite_quality': None,
           'notice': 'Only the20 software cases per arm. All40 prose cases per arm remain independently graded; no whole60 accuracy inferred. No extraction repairs or changes to assertions.'}
(out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
index = {str(p.relative_to(out)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.rglob('*')) if p.is_file()}
(out / 'evidence-index.json').write_text(json.dumps({'status': 'completed', 'files': index}, indent=2) + '\n')
print(json.dumps(summary, indent=2))
