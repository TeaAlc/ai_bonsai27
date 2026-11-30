#!/usr/bin/env -S python3 -B
"""Run interleaved, warmed SM120 batch experiments on the deployed model."""
import sys
sys.dont_write_bytecode = True

import argparse
import fcntl
import json
import os
import random
import signal
import statistics
import subprocess
import threading
import time
import uuid
from pathlib import Path

from benchmark_evidence import atomic_json, capture, digest
from reasoning_benchmark import ROOT, RUNTIME_FLAGS, known_usage, post, save_index, utc
from api_http import urlopen

SMI = Path('/usr/lib/wsl/lib/nvidia-smi')
AC = Path('/sys/class/power_supply/AC1/online')
MEMORY_CAP = 11600
MODEL_SHA = '1e33c571a5ce7a9a3e42474d66192923d5a6d77da7fb3a22986dc809522b5685'
VISION_SHA = 'e287342d92332fa3577ed1d42e921dac9370c08da58ba9337fa450f6cc76cfd7'
SHORT = (
    'Describe the trade-offs of various sorting algorithms, with several detailed examples.',
    'Write a detailed guide to building a Python interpreter for arithmetic expressions.',
    'Explain how a city can improve its transport network in several stages.',
    'Implement an incremental CSV reader in Python. Explain the edge cases and include tests.',
    'Discuss different strategies to maintain a collaborative archive across organisations.',
    'Write a complete guide to debugging a slow Python service, with code examples.',
)


def cmd(*args, timeout=30):
    return subprocess.check_output(args, text=True, timeout=timeout).strip()


def gpu_state():
    if AC.read_text().strip() != '1':
        raise RuntimeError('External power is required for this comparison')
    fields = 'memory.used,utilization.gpu,temperature.gpu,power.draw,clocks.sm,clocks.mem'
    raw = cmd(str(SMI), '-i', '0', '--query-gpu=' + fields, '--format=csv,noheader,nounits',
              timeout=5)
    values = [float(value) for value in raw.split(',')]
    return dict(zip(fields.split(','), values, strict=True), at=utc())


def monitor(stop, samples, problem):
    while not stop.is_set():
        try:
            sample = gpu_state()
            samples.append(sample)
            if sample['memory.used'] > MEMORY_CAP:
                raise RuntimeError(f'Global GPU memory exceeded {MEMORY_CAP} MiB')
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            problem.append(str(error))
            os.kill(os.getpid(), signal.SIGUSR1)
            return
        stop.wait(1)


def wait_ready(base, name):
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        try:
            with urlopen(base + '/health', timeout=3) as response:
                if json.load(response).get('status') == 'ok':
                    return
        except OSError:
            pass
        if cmd('podman', 'inspect', '--format', '{{.State.Running}}', name) != 'true':
            raise RuntimeError('Server exited during startup')
        time.sleep(1)
    raise RuntimeError('Server readiness deadline exceeded')


def long_prompt(target, sample, base):
    rng = random.Random(73021 + target + sample)
    codes = [f'K{rng.randrange(10000000, 99999999)}' for _ in range(3)]
    def assemble(lines):
        rows = [f'Record {number:05d}: common transport archive reference and status noted.\n'
                for number in range(lines)]
        for fraction, label, code in reversed(list(zip((0.08, 0.50, 0.92), 'ABC', codes))):
            rows.insert(int(lines * fraction), f'Verification code {label} is {code}.\n')
        return (f'Archive batch {target}-{sample}. Read this record list.\n' + ''.join(rows)
                + 'Return the verification codes for A, B, C, in that order, separated by spaces. '
                'Your final answer should contain only the three codes.')
    lines = target // 14
    for _ in range(5):
        prompt = assemble(lines)
        count = len(post(base, '/tokenize', {'content': prompt}, 20)['tokens'])
        if abs(count - target) <= 20:
            return prompt, codes
        lines = round(lines * target / count)
    raise RuntimeError(f'Unable to size prompt near {target} using the real tokenizer')


