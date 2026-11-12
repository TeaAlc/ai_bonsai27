#!/usr/bin/env -S python3 -B
"""Independent single-layer plan-style steering pilot with owned container restoration."""
import sys
sys.dont_write_bytecode = True
import argparse
import copy
import datetime
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from benchmark_evidence import atomic_json, capture, finalize, digest
from reasoning_synthetic import CASES, WARMUPS, assess, idle_state, post, known_usage
from capture_reasoning_vector import execute, OWNER

NAME = 'bonsai-control-vector-pilot'
BASE = 'http://127.0.0.1:8090'
EXPECTED_IMAGE = '0cdcf389527b92782825c555ca45ce2e04a4e3e447c23c23c832d8a48c23013a'
ARMS = [('baseline', None, True), ('zero', 0, True),
        ('scale-0.25', 0.25, True)]


def wait_idle(deadline):
    while time.monotonic() < deadline:
        try:
            state, idle = idle_state(BASE)
            if idle:
                return state
        except Exception:
            pass
        time.sleep(1)
    raise TimeoutError('Server did not become idle before the deadline')


def remove_owned(receipt):
    if not receipt.exists():
        absent = subprocess.run(['podman', 'container', 'exists', NAME], capture_output=True, timeout=10)
        if absent.returncode != 1:
            raise RuntimeError('Missing ownership receipt and container absence is not confirmed')
        return
    identifier = receipt.read_text().strip()
    if not re.fullmatch('[0-9a-f]{64}', identifier):
        raise RuntimeError('Invalid owned container receipt')
    subprocess.run(['podman', 'rm', '--force', identifier], capture_output=True, timeout=30)
    absent = subprocess.run(['podman', 'container', 'exists', identifier], capture_output=True, timeout=10)
    if absent.returncode != 1:
        raise RuntimeError('Owned container removal was not confirmed')


