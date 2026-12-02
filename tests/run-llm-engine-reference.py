#!/usr/bin/env -S python3 -B
"""Collect identified llama.cpp reference blocks on the WSL2 Blackwell host."""
import sys
sys.dont_write_bytecode = True

import argparse
import base64
import fcntl
import hashlib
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
BONSAI_25_MODEL_SHA = 'e0fc5f3d47b9c926d52677d303b19df356a2376614b3e1cb9973865fc04ca431'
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


def record_identity(directory, name, base, number, image, experiment_env,
                    model_sha=MODEL_SHA, experimental=False, check_mode=False):
    capture(directory, name, base, directory.parent.name, number)
    path = directory / 'identity.json'
    identity = read_plan(path)
    argv = identity['argv']
    flags = {**RUNTIME_FLAGS, '--parallel': '1', '--fit': 'off', '--reasoning-effort': 'medium',
             '--batch-size': '2048', '--ubatch-size': '512'}
    container_env = identity['container']['Config']['Env']
    if (identity['image_id'] != image or identity['compute_capability'] != '12.0'
            or identity['models']['--model']['sha256'] != model_sha
            or identity['models']['--mmproj']['sha256'] != VISION_SHA
            or '--no-mmproj-offload' not in argv
            or 'GGML_CUDA_BATCH_INVARIANT=1' not in container_env
            or any(f'{key}={value}' not in container_env for key, value in experiment_env.items())
            or any(flag not in argv or argv[argv.index(flag) + 1] != value for flag, value in flags.items())):
        raise RuntimeError('Reference container identity differs from the protocol')
    if check_mode:
        expected = '/opt/bonsai/experimental/sm120/' if experimental else '/opt/bonsai/blackwell-source/'
        if not identity['executable'].startswith(expected):
            raise RuntimeError(f'Unexpected executable for the selected mode: {identity["executable"]}')
    identity['executable_sha256'] = command('podman', 'exec', name, 'sha256sum',
                                            identity['executable']).split()[0]
    maps = command('podman', 'exec', name, 'cat', '/proc/1/maps')
    library_root = str(Path(identity['executable']).parent.parent / 'lib') + '/'
    shared_root = str(Path(identity['executable']).parents[2] / 'shared-libs') + '/'
    paths = sorted({part for line in maps.splitlines()
                    for part in line.split(maxsplit=5)[5:]
                    if part.startswith((library_root, shared_root)) and '.so' in Path(part).name})
    if not any('/libggml-cuda.so' in path for path in paths):
        raise RuntimeError('No CUDA backend library mapped from the selected runtime')
    hashes = command('podman', 'exec', name, 'sha256sum', *paths)
    identity['loaded_backend_libraries'] = {
        entry.split(maxsplit=1)[1]: entry.split(maxsplit=1)[0] for entry in hashes.splitlines()
    }
    status = command('podman', 'exec', name, 'cat', '/proc/1/status')
    identity['process_status_before_workload'] = status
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
        experiment_env = getattr(args, 'experiment_env', {})
        experimental = getattr(args, 'experimental', False)
        bonsai_25 = getattr(args, 'model_generation', '2') == '2.5'
        environment_args = [argument for key, value in experiment_env.items()
                            for argument in ('-e', f'{key}={value}')]
        command('podman', 'run', '-d', '--pull=never', '--name', name, '--device', '/dev/dxg',
                '-v', '/usr/lib/wsl:/usr/lib/wsl:ro', '--security-opt', 'label=disable',
                '-p', '127.0.0.1::8080', '-v', f'{args.model_dir.resolve()}:/models:ro',
                '-e', 'BONSAI_IMAGE_ENABLED=0', '-e', 'BONSAI_IMAGE_LLM_ENABLED=1', *environment_args, image,
                *(['--experimental'] if experimental else []),
                '--batch-size', '2048', '--ubatch-size', '512', timeout=60)
        base = 'http://' + command('podman', 'port', name, '8080/tcp')
        wait_ready(base, name)
        readiness = time.monotonic() - start
        record_identity(directory, name, base, number, image, experiment_env,
                        BONSAI_25_MODEL_SHA if bonsai_25 else MODEL_SHA, experimental,
                        check_mode=bonsai_25 or experimental)
        if plan is None:
            plan = make_plan(base)
            atomic_json(root / 'plan.json', plan)
        measured = run_plan(base, plan, directory, 'llama.cpp', qualify=number == args.repetitions)
        if any(row['errors'] for row in measured):
            raise RuntimeError(f'Reference trial {number} failed request checks')
        if number == args.repetitions and not args.vision_only:
            qualify(base, directory, name)
    finally:
        stop.set()
        watcher.join()
        atomic_json(directory / 'gpu.json', {'before': before, 'samples': samples, 'errors': errors})
        if subprocess.run(['podman', 'container', 'exists', name]).returncode == 0:
            try:
                status = subprocess.run(['podman', 'exec', name, 'cat', '/proc/1/status'],
                                        text=True, capture_output=True, timeout=15)
                if status.returncode == 0:
                    (directory / 'process-status.txt').write_text(status.stdout)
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
    parser.add_argument('--model-generation', choices=('2', '2.5'), default='2')
    parser.add_argument('--experimental', action='store_true',
                        help='Select the packaged Blackwell experimental engine')
    plans = parser.add_mutually_exclusive_group()
    plans.add_argument('--plan', type=Path)
    plans.add_argument('--vision-plan', type=Path)
    parser.add_argument('--repetitions', type=int, default=3)
    parser.add_argument('--experiment-concat', choices=('0', 'prefill'))
    parser.add_argument('--experiment-disable-fwht-mmq', action='store_true')
    parser.add_argument('--experiment-single-proposal', action='store_true')
    args = parser.parse_args()
    args.experiment_env = {}
    if args.experiment_concat is not None:
        args.experiment_env['BONSAI_CONCAT_TRANSPOSE'] = args.experiment_concat
    if args.experiment_disable_fwht_mmq:
        args.experiment_env['BONSAI_PTQ_FWHT_MMQ'] = '0'
    if args.experiment_single_proposal:
        args.experiment_env['BONSAI_MTP_SINGLE_PROPOSAL'] = '1'
    if args.repetitions < 1:
        parser.error('Repetitions must be positive')
    plan = read_plan(args.plan) if args.plan else None
    if plan and plan['protocol'] != PROTOCOL:
        parser.error('Invalid protocol version')
    args.vision_only = args.vision_plan is not None
    if args.vision_plan:
        vision = read_plan(args.vision_plan)
        if vision.get('protocol') != 'bonsai-inference-vision-v1':
            parser.error('Invalid vision protocol version')
        for item in vision['cases']:
            data_url = item['payload']['messages'][0]['content'][0]['image_url']['url']
            encoded = data_url.removeprefix('data:image/png;base64,')
            image_bytes = base64.b64decode(encoded, validate=True)
            if hashlib.sha256(image_bytes).hexdigest() != item['image_sha256']:
                parser.error('Image fixture checksum differs')
        plan = {'protocol': PROTOCOL, 'cases': vision['cases'], 'qualification': []}
        ids = [row['id'] for row in plan['cases']]
        if len(ids) != len(set(ids)):
            parser.error('Duplicate request identifiers')
    image = 'sha256:' + command('podman', 'image', 'inspect', '--format', '{{.Id}}',
                                args.image).removeprefix('sha256:')
    root = args.output.resolve()
    root.mkdir(parents=True)
    atomic_json(root / 'execution.json', {'protocol': PROTOCOL, 'image': image,
        'model_generation': args.model_generation, 'experimental': args.experimental,
        'repetitions': args.repetitions, 'gpu_cap_mib': GPU_LIMIT, 'started_at': utc(),
        'experiment_env': args.experiment_env, 'launcher_sha256': digest(Path(__file__)),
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
                        'repetitions': args.repetitions, 'groups': summary(rows),
                        'qualification': 'not_run' if args.vision_only else 'passed'})
            status = 'completed'
        finally:
            save_index(root, status)


if __name__ == '__main__':
    main()