def request(base, directory, prompt, max_tokens, warmup, group, codes=None):
    payload = {'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content': prompt}],
               'reasoning_effort': 'medium', 'chat_template_kwargs': {'enable_thinking': True},
               'temperature': 0, 'seed': 4711, 'max_tokens': max_tokens, 'cache_prompt': False}
    atomic_json(directory / 'request.json', payload)
    start = time.monotonic()
    response = post(base, '/v1/chat/completions', payload, 240)
    elapsed = time.monotonic() - start
    atomic_json(directory / 'response.json', response)
    choice = response['choices'][0]
    message = choice['message']
    timing = response['timings']
    usage = response['usage']
    if (not known_usage(response) or not timing['predicted_n'] or not timing['prompt_n']
            or timing.get('cache_n') != 0 or timing['prompt_n'] != usage['prompt_tokens']
            or timing['predicted_n'] != usage['completion_tokens']):
        raise RuntimeError('Missing, cached or inconsistent timings')
    answer, reasoning = message.get('content') or '', message.get('reasoning_content') or ''
    if not reasoning.strip():
        raise RuntimeError('Expected enabled reasoning')
    if codes is None:
        words = (reasoning + ' ' + answer).split()
        shingles = list(zip(words, words[1:], words[2:], words[3:]))
        if len(shingles) < 10 or len(set(shingles)) / len(shingles) < 0.5:
            raise RuntimeError('Short or repetitive decode output')
        if usage['completion_tokens'] != max_tokens or choice['finish_reason'] != 'length':
            raise RuntimeError('Expected the fixed decode token budget')
    result = {'group': group, 'warmup': warmup, 'seconds': elapsed,
              'usage': usage, 'timings': timing, 'finish_reason': choice['finish_reason'],
              'retrieval_exact': None if codes is None else
              (answer.split() == codes and choice['finish_reason'] == 'stop'),
              'expected_codes': codes, 'output': [answer, reasoning]}
    atomic_json(directory / 'result.json', result)
    print(f'{directory.parent.name} {directory.name} {timing["prompt_per_second"]:.1f} pp/s '
          f'{timing["predicted_per_second"]:.1f} tg/s retrieval={result["retrieval_exact"]}', flush=True)
    return result


