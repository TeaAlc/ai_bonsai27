#!/usr/bin/env -S python3 -B
"""Compare Bonsai 2 and 2.5 with ten paired, executable Python tasks."""
import sys
sys.dont_write_bytecode = True

import argparse
import json
import re
import signal
import statistics
import subprocess
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from api_http import urlopen
from benchmark_evidence import atomic_json, capture, digest
from bounded_coding_runner import run_generated
from reasoning_benchmark import RUNTIME_FLAGS, known_usage, post, save_index, telemetry, utc

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / 'tests/reasoning-data/synthetic60.json'
VISION_SHA = 'e287342d92332fa3577ed1d42e921dac9370c08da58ba9337fa450f6cc76cfd7'
MODELS = {
    'bonsai-2.5': ('Ternary-Bonsai-2.5-27B-PTQ1_0-mtp.gguf',
                   'e0fc5f3d47b9c926d52677d303b19df356a2376614b3e1cb9973865fc04ca431',
                   'Ternary-Bonsai-2.5-27B-mmproj-BF16.gguf'),
    'bonsai-2': ('Ternary-Bonsai-2-27B-PTQ1_0-mtp-lean.gguf',
                 '1e33c571a5ce7a9a3e42474d66192923d5a6d77da7fb3a22986dc809522b5685',
                 'Ternary-Bonsai-2-27B-mmproj-BF16.gguf'),
}
GRADER_IMAGE = 'docker.io/library/python:3.12-slim'


def podman(*args):
    return subprocess.check_output(['podman', *args], text=True, timeout=90)


def server_log(name):
    completed = subprocess.run(['podman', 'logs', name], stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, timeout=30)
    return completed.stdout


def api(base, path):
    with urlopen(base + path, timeout=3) as response:
        return json.load(response)


def wait_ready(name, base):
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        try:
            if api(base, '/health').get('status') == 'ok':
                return
        except (OSError, urllib.error.URLError):
            pass
        if podman('inspect', '--format', '{{.State.Running}}', name).strip() != 'true':
            raise RuntimeError('Model server exited during startup')
        time.sleep(1)
    raise RuntimeError('Model server readiness deadline exceeded')


def make_plan(fixture):
    tasks = [row for row in fixture['cases']
             if row['domain'] == 'software' and row['difficulty'] == 'hard']
    warmups = [row for row in fixture['excluded_warmups'] if row['domain'] == 'software']
    if len(tasks) != 10 or len(warmups) != 2 or len({row['id'] for row in tasks + warmups}) != 12:
        raise ValueError('Expected ten hard software tasks and two distinct software warmups')
    return [(case, True) for case in warmups] + [(case, False) for case in tasks]


def check_identity(identity, image, model, model_sha, vision):
    if identity['image_id'] != image:
        raise ValueError('Unexpected server image')
    if identity['models'] != {
        '--model': {'path': '/models/' + model, 'sha256': model_sha},
        '--mmproj': {'path': '/models/' + vision, 'sha256': VISION_SHA},
    }:
        raise ValueError('Unexpected model or projector weights')
    argv = identity['argv']
    for flag, value in {**RUNTIME_FLAGS, '--parallel': '1', '--n-gpu-layers': 'all',
                        '--fit': 'off', '--reasoning-effort': 'medium'}.items():
        if flag not in argv or argv[argv.index(flag) + 1] != value:
            raise ValueError('Unexpected runtime argument ' + flag)
    if '--no-mmproj-offload' not in argv:
        raise ValueError('Expected CPU vision projector')


def request_for(case):
    return {
        'model': 'bonsai2-27b',
        'messages': [{'role': 'user', 'content': case['prompt']}],
        'chat_template_kwargs': {'enable_thinking': True},
        'reasoning_effort': 'medium',
        'max_tokens': 4096,
        'temperature': 0,
        'seed': 4711,
        'cache_prompt': False,
    }


def run_case(base, case, warmup, directory):
    request = request_for(case)
    atomic_json(directory / 'request.json', request)
    started_at = utc()
    start = time.monotonic()
    response = post(base, '/v1/chat/completions', request, 180)
    seconds = time.monotonic() - start
    atomic_json(directory / 'response.json', response)
    if not known_usage(response):
        raise ValueError('Missing or irreconcilable API usage')
    choice = response['choices'][0]
    message = choice['message']
    answer = (message.get('content') or '').strip()
    reasoning = message.get('reasoning_content') or ''
    normal = choice['finish_reason'] == 'stop' and bool(answer and reasoning.strip())
    result = None
    if warmup and not normal:
        raise ValueError('Warmup did not finish with both thinking and visible output')
    if not warmup and normal:
        fenced = re.fullmatch(r'```(?:python|py)?[ \t]*\n(.*?)\n?```', answer, re.S)
        code = fenced.group(1) if fenced else answer
        result = run_generated(code, case['evaluation']['assertions'], directory / 'solution.py')
        if result['returncode'] in (125, 126, 127) and result['failure'] is None:
            raise RuntimeError('Restricted Python container failed to start: ' + result['stderr'])
    row = {'case_id': case['id'], 'warmup': warmup, 'started_at': started_at,
           'seconds': seconds, 'finish_reason': choice['finish_reason'], 'normal_completion': normal,
           'passed': None if warmup else bool(result and result['passed']),
           'usage': response['usage'], 'timings': response.get('timings'), 'execution': result}
    atomic_json(directory / 'result.json', row)
    return row


