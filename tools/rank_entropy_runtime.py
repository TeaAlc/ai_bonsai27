#!/usr/bin/env -S python3 -B
"""Own one research server at a time and restore the original GPU owner."""
import sys
sys.dont_write_bytecode = True
import argparse
import copy
import json
import math
import re
import os
import signal
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from benchmark_evidence import atomic_json, capture, finalize, digest
from reasoning_synthetic import WARMUPS, assess, idle_state, post, known_usage

OWNER = 'bonsai-reasoning-controls-dev'
NAME = 'bonsai-rank-entropy-pilot'
BASE = 'http://127.0.0.1:8090'
CASES = WARMUPS + [dict(id='transition', family='number',
    prompt='Compute 293 * 617. Put only the integer on the last line.', answer='180781')]


def execute(command, timeout=30):
    return subprocess.run(command, check=True, capture_output=True, text=True, timeout=timeout).stdout


def wait_idle(deadline):
    while time.monotonic() < deadline:
        try:
            state, idle = idle_state(BASE)
            if idle:
                return state
        except Exception:
            pass
        time.sleep(1)
    raise TimeoutError('Server did not become idle')


def semantic(response):
    choice = response['choices'][0]
    return dict(message=choice['message'], finish=choice['finish_reason'], usage=response['usage'])


def remove_owned(receipt):
    if receipt.exists():
        identifier = receipt.read_text().strip()
        if not re.fullmatch('[0-9a-f]{64}', identifier):
            raise RuntimeError('Invalid ownership receipt')
        execute(['podman', 'rm', '--force', '--time', '0', identifier])
        if subprocess.run(['podman', 'container', 'exists', identifier], capture_output=True).returncode != 1:
            raise RuntimeError('Owned removal unconfirmed')
    elif subprocess.run(['podman', 'container', 'exists', NAME], capture_output=True).returncode != 1:
        raise RuntimeError('Missing receipt; absence unconfirmed')


def stop_child(process):
    if process is not None and process.poll() is None:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            process.wait(timeout=5)
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait(timeout=5)
    if process is not None and process.poll() is None:
        raise RuntimeError('Child termination unconfirmed')