def semantic(response):
    choice = response['choices'][0]
    return dict(finish=choice['finish_reason'], message=choice['message'],
                usage=response['usage'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    source = args.capture.resolve()
    vector = source / 'compact-direction.gguf'
    extraction = json.loads((source / 'report.json').read_text())
    if extraction['status'] != 'completed' or digest(vector) != extraction['vector_sha256']:
        raise ValueError('A successful checksum-bound capture is required')
    ratio = extraction['capture']['direction_norm'] / extraction['capture']['mean_positive_norm']
    if not 0 < ratio or 0.25 * ratio > 0.10:
        raise ValueError('Preregistered maximum perturbation norm ratio exceeded')
    state, idle = idle_state(BASE)
    if not idle:
        raise RuntimeError('Original owner must be idle')
    owner = json.loads(execute(['podman', 'inspect', OWNER]))[0]
    if owner['Image'].removeprefix('sha256:') != EXPECTED_IMAGE:
        raise ValueError('Research image identity changed')
    if owner['Id'] != extraction['owner_container_id']:
        raise ValueError('Original container identity changed since capture')
    absent = subprocess.run(['podman', 'container', 'exists', NAME], capture_output=True)
    if absent.returncode != 1:
        raise RuntimeError('Pilot owner exists or engine state is unknown')
    original = json.loads((ROOT / 'results/strategic-20261112/independent-native-end-pilot/identity.json').read_text())
    if original['container_id'] != owner['Id']:
        raise ValueError('Baseline server argument provenance does not match the owner')
    server = original['argv']
    directory = args.output.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(vector, directory / vector.name)
    atomic_json(directory / 'capture-provenance.json', extraction)
    atomic_json(directory / 'original-owner.json', dict(container_id=owner['Id'], image=owner['Image'], argv=server, initial_slots=state))
    paths = [Path(__file__), ROOT / 'tools/capture_reasoning_vector.py', ROOT / 'tools/reasoning_synthetic.py']
    paths += [ROOT / 'tests' / name for name in ('reasoning_benchmark.py', 'api_http.py', 'coding_runner.py', 'benchmark_evidence.py')]
    hashes = {str(path.relative_to(ROOT)): digest(path) for path in paths}
    for path in paths:
        target = directory / 'source-snapshot' / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    atomic_json(directory / 'sources.json', hashes)
    atomic_json(directory / 'plan.json', dict(experiment='activation', cases=CASES, arms=[(name, dict(scale=scale, mtp=mtp)) for name, scale, mtp in ARMS],
        direction_sha256=digest(vector), layer_zero_based=24, raw_direction_relative_norm=ratio,
        relative_norm_by_scale={'0.25': ratio * 0.25, '0.5-blocked-before-generation': ratio * 0.5}, deadline_seconds=1180,
        scope='Synthetic plan-style direction; not isolated brevity and not an ASC reproduction',
        zero_gate='Exact final and reasoning text, finish reason and usage equal to disabled baseline for all twelve cases',
        mtp_gate='Scale 0.25 MTP disabled/enabled exact text and usage equality on three independent family warmups; no speed claim for these probes',
        selection='At least 20% measured P+C saving, all normal, no losses on baseline-correct cases, no visible think tags; minimum cost wins. Fresh confirmation required.'))
    started = time.monotonic()
    deadline = started + 1180
    rows, saved = [], {}
    stopped = False
    receipt = None
    status, error = 'failed', None
    mtp_reference = {}
    try:
        execute(['podman', 'stop', '--time', '30', OWNER], timeout=45)
        stopped = True
        # MTP off/on are a functional check only. Production defaults stay MTP2.
        configurations = ARMS + [('mtp-off-functional', 0.25, False)]
        for arm, scale, mtp in configurations:
            if deadline - time.monotonic() < 90:
                raise TimeoutError('Insufficient remaining pilot budget for another configuration')
            arm_dir = directory / arm
            arm_dir.mkdir()
            receipt = arm_dir / 'container.cid'
            argv = copy.deepcopy(server)
            if scale is not None:
                argv += ['--control-vector-scaled', f'/experiment/{vector.name}:{scale}', '--control-vector-layer-range', '24', '24']
            if not mtp:
                argv[argv.index('--spec-type') + 1] = 'none'
            command = ['podman', 'run', '-d', '--pull=never', '--cidfile', str(receipt), '--name', NAME,
                '--device', '/dev/dxg', '--volume=/usr/lib/wsl:/usr/lib/wsl:ro',
                '-v', str(ROOT / 'models') + ':/models:ro', '-v', str(directory) + ':/experiment:ro',
                '--publish', '127.0.0.1:8090:8080', '--security-opt', 'label=disable',
                '-e', 'NVIDIA_DRIVER_CAPABILITIES=compute,utility',
                '-e', 'LD_LIBRARY_PATH=/opt/bonsai/blackwell-source/lib:/usr/local/cuda/lib64:/usr/lib/wsl/lib',
                '--entrypoint', argv[0], owner['Image']] + argv[1:]
            atomic_json(arm_dir / 'launch.json', dict(command=command))
            before = time.monotonic()
            execute(command, timeout=30)
            state = wait_idle(min(deadline - 20, time.monotonic() + 90))
            atomic_json(arm_dir / 'startup.json', dict(seconds=time.monotonic() - before, excluded=True, initial_slots=state))
            capture(arm_dir, NAME, BASE, directory.name, 1)
            plan = [(case, True) for case in WARMUPS for _ in range(2)]
            if mtp:
                plan += [(case, False) for case in CASES]
            for number, (case, warmup) in enumerate(plan):
                left = deadline - time.monotonic()
                if left < 35:
                    raise TimeoutError('Independent activation screen deadline reached')
                artifact = arm_dir / f'{number:02d}'
                artifact.mkdir()
                state, idle = idle_state(BASE)
                atomic_json(artifact / 'slots.json', state)
                if not idle:
                    raise RuntimeError('Nonempty idle slots required before every request')
                request = dict(model='bonsai2-27b', messages=[dict(role='user', content=case['prompt'])],
                    reasoning_effort='medium', max_tokens=8192, temperature=0, seed=4711, cache_prompt=False)
                atomic_json(artifact / 'request.json', request)
                before = time.monotonic()
                response = post(BASE, '/v1/chat/completions', request, min(210, left - 20))
                atomic_json(artifact / 'response.json', response)
                elapsed = time.monotonic() - before
                if not known_usage(response):
                    raise ValueError('Unknown returned usage; do not retry')
                choice = response['choices'][0]
                answer = choice['message'].get('content') or ''
                grade = assess(case, answer, artifact)
                atomic_json(artifact / 'grade.json', grade)
                normal = choice['finish_reason'] == 'stop' and bool(answer.strip()) and bool((choice['message'].get('reasoning_content') or '').strip())
                row = dict(id=case['id'], arm=arm, warmup=warmup, passed=grade['passed'], normal=normal,
                    visible_internal_tag=bool(re.search(r'</?think>', answer)), usage=response['usage'],
                    seconds=elapsed, timings=response.get('timings'))
                rows.append(row)
                print(json.dumps(row), flush=True)
                atomic_json(directory / 'report.json', dict(rows=rows, status='running'))
                if not warmup:
                    saved[arm, case['id']] = semantic(response)
                    if arm == 'zero' and saved[arm, case['id']] != saved['baseline', case['id']]:
                        raise ValueError('Zero-vector/disabled equivalence failed')
                if warmup and arm == 'scale-0.25':
                    mtp_reference[case['id']] = semantic(response)
                if warmup and not mtp and semantic(response) != mtp_reference[case['id']]:
                    raise ValueError('MTP off/on functional equivalence failed')
            state, idle = idle_state(BASE)
            atomic_json(arm_dir / 'final-slots.json', state)
            if not idle:
                raise RuntimeError('Nonempty idle slots required after each configuration')
            log = subprocess.run(['podman', 'logs', NAME], capture_output=True, timeout=20)
            (arm_dir / 'server.log').write_bytes(log.stdout + log.stderr)
            finalize(arm_dir, 'completed', 0)
            remove_owned(receipt)
            receipt = None
        status = 'completed'
    except Exception as exc:
        error = type(exc).__name__ + ': ' + str(exc)
        print(error, flush=True)
    finally:
        removed = True
        if receipt is not None:
            try:
                log = subprocess.run(['podman', 'logs', NAME], capture_output=True, timeout=20)
                (receipt.parent / 'server.log').write_bytes(log.stdout + log.stderr)
                remove_owned(receipt)
            except Exception as exc:
                removed = False
                error = (error or '') + '; cleanup: ' + str(exc)
        restored = False
        if stopped and removed:
            try:
                execute(['podman', 'start', OWNER], timeout=30)
                state = wait_idle(time.monotonic() + 90)
                atomic_json(directory / 'restored-slots.json', state)
                restored = True
            except Exception as exc:
                error = (error or '') + '; restoration: ' + str(exc)
        elif not stopped:
            restored = True
        if not restored:
            status = 'incomplete'
        issued = list(directory.rglob('request.json'))
        known, unknown = [], []
        for path in issued:
            returned = path.with_name('response.json')
            response = json.loads(returned.read_text()) if returned.exists() else None
            (known if response and known_usage(response) else unknown).append(str(path.parent.relative_to(directory)))
        lower = sum(json.loads((directory / item / 'response.json').read_text())['usage']['total_tokens'] for item in known)
        unchanged = all(digest(ROOT / name) == expected for name, expected in hashes.items())
        if unknown or not unchanged:
            status = 'incomplete'
        atomic_json(directory / 'report.json', dict(rows=rows, status=status, error=error, idle=restored,
            sources_unchanged=unchanged, total_issued_tokens=None if unknown else lower,
            known_issued_tokens_lower_bound=lower, unknown_usage_artifacts=unknown,
            elapsed_seconds=time.monotonic() - started, recorded_at=datetime.datetime.now(datetime.timezone.utc).isoformat()))
        finalize(directory, status, 0 if status == 'completed' else 1)
    return 0 if status == 'completed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
