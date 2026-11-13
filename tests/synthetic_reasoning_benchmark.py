#!/usr/bin/env -S python3 -B
"""Identified synthetic development inference; substantive grading is offline."""
import sys
sys.dont_write_bytecode = True
import argparse
import copy
import json
import signal
import subprocess
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from synthetic_reasoning_suite import FIXTURE, requests, validate
from reasoning_fallback import run as run_fallback, replay as replay_fallback, IDLE_GATED as FALLBACK_IDLE_GATED
import reasoning_boundary_grace as boundary_grace
from reasoning_benchmark import (RUNTIME_FLAGS, known_usage, post, slots, telemetry, utc, save_index)
from benchmark_evidence import atomic_json, capture, digest

POLICIES = ('baseline', 'bounded-delimiter', 'bounded-fallback-margin12-128', boundary_grace.POLICY)
IDLE_GATED = set(FALLBACK_IDLE_GATED) | {boundary_grace.POLICY}
VERSION = 1


def run_controller(request, policy, call, budget):
    if policy == boundary_grace.POLICY:
        return boundary_grace.run(request, call, budget)
    return run_fallback(request, policy, call, budget)


def replay_controller(request, policy, response, budget):
    if policy == boundary_grace.POLICY:
        return boundary_grace.replay(request, response, budget)
    return replay_fallback(request, policy, response, budget)


def make_plan(fixture):
    """Only public prompt exports enter the inference plan."""
    return [dict(row, warmup=True) for row in requests(fixture, warmup=True)] + [
        dict(row, warmup=False) for row in requests(fixture)]


def costs(raws):
    if not raws or not all(known_usage(raw) for raw in raws):
        raise ValueError('Incomplete or unknown returned usage')
    result = {key: sum(raw['usage'][key] for raw in raws)
              for key in ('prompt_tokens', 'completion_tokens', 'total_tokens')}
    cached = [raw['usage'].get('prompt_tokens_details', {}).get('cached_tokens') for raw in raws]
    result['cached_tokens'] = sum(cached) if all(type(x) is int for x in cached) else None
    return result


def channel_diagnostics(raws):
    """Actual API channel counters only; characters are never called tokens."""
    reasoning = [raw['usage'].get('completion_tokens_details', {}).get('reasoning_tokens') for raw in raws]
    counts = [raw['choices'][0]['message'] for raw in raws]
    return {'reasoning_tokens': sum(reasoning) if all(type(x) is int for x in reasoning) else None,
            'reasoning_tokens_source': 'api' if all(type(x) is int for x in reasoning) else 'unavailable',
            'all_attempt_reasoning_characters': sum(len(m.get('reasoning_content') or '') for m in counts),
            'all_attempt_visible_characters': sum(len(m.get('content') or '') for m in counts)}


def totals(rows):
    measured = [row for row in rows if not row['warmup']]
    known = all(type(row.get('completion_tokens')) is int for row in measured)
    return {'measured_tasks': len(measured), 'normal_finishes': sum(row['normal_finish'] for row in measured),
            'terminal_cap_tasks': sum(row.get('terminal_finish_reason') == 'length' for row in measured),
            'any_cap_tasks': sum(row.get('any_cap', False) for row in measured),
            'generated_tokens': sum(row['completion_tokens'] for row in measured) if known else None,
            'task_generation_seconds': sum(row['seconds'] for row in measured),
            'unknown_cost_tasks': sum(row.get('completion_tokens') is None for row in measured),
            'quality': None, 'quality_notice': 'Pending isolated code grading and two blinded substantive reviews.'}


def assert_runtime(identity):
    argv = identity['argv']
    for flag, value in RUNTIME_FLAGS.items():
        if flag not in argv or argv[argv.index(flag) + 1] != value:
            raise ValueError('Wrong runtime contract: ' + flag)
    if '--no-mmproj-offload' not in argv:
        raise ValueError('Missing CPU vision setting')


