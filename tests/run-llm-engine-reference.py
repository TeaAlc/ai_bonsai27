#!/usr/bin/env -S python3 -B
"""Collect identified llama.cpp reference blocks on the WSL2 Blackwell host."""
import sys
sys.dont_write_bytecode = True

import argparse
import fcntl
import json
import os
import signal
import subprocess
import threading
import time
import uuid
from pathlib import Path

from api_http import urlopen
from benchmark_evidence import atomic_json, capture, digest
from llm_engine_reference import MODEL, PROTOCOL, make_plan, messages, read_plan, run_plan, summary
from reasoning_benchmark import RUNTIME_FLAGS, post, save_index, utc

ROOT = Path(__file__).resolve().parents[1]
IMAGE = 'sha256:011a682412ffa20e58ed4c185d62e41bc1d66b2f35b1b1059561f93f89bbf4d8'
MODEL_SHA = '1e33c571a5ce7a9a3e42474d66192923d5a6d77da7fb3a22986dc809522b5685'
VISION_SHA = 'e287342d92332fa3577ed1d42e921dac9370c08da58ba9337fa450f6cc76cfd7'
SMI = '/usr/lib/wsl/lib/nvidia-smi'
AC = Path('/sys/class/power_supply/AC1/online')
GPU_LIMIT = 11600
LOCK = Path('/tmp/bonsai27/blackwell-inference-benchmark.lock')


def command(*args, timeout=30):
    return subprocess.check_output(args, text=True, timeout=timeout).strip()


def gpu_sample():
    fields = 'memory.used,utilization.gpu,temperature.gpu,power.draw,clocks.sm,clocks.mem'.split(',')
    values = command(SMI, '-i', '0', '--query-gpu=' + ','.join(fields),
                     '--format=csv,noheader,nounits', timeout=5).split(',')
    return {'at': utc(), 'host_load': list(os.getloadavg()),
            **dict(zip(fields, (float(value) for value in values), strict=True))}


def monitor(stop, samples, errors):
    while not stop.is_set():
        try:
            sample = gpu_sample()
            samples.append(sample)
            if sample['memory.used'] > GPU_LIMIT or AC.read_text().strip() != '1':
                raise RuntimeError('GPU memory cap or AC power condition changed')
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            errors.append(str(error))
            os.kill(os.getpid(), signal.SIGUSR1)
            return
        stop.wait(1)


def get(base, path):
    with urlopen(base + path, timeout=3) as response:
        return json.load(response)


def wait_ready(base, name):
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        try:
            if get(base, '/health').get('status') == 'ok':
                return
        except OSError:
            pass
        if command('podman', 'inspect', '--format', '{{.State.Running}}', name) != 'true':
            raise RuntimeError('Reference container exited during startup')
        time.sleep(1)
    raise RuntimeError('Readiness deadline exceeded')


def record_identity(directory, name, base, number, image):
    capture(directory, name, base, directory.parent.name, number)
    path = directory / 'identity.json'
    identity = read_plan(path)
    argv = identity['argv']
    flags = {**RUNTIME_FLAGS, '--parallel': '1', '--fit': 'off', '--reasoning-effort': 'medium',
             '--batch-size': '2048', '--ubatch-size': '512'}
    if (identity['image_id'] != image or identity['compute_capability'] != '12.0'
            or identity['models']['--model']['sha256'] != MODEL_SHA
            or identity['models']['--mmproj']['sha256'] != VISION_SHA
            or '--no-mmproj-offload' not in argv
            or any(flag not in argv or argv[argv.index(flag) + 1] != value for flag, value in flags.items())):
        raise RuntimeError('Reference container identity differs from the protocol')
    identity['executable_sha256'] = command('podman', 'exec', name, 'sha256sum',
                                            identity['executable']).split()[0]
    atomic_json(path, identity)
    models = get(base, '/v1/models')
    atomic_json(directory / 'api-models.json', models)
    if MODEL not in {row['id'] for row in models['data']}:
        raise RuntimeError('Reference API model is absent')


def tool_roundtrip(base, directory):
    tool = {'type': 'function', 'function': {'name': 'lookup_inventory',
            'description': 'Look up inventory by SKU.', 'parameters': {'type': 'object',
            'properties': {'sku': {'type': 'string'}}, 'required': ['sku']}}}
    payload = {'model': MODEL, 'temperature': 0, 'seed': 42, 'max_tokens': 256,
               'cache_prompt': False, 'chat_template_kwargs': {'enable_thinking': False},
               'tools': [tool], 'tool_choice': 'required',
               'messages': messages('Call lookup_inventory for B-17. After the tool responds, return only its verification code.')}
    def request(label, body):
        atomic_json(directory / f'{label}-request.json', body)
        response = post(base, '/v1/chat/completions', body, 60)
        atomic_json(directory / f'{label}-response.json', response)
        return response['choices'][0]
    first = request('tool-call', payload)
    calls = first['message'].get('tool_calls') or []
    if len(calls) != 1 or first['finish_reason'] != 'tool_calls':
        raise ValueError('Expected exactly one tool call')
    call = calls[0]
    if (call['function']['name'] != 'lookup_inventory'
            or json.loads(call['function']['arguments']) != {'sku': 'B-17'}):
        raise ValueError('Incorrect lookup call')
    code = 'INV-9XM72'
    assistant = {'role': 'assistant', 'content': first['message'].get('content'), 'tool_calls': calls}
    result = {'role': 'tool', 'tool_call_id': call['id'], 'content': json.dumps({'verification_code': code})}
    second = request('tool-result', {**payload, 'tool_choice': 'none',
                                     'messages': [*payload['messages'], assistant, result]})
    if second['finish_reason'] != 'stop' or (second['message'].get('content') or '').strip() != code:
        raise ValueError('Assistant did not return the tool result verbatim')