def run_trial(suite, name, number, setting, size, image, model_dir, extended):
    directory = suite / f'{number:02d}-{size}'
    directory.mkdir()
    before = gpu_state()
    if before['utilization.gpu'] > 10 or cmd('podman', 'ps', '-q'):
        raise RuntimeError('GPU utilisation or running containers prevent an idle-host control')
    processes = cmd(str(SMI), '--query-compute-apps=pid', '--format=csv,noheader,nounits')
    if processes:
        raise RuntimeError('A compute process is already using the GPU')
    samples, problem, rows = [], [], []
    stop = threading.Event()
    watcher = threading.Thread(target=monitor, args=(stop, samples, problem))
    watcher.start()
    start = time.monotonic()
    try:
        podman_args = ['podman', 'run', '-d', '--pull=never', '--name', name,
                       '--device', '/dev/dxg', '-v', '/usr/lib/wsl:/usr/lib/wsl:ro',
                       '--security-opt', 'label=disable', '-p', '127.0.0.1::8080',
                       '-v', f'{model_dir}:/models:ro', '-e', 'BONSAI_IMAGE_ENABLED=0',
                       '-e', 'BONSAI_IMAGE_LLM_ENABLED=1', image]
        flag, default_size = ('--ubatch-size', 512) if setting == 'microbatch' else ('--batch-size', 2048)
        if size != default_size:
            podman_args.extend([flag, str(size)])
        cmd(*podman_args, timeout=60)
        base = 'http://' + cmd('podman', 'port', name, '8080/tcp')
        wait_ready(base, name)
        startup = time.monotonic() - start
        capture(directory, name, base, suite.name, number)
        identity = json.loads((directory / 'identity.json').read_text())
        flags = {**RUNTIME_FLAGS, '--parallel': '1', '--reasoning-effort': 'medium', '--fit': 'off'}
        if size != default_size:
            flags[flag] = str(size)
        argv = identity['argv']
        if (identity['image_id'] != image or identity['compute_capability'] != '12.0'
                or '--no-mmproj-offload' not in argv
                or any(flag not in argv or argv[argv.index(flag) + 1] != value
                       for flag, value in flags.items())
                or identity['models']['--model']['sha256'] != MODEL_SHA
                or identity['models']['--mmproj']['sha256'] != VISION_SHA):
            raise RuntimeError('Runtime identity does not match the comparison contract')
        warmups = ('Describe how to write and revise a historical novel in detail.',
                   'Write a tutorial on designing and testing a search index in Python.')
        for sample, prompt in enumerate(warmups + SHORT):
            warmup = sample < 2
            rows.append(request(base, directory / f'decode-{sample}', prompt, 192, warmup, 'decode'))
        for target in (4096, 30400):
            for sample in range(3 if extended else 2):
                prompt, codes = long_prompt(target, sample, base)
                row = request(base, directory / f'prefill-{target}-{sample}',
                              prompt, 384, sample == 0, f'prefill-{target}', codes)
                if abs(row['usage']['prompt_tokens'] - target) > 48:
                    raise RuntimeError('Rendered chat prompt is outside the token budget')
                rows.append(row)
        if extended:
            for target in (16000, 31400):
                prompt, codes = long_prompt(target, 0, base)
                rows.append(request(base, directory / f'retrieval-{target}', prompt, 384,
                                    False, 'qualification', codes))
    finally:
        stop.set()
        watcher.join()
        atomic_json(directory / 'gpu-telemetry.json', {'before': before, 'samples': samples, 'errors': problem})
        try:
            logs = subprocess.run(['podman', 'logs', name], stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, timeout=30)
            (directory / 'server.log').write_text(logs.stdout)
        finally:
            # Sampling stops once an over-budget result interrupts the client.
            # Request handling has a bounded token budget, and stop gives it time to drain.
            if subprocess.run(['podman', 'container', 'exists', name]).returncode == 0:
                cmd('podman', 'stop', '-t', '90', name, timeout=100)
                cmd('podman', 'rm', name)
    measured = [row for row in rows if not row['warmup']]
    median = lambda value, group: statistics.median(
        row['timings'][value] for row in measured if row['group'] == group)
    summary = {'setting': setting, 'size': size, 'startup_seconds': startup,
               'global_peak_mib': max(sample['memory.used'] for sample in samples),
               'decode_tps': median('predicted_per_second', 'decode'),
               'prefill_4096_tps': median('prompt_per_second', 'prefill-4096'),
               'prefill_30400_tps': median('prompt_per_second', 'prefill-30400'),
               'all_needles_exact': all(row['retrieval_exact'] is not False for row in measured),
               'measured': measured}
    atomic_json(directory / 'summary.json', summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    sweep = parser.add_mutually_exclusive_group()
    sweep.add_argument('--microbatch', type=int, nargs='+')
    sweep.add_argument('--batch', type=int, nargs='+')
    parser.add_argument('--extended', action='store_true')
    parser.add_argument('--image', default='localhost/bonsai2-27b:latest')
    args = parser.parse_args()
    setting, sizes = ('batch', args.batch) if args.batch else (
        'microbatch', args.microbatch or [512, 1024, 512, 256, 512])
    if any(size <= 0 for size in sizes):
        parser.error('Batch sizes must be positive')
    suite = args.output.resolve()
    suite.mkdir(parents=True)
    image = 'sha256:' + cmd('podman', 'image', 'inspect', '--format', '{{.Id}}',
                            args.image).removeprefix('sha256:')
    atomic_json(suite / 'plan.json', {'runner_sha256': digest(Path(__file__)), 'image': image,
                                     'setting': setting, 'sizes': sizes, 'gpu_cap_mib': MEMORY_CAP,
                                     'extended': args.extended})
    status = 'failed'
    trials = []
    lock = Path('/tmp/bonsai27/blackwell-inference-benchmark.lock')
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open('a') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            for number, size in enumerate(sizes, 1):
                name = 'bonsai-prefill-' + uuid.uuid4().hex[:12]
                row = run_trial(suite, name, number, setting, size, image, ROOT / 'models', args.extended)
                trials.append(row)
                atomic_json(suite / 'report.json', {'trials': trials})
            status = 'completed'
        finally:
            save_index(suite, status)


def interrupt(signum, _frame):
    raise RuntimeError(f'Experiment interrupted (signal {signum}); inspect telemetry')


if __name__ == '__main__':
    signal.signal(signal.SIGUSR1, interrupt)
    signal.signal(signal.SIGTERM, interrupt)
    main()