def audit(directory):
    directory = directory.resolve()
    index = json.loads((directory / 'evidence-index.json').read_text())
    for name, checksum in index['files'].items():
        path = (directory / name).resolve()
        if not path.is_relative_to(directory) or digest(path) != checksum:
            raise ValueError('Changed or escaped evidence: ' + name)
    required = {'report.json', 'identity.json', 'server.log', 'gpu-telemetry.json', 'sources.json',
                'fixtures.json', 'plan.json', 'initial-slots.json', 'final-slots.json'}
    if not required.issubset(index['files']):
        raise ValueError('Missing mandatory synthetic evidence')
    sources = json.loads((directory / 'sources.json').read_text())
    for name, checksum in sources.items():
        snapshot = (directory / 'source-snapshot' / name).resolve()
        if not snapshot.is_relative_to(directory) or digest(snapshot) != checksum:
            raise ValueError('Changed source snapshot')
    if digest(directory / 'fixtures.json') != sources['tests/reasoning-data/synthetic60.json']:
        # The serialized copy is intentionally formatted differently; compare its content.
        archived = directory / 'source-snapshot/tests/reasoning-data/synthetic60.json'
        if json.loads(archived.read_text()) != json.loads((directory / 'fixtures.json').read_text()):
            raise ValueError('Fixture differs from frozen source')
    report = json.loads((directory / 'report.json').read_text())
    if index['status'] != 'completed' or report['status'] != 'completed':
        raise ValueError('Incomplete synthetic inference run')
    fixture = json.loads((directory / 'fixtures.json').read_text())
    validate(fixture)
    plan = make_plan(fixture)
    if json.loads((directory / 'plan.json').read_text()) != plan or len(report['rows']) != len(plan):
        raise ValueError('Incomplete or changed task/warmup coverage')
    assert_runtime(json.loads((directory / 'identity.json').read_text()))
    if report.get('server_idle_after_run') is not True:
        raise ValueError('Missing final server idle confirmation')
    for name in ('initial-slots.json', 'final-slots.json'):
        state = json.loads((directory / name).read_text())
        if not state or any(slot.get('is_processing', True) for slot in state):
            raise ValueError('Server was busy at run boundary')
    policy = report['policy']
    if policy not in POLICIES or report['budget'] != 128 or report['max_tokens_per_attempt'] != 8192:
        raise ValueError('Changed frozen synthetic reference configuration')
    for expected, row in zip(plan, report['rows']):
        if (row['case_id'], row['warmup']) != (expected['case_id'], expected['warmup']):
            raise ValueError('Changed task order or warmup exclusion')
        artifact = directory / row['artifact']
        outer = json.loads((artifact / 'request.json').read_text())
        if outer != expected['request']:
            raise ValueError('Model input changed or private data leaked')
        attempts = sorted(artifact.glob('attempt-*'))
        if not attempts:
            raise ValueError('Missing actual request evidence')
        actual_requests = [json.loads((item / 'request.json').read_text()) for item in attempts]
        raw = [json.loads((item / 'response.json').read_text()) for item in attempts]
        aggregate = json.loads((artifact / 'response.json').read_text())
        if policy == 'baseline':
            if actual_requests != [outer] or aggregate != raw[0]:
                raise ValueError('Changed baseline')
        else:
            replay_controller(outer, policy, aggregate, report['budget'])
            transcript = aggregate['bonsai_controller']['attempts']
            if transcript != [{'request': body, 'response': value} for body, value in zip(actual_requests, raw)]:
                raise ValueError('Controller transcript differs from actual calls')
        for key, value in costs(raw).items():
            if row[key] != value:
                raise ValueError('Uncharged attempt: ' + key)
        if aggregate['usage']['completion_tokens'] != row['completion_tokens']:
            raise ValueError('Aggregate generated usage differs')
        choice = raw[-1]['choices'][0]
        if row['terminal_finish_reason'] != choice['finish_reason']:
            raise ValueError('Changed cap/stop classification')
        normal = choice['finish_reason'] == 'stop' and bool((choice['message'].get('content') or '').strip())
        if row['normal_finish'] != normal or row['any_cap'] != any(
                item['choices'][0]['finish_reason'] == 'length' for item in raw):
            raise ValueError('Changed completion classification')
        if row['quality'] is not None:
            raise ValueError('Inference runner must not invent substantive grades')
    if report['summary'] != totals(report['rows']):
        raise ValueError('Changed summary')
    return {'status': 'audited', 'tasks': 60, 'excluded_warmups': 6,
            'cap_failures_retained': True, 'quality': 'pending'}