def qualify(base, directory, name):
    evidence = directory / 'quality'
    environment = {**os.environ, 'BONSAI_BASE_URL': base, 'BONSAI_TEST_CONTAINER': name,
                   'BONSAI_TEST_SUITE_ID': directory.parent.name, 'BONSAI_TEST_RUN_DIR': str(evidence),
                   'BONSAI_CTX_SIZE': '32000'}
    for label in ('test-quality', 'test-vision'):
        with (directory / f'{label}.log').open('w') as stream:
            subprocess.run([sys.executable, '-B', str(ROOT / 'tests' / f'{label}.py')],
                           env=environment, stdout=stream, stderr=subprocess.STDOUT, timeout=180, check=True)
    tool_roundtrip(base, evidence / 'roundtrip')


def run_trial(root, number, plan, args, image):
    directory = root / f'run-{number}'
    directory.mkdir()
    before = gpu_sample()
    if (before['utilization.gpu'] > 10 or AC.read_text().strip() != '1'
            or command('podman', 'ps', '-q')
            or command(SMI, '--query-compute-apps=pid', '--format=csv,noheader,nounits')):
        raise RuntimeError('Reference measurement requires AC and an idle GPU and Podman')
    name = 'bonsai-reference-' + uuid.uuid4().hex[:12]
    stop, samples, errors = threading.Event(), [], []
    watcher = threading.Thread(target=monitor, args=(stop, samples, errors))
    watcher.start()
    try:
        start = time.monotonic()
        command('podman', 'run', '-d', '--pull=never', '--name', name, '--device', '/dev/dxg',
                '-v', '/usr/lib/wsl:/usr/lib/wsl:ro', '--security-opt', 'label=disable',
                '-p', '127.0.0.1::8080', '-v', f'{args.model_dir.resolve()}:/models:ro',
                '-e', 'BONSAI_IMAGE_ENABLED=0', '-e', 'BONSAI_IMAGE_LLM_ENABLED=1', image,
                '--batch-size', '2048', '--ubatch-size', '512', timeout=60)
        base = 'http://' + command('podman', 'port', name, '8080/tcp')
        wait_ready(base, name)
        readiness = time.monotonic() - start
        record_identity(directory, name, base, number, image)
        if plan is None:
            plan = make_plan(base)
            atomic_json(root / 'plan.json', plan)
        measured = run_plan(base, plan, directory, 'llama.cpp', qualify=number == args.repetitions)
        if any(row['errors'] for row in measured):
            raise RuntimeError(f'Reference trial {number} failed request checks')
        if number == args.repetitions:
            qualify(base, directory, name)
    finally:
        stop.set()
        watcher.join()
        atomic_json(directory / 'gpu.json', {'before': before, 'samples': samples, 'errors': errors})
        if subprocess.run(['podman', 'container', 'exists', name]).returncode == 0:
            try:
                logs = subprocess.run(['podman', 'logs', name], text=True, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, timeout=30, check=True)
                (directory / 'server.log').write_text(logs.stdout)
            finally:
                command('podman', 'stop', '-t', '90', name, timeout=105)
                command('podman', 'rm', name)
    atomic_json(directory / 'summary.json', {'ready_seconds': readiness,
                'peak_global_mib': max(sample['memory.used'] for sample in samples),
                'groups': summary(measured)})
    return plan, measured


def interrupted(signum, _frame):
    raise RuntimeError(f'Reference run interrupted (signal {signum})')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--model-dir', type=Path, default=ROOT / 'models')
    parser.add_argument('--image', default=IMAGE)
    parser.add_argument('--plan', type=Path)
    parser.add_argument('--repetitions', type=int, default=3)
    args = parser.parse_args()
    if args.repetitions < 1:
        parser.error('Repetitions must be positive')
    plan = read_plan(args.plan) if args.plan else None
    if plan and plan['protocol'] != PROTOCOL:
        parser.error('Invalid protocol version')
    image = 'sha256:' + command('podman', 'image', 'inspect', '--format', '{{.Id}}',
                                args.image).removeprefix('sha256:')
    root = args.output.resolve()
    root.mkdir(parents=True)
    atomic_json(root / 'execution.json', {'protocol': PROTOCOL, 'image': image,
        'repetitions': args.repetitions, 'gpu_cap_mib': GPU_LIMIT, 'started_at': utc(),
        'launcher_sha256': digest(Path(__file__)),
        'client_sha256': digest(Path(__file__).with_name('llm_engine_reference.py'))})
    if plan:
        atomic_json(root / 'plan.json', plan)
    signal.signal(signal.SIGUSR1, interrupted)
    signal.signal(signal.SIGTERM, interrupted)
    status, rows = 'failed', []
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    with LOCK.open('a') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            for number in range(1, args.repetitions + 1):
                plan, trial = run_trial(root, number, plan, args, image)
                rows.extend(trial)
            atomic_json(root / 'summary.json', {'protocol': PROTOCOL, 'plan_sha256': digest(root / 'plan.json'),
                        'repetitions': args.repetitions, 'groups': summary(rows), 'qualification': 'passed'})
            status = 'completed'
        finally:
            save_index(root, status)


if __name__ == '__main__':
    main()
