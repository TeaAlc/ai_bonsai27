#!/usr/bin/env -S python3 -B
"""Screen P01 dispatch candidates without replacing the stored reference."""
import sys
sys.dont_write_bytecode = True

import argparse
import base64
import copy
import fcntl
import hashlib
import importlib.util
import re
import signal
import statistics
import struct
import time
import zlib
from pathlib import Path

from llm_engine_reference import case, run_plan

TESTS = Path(__file__).resolve().parent
ROOT = TESTS.parent
spec = importlib.util.spec_from_file_location('reference_runner', TESTS / 'run-llm-engine-reference.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)

IMAGE = 'sha256:6e368e0761d7abd4c548d99707e4080ee75916b0291425dd4ba8f0bc5ff69efa'
SCHEDULE = ((0, 1), (1, 0), (0, 1))
SIZES = {
    'mtp': (128, 256, 512, 1024, 2048, 4096, 8192),
    'prefill': (24, 31, 32, 48, 64, 96, 128, 256, 512, 8192),
    'vision': (224, 256, 320, 384, 640, 896),
}
ENV = {
    'mtp': ({}, {'BONSAI_MTP_SINGLE_PROPOSAL': '1'}),
    'prefill': ({}, {'BONSAI_PTQ_FWHT_MMQ': '0'}),
}
VISION_MOUNT = '/mnt/vision-threads.so'
VISION_ENV = {'LD_PRELOAD': VISION_MOUNT, 'LLAMA_ARG_LOG_VERBOSITY': '4'}


def rendered_tokens(base, payload):
    rendered = runner.post(base, '/apply-template', {
        'messages': payload['messages'],
        'chat_template_kwargs': {'enable_thinking': True, 'reasoning_effort': 'medium'},
    }, 20)['prompt']
    return len(runner.post(base, '/tokenize', {
        'content': rendered, 'add_special': True, 'parse_special': True,
    }, 20)['tokens'])


def text_case(base, mode, size, fixture, index):
    questions = (
        'Explain how to implement a Python CSV parser with streaming inputs and edge cases.',
        'Write a detailed plan for migrating a public library catalog to a new database.',
    ) if mode == 'mtp' else (
        'Explain binary search in detail.',
        'Explain database migrations in detail.',
    )
    question = questions[fixture]
    identifier = f'{mode}-{size}-{fixture}-{index}'
    tag = (' a', ' a', ' b', ' c', ' d')[index]
    cap = 128 if mode == 'mtp' else 96
    item = case(identifier, 'decode', question, cap, warmup=index < 2)
    payload = item['payload']
    count = rendered_tokens(base, payload)
    fill = size - count
    actual = count
    for _ in range(6):
        if fill < 0:
            break
        words = (' note', ' record', ' item', ' entry', ' log', ' detail')
        padding = ''.join(words[i % len(words)] for i in range(max(fill - 1, 0)))
        payload['messages'][0]['content'] = (padding + tag + '\n' if fill else '') + question
        actual = rendered_tokens(base, payload)
        if actual == size:
            return {**item, 'target': size, 'fixture': fixture}
        fill += size - actual
    raise RuntimeError(f'Cannot construct exact {identifier} at decoded size {actual}')


def png(size, fixture):
    def chunk(kind, data):
        return struct.pack('!I', len(data)) + kind + data + struct.pack('!I', zlib.crc32(kind + data))

    fg = bytes((230, 20, 20) if fixture == 0 else (20, 40, 230))
    bg = bytes((255, 255, 255))
    lo, hi = size // 4, size - size // 4
    center = size / 2
    radius = size * .27
    rows = []
    for y in range(size):
        if fixture == 0:
            left, right = (lo, hi) if lo <= y < hi else (0, 0)
        else:
            width = max(radius * radius - (y - center)**2, 0)**.5
            left, right = int(center - width), int(center + width)
        rows.append(b'\x00' + bg * left + fg * (right - left) + bg * (size - right))
    return (b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('!2I5B', size, size, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(b''.join(rows)))
            + chunk(b'IEND', b''))


def make_plan(base, mode, vision_plan, sizes):
    if mode == 'vision':
        # Reuse the qualified questions, seeds and expected answers.
        templates = {row['vision_answer']: row for row in runner.read_plan(vision_plan)['cases']}
        cases = []
        for size in sizes:
            for fixture, answer in enumerate(('red square', 'blue circle')):
                image = png(size, fixture)
                for index in range(5):
                    item = copy.deepcopy(templates[answer])
                    item.update(id=f'vision-{size}-{fixture}-{index}', target=size, fixture=fixture,
                                warmup=index < 2)
                    item['payload']['messages'][0]['content'][0]['image_url']['url'] = (
                        'data:image/png;base64,' + base64.b64encode(image).decode())
                    item['image_sha256'] = hashlib.sha256(image).hexdigest()
                    cases.append(item)
    else:
        cases = [text_case(base, mode, size, fixture, index)
                 for size in sizes for fixture in range(2) for index in range(5)]
    return {'protocol': runner.PROTOCOL, 'cases': cases, 'qualification': []}


def idle():
    quiet = 0
    for _ in range(120):
        ready = (runner.AC.read_text().strip() == '1'
                 and runner.gpu_sample()['utilization.gpu'] <= 6
                 and not runner.command('podman', 'ps', '-q')
                 and not runner.command(runner.SMI, '--query-compute-apps=pid', '--format=csv,noheader,nounits'))
        quiet = quiet + 1 if ready else 0
        if quiet >= 4:
            return
        time.sleep(.5)
    raise RuntimeError('GPU and Podman must remain idle under AC power')


def run(args):
    out = args.output.resolve()
    out.mkdir(parents=True)
    envs = ENV.get(args.mode)
    command, record_identity = runner.command, runner.record_identity
    if args.mode == 'vision':
        hook = args.vision_hook.resolve()
        checksum = runner.digest(hook)
        envs = tuple({**VISION_ENV, 'BONSAI_E19_VISION_THREADS': str(value)} for value in (24, 16))

        def command_with_vision(*argv, **kwargs):
            if argv[:2] == ('podman', 'run'):
                argv = (*argv[:2], '-v', f'{hook}:{VISION_MOUNT}:ro', *argv[2:])
            return command(*argv, **kwargs)

        def record_vision(directory, name, base, number, image, env, *args, **kwargs):
            record_identity(directory, name, base, number, image, env, *args, **kwargs)
            mapped = command('podman', 'exec', name, 'cat', '/proc/1/maps').splitlines()
            live = command('podman', 'exec', name, 'sha256sum', VISION_MOUNT).split()[0]
            if live != checksum or not any(line.endswith(' ' + VISION_MOUNT) for line in mapped):
                raise RuntimeError('Vision interposer identity mismatch')
            runner.atomic_json(directory / 'interposer.json', {'sha256': live, 'environment': env})

        runner.command = command_with_vision
        runner.record_identity = record_vision

    plan_path = out / 'plan.json'

    def execute(base, plan, directory, adapter, qualify):
        if not plan_path.exists():
            runner.atomic_json(plan_path, make_plan(base, args.mode, args.vision_plan, args.sizes))
        active_plan = runner.read_plan(plan_path)
        return run_plan(base, active_plan, directory, adapter, qualify)

    runner.run_plan = execute
    runner.atomic_json(out / 'execution.json', {
        'image': IMAGE, 'mode': args.mode, 'sizes': args.sizes, 'environment': envs, 'schedule': SCHEDULE,
        'head': command('git', 'rev-parse', 'HEAD'), 'started_at': runner.utc(),
        'harness_sha256': runner.digest(Path(__file__)),
        'launcher_sha256': runner.digest(TESTS / 'run-llm-engine-reference.py'),
        'client_sha256': runner.digest(TESTS / 'llm_engine_reference.py'),
        'gpu_cap_mib': runner.GPU_LIMIT,
    })
    for name in ('control', 'variant'):
        (out / name).mkdir()

    status = 'failed'
    try:
        for block, order in enumerate(SCHEDULE, 1):
            for arm in order:
                idle()
                name = ('control', 'variant')[arm]
                print(args.mode, block, name, flush=True)
                trial_args = argparse.Namespace(model_dir=ROOT / 'models', repetitions=4, vision_only=True,
                                                experiment_env=envs[arm])
                runner.run_trial(out / name, block, {'cases': [], 'qualification': []}, trial_args, IMAGE)
        runner.atomic_json(out / 'comparison.json', compare(out, args.mode))
        status = 'completed'
    finally:
        runner.save_index(out, status)


def compare(out, mode):
    plan = runner.read_plan(out / 'plan.json')['cases']
    evidence = {'mode': mode, 'samples': {}, 'peak_global_mib': {}, 'mismatches': []}
    signatures = {}
    for arm in ('control', 'variant'):
        evidence['peak_global_mib'][arm] = []
        for block in range(1, len(SCHEDULE) + 1):
            trial = out / arm / f'run-{block}'
            rows = runner.read_plan(trial / 'report.json')['rows']
            evidence['peak_global_mib'][arm].append(runner.read_plan(trial / 'summary.json')['peak_global_mib'])
            stages = []
            if mode == 'vision':
                logs = (trial / 'server.log').read_text()
                threads = 24 if arm == 'control' else 16
                if logs.count(f'E19: CPU encoder threads inherited=24 actual={threads}') != 1:
                    raise RuntimeError(f'Encoder thread configuration missing in {trial}')
                stages = re.findall(
                    r'Bonsai-Inference image preprocess: (\d+) us.*?'
                    r'Bonsai-Inference Vision encoder: (\d+) us.*?'
                    r'decoding image batch 1/1, n_tokens_batch = (\d+)', logs, re.S)
                if len(stages) != len(rows) or logs.count('Bonsai-Inference Vision encoder:') != len(rows):
                    raise RuntimeError(f'Cannot bind encoder timings to requests in {trial}')
            for index, (item, row) in enumerate(zip(plan, rows, strict=True)):
                if row['id'] != item['id'] or row['errors'] or row['warmup'] != item['warmup']:
                    raise RuntimeError(f'Invalid row {row["id"]} in {trial}')
                if runner.read_plan(trial / row['id'] / 'request.json') != item['payload']:
                    raise RuntimeError(f'Request drift for {row["id"]} in {trial}')
                if mode != 'vision' and row['usage']['prompt_tokens'] != item['target']:
                    raise RuntimeError(f'Unexpected prompt token count for {row["id"]} in {trial}')
                if item['warmup']:
                    continue
                signature = tuple(row[key] for key in ('content', 'reasoning', 'finish_reason', 'usage'))
                if signatures.setdefault(row['id'], signature) != signature:
                    evidence['mismatches'].append({'arm': arm, 'block': block, 'id': row['id']})
                markers = row['markers_seconds']
                timings = row['raw_timings']
                values = {
                    'prefill_tps': row['phases']['prefill']['tokens_per_second'],
                    'prefill_ms': timings['prompt_ms'],
                    'decode_tps': row['phases']['decode']['tokens_per_second'],
                    'ttft_s': markers['first_generated_delta'],
                    'e2e_s': markers['done'],
                    'draft_n': timings.get('draft_n', 0),
                    'draft_accepted': timings.get('draft_n_accepted', 0),
                }
                if mode == 'vision':
                    prep, encoder, image_tokens = map(int, stages[index])
                    values.update(preprocess_ms=prep / 1000, encoder_ms=encoder / 1000, image_tokens=image_tokens)
                fixture = f'{item["target"]}/{item["fixture"]}'
                groups = evidence['samples'].setdefault(fixture, {}).setdefault(arm, {})
                groups.setdefault(str(block), []).append(values)
    evidence['block_medians'] = {
        fixture: {arm: {block: {key: statistics.median(sample[key] for sample in samples)
                                for key in samples[0]}
                        for block, samples in blocks.items()}
                  for arm, blocks in arms.items()}
        for fixture, arms in evidence['samples'].items()}
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('mtp', 'prefill', 'vision'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--sizes', type=int, nargs='+', help='Override the default sweep to reproduce a subset')
    parser.add_argument('--vision-hook', type=Path)
    parser.add_argument('--vision-plan', type=Path)
    args = parser.parse_args()
    args.sizes = args.sizes or SIZES[args.mode]
    if min(args.sizes) <= 0 or len(set(args.sizes)) != len(args.sizes):
        parser.error('Sizes must be positive and unique')
    if args.mode == 'vision' and not (args.vision_hook and args.vision_plan):
        parser.error('Vision requires the reviewed thread interposer and frozen fixture plan')
    signal.signal(signal.SIGUSR1, runner.interrupted)
    signal.signal(signal.SIGTERM, runner.interrupted)
    runner.LOCK.parent.mkdir(parents=True, exist_ok=True)
    with runner.LOCK.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(args)


if __name__ == '__main__':
    main()