def run(args):
    directory = args.output.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    fixture = json.loads(FIXTURE.read_text())
    plan = make_plan(fixture)
    atomic_json(directory / 'plan.json', plan)
    atomic_json(directory / 'fixtures.json', fixture)
    sources = [Path(__file__), FIXTURE, ROOT / 'tools/synthetic_reasoning_suite.py',
               ROOT / 'tests/reasoning_benchmark.py', ROOT / 'tests/benchmark_evidence.py',
               ROOT / 'tests/api_http.py', ROOT / 'tests/coding_runner.py',
               ROOT / 'tests/run-synthetic-reasoning-benchmark.sh']
    sources += sorted((ROOT / 'tools').glob('reasoning_*.py')) + [ROOT / 'tools/strategic_reasoning.py']
    checksums = {str(path.relative_to(ROOT)): digest(path) for path in sources}
    atomic_json(directory / 'sources.json', checksums)
    for path in sources:
        target = directory / 'source-snapshot' / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())
    started = time.monotonic()
    deadline = started + args.deadline_seconds
    report = {'schema_version': VERSION, 'kind': 'synthetic-development-only', 'status': 'running',
              'started_at': utc(), 'policy': args.policy, 'budget': 128, 'max_tokens_per_attempt': 8192,
              'request_timeout_seconds_per_task': args.request_timeout, 'deadline_seconds': args.deadline_seconds,
              'quality': None, 'rows': []}
    atomic_json(directory / 'report.json', report)
    samples, stop = [], threading.Event()
    monitor = threading.Thread(target=telemetry, args=(stop, samples), daemon=True)
    monitor.start()
    def interrupt(signum, frame):
        raise InterruptedError('Received signal ' + str(signum))
    signal.signal(signal.SIGTERM, interrupt)
    try:
        initial = slots(args.base_url)
        atomic_json(directory / 'initial-slots.json', initial)
        if not initial or any(slot.get('is_processing', True) for slot in initial):
            raise ValueError('Server must be idle; do not overlap inference')
        capture(directory, args.container, args.base_url.rstrip('/'), directory.parent.name, 1)
        assert_runtime(json.loads((directory / 'identity.json').read_text()))
        for number, item in enumerate(plan):
            if deadline - time.monotonic() < 30:
                raise TimeoutError('Predeclared suite deadline reached')
            artifact = directory / f'{number:02d}'
            artifact.mkdir()
            body = item['request']
            atomic_json(artifact / 'request.json', body)
            before = time.monotonic()
            task_deadline = min(deadline - 20, before + args.request_timeout)
            issued, returned = [], []
            def call(request):
                available = task_deadline - time.monotonic()
                if available <= 0:
                    raise TimeoutError('Shared task generation deadline reached')
                part = artifact / f'attempt-{len(issued):02d}'
                part.mkdir()
                if args.policy in IDLE_GATED and issued:
                    state = slots(args.base_url)
                    atomic_json(part / 'before-retry-slots.json', state)
                    if not state or any(slot.get('is_processing', True) for slot in state):
                        raise ValueError('Retry refused; server not confirmed idle')
                atomic_json(part / 'request.json', request)
                issued.append(copy.deepcopy(request))
                at, tick = utc(), time.monotonic()
                raw = post(args.base_url.rstrip('/'), '/v1/chat/completions', request, available)
                atomic_json(part / 'response.json', raw)
                atomic_json(part / 'client-timing.json', {'started_at': at, 'returned_at': utc(),
                    'seconds': time.monotonic() - tick, 'time_to_first_token_seconds': None})
                returned.append(raw)
                return raw
            try:
                response = call(body) if args.policy == 'baseline' else run_controller(body, args.policy, call, 128)
            except (Exception, KeyboardInterrupt) as error:
                failure = {'case_id': item['case_id'], 'warmup': item['warmup'], 'artifact': artifact.name,
                           'seconds': time.monotonic() - before, 'normal_finish': False,
                           'quality': None, 'error': f'{type(error).__name__}: {error}', 'completion_tokens': None}
                if len(issued) == len(returned) and returned and all(known_usage(raw) for raw in returned):
                    failure.update(costs(returned))
                report['rows'].append(failure)
                atomic_json(artifact / 'error.json', failure)
                raise
            elapsed = time.monotonic() - before
            atomic_json(artifact / 'response.json', response)
            choice = returned[-1]['choices'][0]
            message = choice['message']
            row = {'case_id': item['case_id'], 'warmup': item['warmup'], 'artifact': artifact.name,
                   'seconds': elapsed, 'at': utc(), 'attempts': len(returned),
                   'terminal_finish_reason': choice['finish_reason'],
                   'terminal_reasoning_nonempty': bool((message.get('reasoning_content') or '').strip()),
                   'normal_finish': choice['finish_reason'] == 'stop' and bool((message.get('content') or '').strip()),
                   'any_cap': any(raw['choices'][0]['finish_reason'] == 'length' for raw in returned),
                   'quality': None, **costs(returned), **channel_diagnostics(returned)}
            report['rows'].append(row)
            report['summary'] = totals(report['rows'])
            atomic_json(directory / 'report.json', report)
            print(f'{number + 1}/66 {args.policy} {item["case_id"]} warmup={item["warmup"]} '
                  f'C={row["completion_tokens"]} seconds={elapsed:.2f} finish={choice["finish_reason"]}', flush=True)
        if any(digest(ROOT / name) != expected for name, expected in checksums.items()):
            raise ValueError('Inference sources changed during the run')
        report['status'] = 'completed'
    except (Exception, KeyboardInterrupt) as error:
        report['status'] = 'incomplete'
        report['error'] = f'{type(error).__name__}: {error}'
    finally:
        stop.set()
        monitor.join(timeout=3)
        atomic_json(directory / 'gpu-telemetry.json', samples)
        try:
            final = slots(args.base_url)
            atomic_json(directory / 'final-slots.json', final)
            report['server_idle_after_run'] = bool(final) and not any(slot.get('is_processing', True) for slot in final)
            if report['status'] == 'completed' and not report['server_idle_after_run']:
                raise ValueError('Server not idle after returned response')
            logs = subprocess.run(['podman', 'logs', '--timestamps', args.container], capture_output=True, timeout=10, check=True)
            (directory / 'server.log').write_bytes(logs.stdout + logs.stderr)
        except Exception as error:
            report['status'] = 'incomplete'
            report['finalization_error'] = f'{type(error).__name__}: {error}'
        report['finished_at'] = utc()
        report['elapsed_seconds'] = time.monotonic() - started
        report['summary'] = totals(report['rows'])
        atomic_json(directory / 'report.json', report)
        save_index(directory, report['status'])
    if report['status'] != 'completed':
        raise RuntimeError(report.get('error', report.get('finalization_error', 'Incomplete run')))
    print(json.dumps(audit(directory)), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--policy', choices=POLICIES)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--base-url', default='http://127.0.0.1:8090')
    parser.add_argument('--container', default='bonsai-reasoning-followup-dev')
    parser.add_argument('--request-timeout', type=int, default=240)
    parser.add_argument('--deadline-seconds', type=int, default=7200)
    parser.add_argument('--audit', type=Path)
    args = parser.parse_args()
    if args.audit:
        print(json.dumps(audit(args.audit)))
        return
    if not args.policy or not args.output or not 1 <= args.request_timeout <= 240 or not 60 <= args.deadline_seconds <= 14400:
        parser.error('Requires policy/output, task timeout 1–240 and suite ceiling 60–14400 seconds')
    run(args)


if __name__ == '__main__':
    main()