def interrupted(signum, frame):
    raise RuntimeError(f'Interrupted by signal {signum}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--mode', choices=('functional', 'pilot'), required=True)
    parser.add_argument('--fixtures', type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r'sha256:[0-9a-f]{64}', args.image):
        raise ValueError('An immutable image ID is required')
    if args.mode == 'pilot' and args.fixtures is None:
        raise ValueError('Pilot requires frozen independent fixtures')
    directory = args.output.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    deadline = started + 1180
    state, idle = idle_state(BASE)
    if not idle:
        raise RuntimeError('Original owner must be idle')
    owner = json.loads(execute(['podman', 'inspect', OWNER]))[0]
    original = json.loads((ROOT / 'results/strategic-20261112/independent-native-end-pilot/identity.json').read_text())
    if owner['Id'] != original['container_id']:
        raise ValueError('Original owner provenance changed')
    if subprocess.run(['podman', 'container', 'exists', NAME], capture_output=True).returncode != 1:
        raise RuntimeError('Research owner already exists or engine state is unknown')
    atomic_json(directory / 'owner.json', dict(owner=owner, initial_slots=state, argv=original['argv']))
    paths = [Path(__file__), ROOT / 'tools/reasoning_synthetic.py', ROOT / 'tools/blackwell-reasoning-controls.patch',
             ROOT / 'tools/backend-profiles.json']
    paths += [ROOT / 'tests' / name for name in ('reasoning_benchmark.py', 'api_http.py', 'coding_runner.py', 'benchmark_evidence.py')]
    if args.fixtures:
        paths.append(args.fixtures.resolve())
    hashes = {str(path.relative_to(ROOT)): digest(path) for path in paths}
    for path in paths:
        target = directory / 'source-snapshot' / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    atomic_json(directory / 'sources.json', hashes)
    atomic_json(directory / 'plan.json', dict(mode=args.mode, image=args.image, cases=CASES,
        deadline_seconds=1180, lambda_fixed=0.8,
        notice='Functional controls do not establish complete recurrent MTP checkpoint correctness or efficiency.'))
    report = dict(status='failed', rows=[])
    reference, mtp_reference = {}, {}
    stopped, receipt, restored, child = False, None, False, None
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    try:
        def call(case, parent, label, option):
            artifact = parent / label
            artifact.mkdir(parents=True)
            state, idle = idle_state(BASE)
            atomic_json(artifact / 'before-slots.json', state)
            if not idle:
                raise RuntimeError('Server is processing another request')
            request = dict(model='bonsai2-27b', messages=[dict(role='user', content=case['prompt'])],
                reasoning_effort='medium', max_tokens=8192, temperature=0, seed=4711, cache_prompt=False,
                logprobs=True, top_logprobs=20, post_sampling_probs=False, **option)
            left = deadline - time.monotonic()
            if left < 35:
                raise TimeoutError('Functional experiment deadline reached')
            atomic_json(artifact / 'request.json', request)
            response = post(BASE, '/v1/chat/completions', request, min(180, left - 20))
            atomic_json(artifact / 'response.json', response)
            if not known_usage(response):
                raise ValueError('Unknown returned API usage')
            choice = response['choices'][0]
            answer = choice['message'].get('content') or ''
            grade = assess(case, answer, artifact)
            atomic_json(artifact / 'grade.json', grade)
            if choice['finish_reason'] != 'stop' or not answer.strip() or not (choice['message'].get('reasoning_content') or '').strip() or re.search(r'</?think>', answer):
                raise ValueError('Functional normal/visible tag contract failed')
            report['rows'].append(dict(id=case['id'], arm=parent.name, passed=grade['passed'], usage=response['usage']))
            print(json.dumps(report['rows'][-1]), flush=True)
            atomic_json(directory / 'report.json', report)
            return response

        if args.mode == 'functional':
            capture(directory / 'old-image', OWNER, BASE, directory.name, 1)
            for case in CASES:
                response = call(case, directory / 'old-image', case['id'], {})
                if not report['rows'][-1]['passed']:
                    raise ValueError('Original functional control is incorrect')
                reference[case['id']] = semantic(response)
            logs = subprocess.run(['podman', 'logs', OWNER], capture_output=True, timeout=20)
            (directory / 'old-image/server.log').write_bytes(logs.stdout + logs.stderr)
            finalize(directory / 'old-image', 'completed', 0)

        stopped = True
        execute(['podman', 'stop', '--time', '30', OWNER], timeout=45)
        configurations = [('disabled', True), ('rank-on', True), ('rank-off', False)] if args.mode == 'functional' else [('pilot', True)]
        non_greedy = []
        for arm, mtp in configurations:
            arm_dir = directory / arm
            arm_dir.mkdir()
            receipt = arm_dir / 'container.cid'
            argv = copy.deepcopy(original['argv'])
            if not mtp:
                argv[argv.index('--spec-type') + 1] = 'none'
            command = ['podman', 'run', '-d', '--pull=never', '--cidfile', str(receipt), '--name', NAME,
                '--device', '/dev/dxg', '--volume=/usr/lib/wsl:/usr/lib/wsl:ro',
                '-v', str(ROOT / 'models') + ':/models:ro', '--publish', '127.0.0.1:8090:8080',
                '--security-opt', 'label=disable', '-e', 'NVIDIA_DRIVER_CAPABILITIES=compute,utility',
                '-e', 'LD_LIBRARY_PATH=/opt/bonsai/blackwell-source/lib:/usr/local/cuda/lib64:/usr/lib/wsl/lib',
                '--entrypoint', argv[0], args.image] + argv[1:]
            atomic_json(arm_dir / 'launch.json', dict(command=command))
            execute(command)
            wait_idle(min(deadline - 20, time.monotonic() + 90))
            capture(arm_dir, NAME, BASE, directory.name, 1)
            if args.mode == 'pilot':
                left = deadline - time.monotonic() - 100
                if left < 60:
                    raise TimeoutError('Insufficient pilot time')
                command = ['python3', '-B', str(ROOT / 'tools/reasoning_synthetic.py'),
                    '--experiment', 'rank-entropy', '--fixtures', str(args.fixtures.resolve()),
                    '--output', str(arm_dir / 'screen'), '--container', NAME, '--base-url', BASE]
                child = subprocess.Popen(command, start_new_session=True)
                child.wait(timeout=left)
                if child.returncode:
                    raise RuntimeError('Independent pilot subprocess failed')
                child_report = json.loads((arm_dir / 'screen/report.json').read_text())
                if child_report['status'] != 'completed':
                    raise RuntimeError('Independent pilot incomplete')
                report['pilot_execution_completed'] = True
                report['pilot_quality_or_saving_gate_passed'] = None
            else:
                for case in CASES:
                    response = call(case, arm_dir, case['id'], {'reasoning_rank_entropy_lambda': -1 if arm == 'disabled' else 0.8})
                    if arm == 'disabled' and semantic(response) != reference[case['id']]:
                        raise ValueError('Disabled cross-image text/usage control differs')
                    if arm == 'rank-on':
                        mtp_reference[case['id']] = semantic(response)
                        for row in response['choices'][0]['logprobs']['content']:
                            if row.get('id') == 248069:
                                margin = max(item['logprob'] for item in row['top_logprobs']) - row['logprob']
                                if math.isfinite(margin) and margin > 1e-5:
                                    non_greedy.append(dict(id=case['id'], raw_best_minus_end_logprob=margin))
                    if arm == 'rank-off' and semantic(response) != mtp_reference[case['id']]:
                        raise ValueError('MTP off/on functional text/usage differs')
                    if case['id'] != 'transition' and not report['rows'][-1]['passed']:
                        raise ValueError('Independent semantic control failed')
            if not idle_state(BASE)[1]:
                raise RuntimeError('Research owner is not idle')
            logs = subprocess.run(['podman', 'logs', NAME], capture_output=True, timeout=20)
            (arm_dir / 'server.log').write_bytes(logs.stdout + logs.stderr)
            finalize(arm_dir, 'completed', 0)
            remove_owned(receipt)
            receipt = None
        if args.mode == 'functional' and not non_greedy:
            raise ValueError('No actual non-greedy end transition observed')
        report.update(status='completed', non_greedy_end_evidence=non_greedy,
            complete_recurrent_rollback_proven=False)
    except Exception as exc:
        report.update(status='failed', error=type(exc).__name__ + ': ' + str(exc))
        print(report['error'], flush=True)
    finally:
        # A repeated stop signal must not skip owned cleanup. The outer worker
        # still has a final kill deadline; restoration has a separate budget.
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        child_stopped = False
        try:
            stop_child(child)
            child_stopped = True
        except Exception as exc:
            report['child_cleanup_error'] = str(exc)
        removed = False
        if receipt is not None:
            try:
                logs = subprocess.run(['podman', 'logs', NAME], capture_output=True, timeout=20)
                (receipt.parent / 'server.log').write_bytes(logs.stdout + logs.stderr)
            except Exception as exc:
                report['log_capture_error'] = str(exc)
        # A log failure must never prevent removal of our GPU owner.
        try:
            if receipt is not None:
                remove_owned(receipt)
            removed = True
        except Exception as exc:
            report['cleanup_error'] = str(exc)
        if stopped and removed and child_stopped:
            try:
                execute(['podman', 'start', OWNER])
                atomic_json(directory / 'restored-slots.json', wait_idle(time.monotonic() + 90))
                restored = True
            except Exception as exc:
                report['restore_error'] = str(exc)
        elif not stopped:
            restored = True
        known, unknown = [], []
        for path in directory.rglob('request.json'):
            response_path = path.with_name('response.json')
            try:
                response = json.loads(response_path.read_text()) if response_path.exists() else None
            except (OSError, ValueError):
                response = None
            if response and known_usage(response):
                known.append(response['usage']['total_tokens'])
            else:
                unknown.append(str(path.parent.relative_to(directory)))
        try:
            unchanged = all(digest(ROOT / name) == value for name, value in hashes.items())
        except (OSError, ValueError):
            unchanged = False
        if not restored or unknown or not unchanged:
            report['status'] = 'incomplete'
        report.update(original_restored=restored, sources_unchanged=unchanged,
            total_issued_tokens=None if unknown else sum(known), known_issued_tokens_lower_bound=sum(known),
            unknown_usage_artifacts=unknown, elapsed_seconds=time.monotonic() - started)
        atomic_json(directory / 'report.json', report)
        finalize(directory, report['status'], 0 if report['status'] == 'completed' else 1)
    return 0 if report['status'] == 'completed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
