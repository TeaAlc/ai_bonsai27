#!/usr/bin/env -S python3 -B
"""Run existing runtime QA only after both identified VM references finish."""
import sys
sys.dont_write_bytecode = True
import datetime
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

root = Path('/home/codex/develop/bonsai27/source')
raw = root.parent / 'results/synthetic-reference-cohort'
target = root.parent / 'results/ada-reasoning-runtime-qa'
for policy in ('baseline', 'bounded-delimiter'):
    while True:
        path = raw / policy / 'report.json'
        if path.exists():
            report = json.loads(path.read_text())
            if report['status'] == 'completed':
                break
            if report['status'] not in ('running',):
                raise RuntimeError('Reference incomplete; QA must not overlap or mask its failure')
        time.sleep(15)
    subprocess.run(['python3', '-B', str(root / 'tests/synthetic_reasoning_benchmark.py'),
                    '--audit', str(raw / policy)], cwd=root, check=True)
target.mkdir(exist_ok=False)
summary = dict(kind='excluded-runtime-qa-not-a-benchmark',
               started_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
               status='running', tests=[])
environment = dict(os.environ, PYTHONDONTWRITEBYTECODE='1',
                   BONSAI_BASE_URL='http://127.0.0.1:8090', BONSAI_CTX_SIZE='32000',
                   BONSAI_TEST_RUN_DIR=str(target), BONSAI_TEST_SUITE_ID='mintai-ada-reasoning-20261113',
                   BONSAI_TEST_CONTAINER='bonsai-sm89-controls-functional')
sys.path.insert(0, str(root / 'tests'))
from benchmark_evidence import atomic_json, digest
try:
    # Pull the restricted executor only outside the measured cohort.
    exists = subprocess.run(['podman', 'image', 'exists', 'docker.io/library/python:3.12-slim'])
    if exists.returncode:
        subprocess.run(['podman', 'pull', 'docker.io/library/python:3.12-slim'], check=True)
    image = subprocess.check_output(['podman', 'image', 'inspect', 'docker.io/library/python:3.12-slim'])
    (target / 'code-executor-image.json').write_bytes(image)
    source_names = ('tests/test-api.py', 'tests/test-vision.py', 'tests/test-coding.py',
                    'tests/api_support.py', 'tests/coding_runner.py', 'tests/api_http.py')
    sources = {name: digest(root / name) for name in source_names}
    atomic_json(target / 'sources.json', sources)
    for name in ('test-api.py', 'test-vision.py', 'test-coding.py'):
        tick = time.monotonic()
        with (target / (name + '.log')).open('wb') as stream:
            result = subprocess.run(['python3', '-B', str(root / 'tests' / name)], cwd=root,
                                    env=environment, stdout=stream, stderr=subprocess.STDOUT)
        summary['tests'].append(dict(name=name, exit_code=result.returncode, seconds=time.monotonic()-tick))
        atomic_json(target / 'runtime-qa-summary.json', summary)
    if {name: digest(root / name) for name in source_names} != sources:
        raise RuntimeError('QA sources changed during run')
    summary['status'] = 'passed' if all(row['exit_code'] == 0 for row in summary['tests']) else 'failed'
except Exception as error:
    summary.update(status='incomplete', error=type(error).__name__ + ': ' + str(error))
finally:
    logs = subprocess.run(['podman', 'logs', 'bonsai-sm89-controls-functional'], capture_output=True)
    (target / 'server.log').write_bytes(logs.stdout + logs.stderr)
    if logs.returncode:
        summary.update(status='incomplete', server_log_error=logs.returncode)
    summary['finished_at'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    atomic_json(target / 'runtime-qa-summary.json', summary)
    atomic_json(target / 'qa-index.json', dict(status=summary['status'],
        files={str(path.relative_to(target)): digest(path) for path in sorted(target.rglob('*'))
               if path.is_file() and path.name != 'qa-index.json'}))
print(json.dumps(summary, indent=2), flush=True)
if summary['status'] != 'passed':
    raise SystemExit(1)