def run_model(label, suite, image, model_dir, plan):
    model, model_sha, vision = MODELS[label]
    name = label.replace('.', '-') + '-coding-' + uuid.uuid4().hex[:12]
    directory = suite / label
    directory.mkdir()
    if Path('/dev/dxg').exists():
        gpu = ['--device', '/dev/dxg', '-v', '/usr/lib/wsl:/usr/lib/wsl:ro']
    else:
        gpu = ['--device', 'nvidia.com/gpu=all']
    before = time.monotonic()
    stop = threading.Event()
    samples = []
    monitoring = threading.Thread(target=telemetry, args=(stop, samples))
    monitoring.start()
    rows = []
    try:
        podman('run', '-d', '--pull=never', '--name', name, *gpu,
               '--security-opt', 'label=disable', '-p', '127.0.0.1::8080',
               '-v', f'{model_dir}:/models:ro',
               '-e', 'BONSAI_IMAGE_ENABLED=0', '-e', 'BONSAI_IMAGE_LLM_ENABLED=1',
               '-e', 'BONSAI_CTX_SIZE=32000', '-e', 'BONSAI_REASONING_EFFORT=medium',
               '-e', f'BONSAI_MODEL=/models/{model}', '-e', f'BONSAI_MMPROJ=/models/{vision}',
               image)
        base = 'http://' + podman('port', name, '8080/tcp').strip()
        wait_ready(name, base)
        atomic_json(directory / 'startup.json', {'ready_seconds': time.monotonic() - before,
                                                  'models': api(base, '/v1/models')})
        capture(directory, name, base, suite.name, list(MODELS).index(label) + 1)
        identity = json.loads((directory / 'identity.json').read_text())
        check_identity(identity, image, model, model_sha, vision)
        identity['server_sha256'] = podman('exec', name, 'sha256sum', identity['executable']).split()[0]
        atomic_json(directory / 'identity.json', identity)
        print(f'{label} ready on {identity["compute_capability"]}', flush=True)
        for number, (case, warmup) in enumerate(plan):
            artifact = directory / f'{number:02d}-{case["id"].split("/")[-1]}'
            row = run_case(base, case, warmup, artifact)
            rows.append(row)
            status = 'warmup' if warmup else 'pass' if row['passed'] else 'fail'
            print(f'{label} {row["case_id"]}: {status}, {row["seconds"]:.2f}s', flush=True)
    finally:
        stop.set()
        monitoring.join()
        atomic_json(directory / 'gpu-telemetry.json', samples)
        try:
            (directory / 'server.log').write_text(server_log(name))
        finally:
            podman('rm', '-f', '--ignore', name)
    return [row for row in rows if not row['warmup']]


def totals(rows):
    timings = [row['timings'] or {} for row in rows]
    tokens = [timing.get('predicted_n') for timing in timings]
    times = [timing.get('predicted_ms') for timing in timings]
    decode = (1000 * sum(tokens) / sum(times)
              if all(type(value) in (int, float) for value in tokens + times) and sum(times) else None)
    return {
        'passed': sum(row['passed'] for row in rows),
        'normal_completions': sum(row['normal_completion'] for row in rows),
        'completion_tokens': sum(row['usage']['completion_tokens'] for row in rows),
        'request_seconds_total': sum(row['seconds'] for row in rows),
        'request_seconds_median': statistics.median(row['seconds'] for row in rows),
        'server_decode_tokens_per_second': decode,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--model-dir', type=Path, default=ROOT / 'models')
    parser.add_argument('--image', default='localhost/bonsai2-27b:1.8.0')
    args = parser.parse_args()
    plan = make_plan(json.loads(FIXTURES.read_text()))
    model_dir = args.model_dir.resolve()
    for model, _, vision in MODELS.values():
        for filename in (model, vision):
            if not (model_dir / filename).is_file():
                raise FileNotFoundError(model_dir / filename)
    image = podman('image', 'inspect', '--format', '{{.Id}}', args.image).strip()
    image = 'sha256:' + image.removeprefix('sha256:')
    suite = args.output.resolve()
    suite.mkdir(parents=True, exist_ok=False)
    status = 'failed'
    try:
        grader = podman('image', 'inspect', '--format', '{{.Id}}', GRADER_IMAGE).strip()
        atomic_json(suite / 'suite.json', {
            'started_at': utc(), 'grader_image': grader,
            'model_order': list(MODELS), 'expected_image': image,
            'task_fixture_sha256': digest(FIXTURES), 'runner_sha256': digest(Path(__file__)),
            'grader_sha256': digest(ROOT / 'tests/bounded_coding_runner.py'),
            'plan': [{'case_id': case['id'], 'warmup': warmup, 'request': request_for(case),
                      'assertions': case.get('evaluation', {}).get('assertions')}
                     for case, warmup in plan],
        })
        results = {label: run_model(label, suite, image, model_dir, plan) for label in MODELS}
        if podman('image', 'inspect', '--format', '{{.Id}}', GRADER_IMAGE).strip() != grader:
            raise ValueError('Python grader image changed during the comparison')
        pairs = [{'case_id': left['case_id'], 'bonsai-2': left, 'bonsai-2.5': right}
                 for left, right in zip(results['bonsai-2'], results['bonsai-2.5'], strict=True)]
        report = {'status': 'completed', 'finished_at': utc(), 'pairs': pairs,
                  'totals': {label: totals(rows) for label, rows in results.items()}}
        atomic_json(suite / 'report.json', report)
        print(json.dumps(report['totals'], indent=2), flush=True)
        status = 'completed'
    finally:
        save_index(suite, status)


def terminate(signum, _frame):
    raise SystemExit(128 + signum)


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, terminate)
    main()
