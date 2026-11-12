#!/usr/bin/env -S python3 -B
"""Identified warmed 60-task latency comparisons with frozen controllers."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
import shutil
import subprocess
import threading
import time
from pathlib import Path
import reasoning_benchmark as bench
from reasoning_path_judge import run, parse_judge
from reasoning_profiles import run as profile_run
from python_terminal import run as terminal_run
from python_compute import execute as python_execute


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:8090')
    parser.add_argument('--container', default='bonsai-reasoning-controls-dev')
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--preflight', action='store_true')
    parser.add_argument('--preflight-close-only', action='store_true')
    parser.add_argument('--policy', choices=('three-path-judge', 'baseline', 'bounded-delimiter', 'python-terminal', 'native-margin12'), default='three-path-judge')
    parser.add_argument('--resume', action='store_true',
                        help='Continue only a known-cost, idle invocation-deadline pause; retain every earlier case')
    args = parser.parse_args()
    root = args.output.resolve()
    if not args.resume:
        root.mkdir(parents=True, exist_ok=False)
    fixture = bench.ROOT / 'tests/reasoning-data/stratified60.json'
    data = json.loads(fixture.read_text())
    bench.validate_fixtures(data, 'dev')
    warmups = [case for case in data['cases'] if case['split'] == 'warmup']
    cases = [case for case in data['cases'] if case['split'] == 'dev']
    if args.preflight or args.preflight_close_only:
        warmups = []
        cases = [dict(id='functional-add', family='gsm8k', split='dev',
                      prompt='Compute 23+14. Put only the integer on the last line.', answer='37'),
                 dict(id='functional-fraction', family='bbh', split='dev',
                      prompt='Compute the exact sum of 1/n for integers n from 11 through 30 inclusive. Return only the reduced fraction on the last line.',
                      answer='2482853440057/2329089562800')]
        if args.preflight_close_only:
            cases = cases[:1]
    plan = [(case, True) for case in warmups] + [(case, False) for case in cases]
    if not args.resume:
        bench.atomic_json(root / 'plan.json', plan)
    paths = [Path(__file__), fixture, *sorted((bench.ROOT / 'tools').glob('*.py')),
             *[bench.ROOT / 'tests' / name for name in
               ('reasoning_benchmark.py', 'api_http.py', 'coding_runner.py', 'benchmark_evidence.py')]]
    sources = {str(path.relative_to(bench.ROOT)): bench.digest(path) for path in paths}
    if not args.resume:
        bench.atomic_json(root / 'sources.json', sources)
        for path in paths:
            target = root / 'source-snapshot' / path.relative_to(bench.ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    report = dict(status='running', kind='independent functional check' if args.preflight or args.preflight_close_only else
        'frozen stratified 60-task development benchmark', started_at=bench.utc(),
        fixture_sha256=bench.digest(fixture), expected_measured_cases=len(cases),
        deadline_seconds=1200, policy=args.policy, primary_objective='end-to-end task latency with unchanged quality', rows=[])
    if args.resume:
        previous = json.loads((root / 'report.json').read_text())
        if (previous.get('policy') != args.policy or previous.get('finalization_error') or previous.get('error') != 'TimeoutError: Twenty-minute invocation deadline reached'
                or previous.get('unknown_cost_artifacts') or not previous.get('sources_unchanged')
                or json.loads((root / 'sources.json').read_text()) != sources
                or json.loads((root / 'plan.json').read_text()) != json.loads(json.dumps(plan))):
            raise ValueError('Resume refused: requires an unchanged fully costed invocation-deadline pause')
        report = previous
        report.update(status='running')
        report.pop('error', None)
    report.setdefault('segments', [])
    segment = root / f"segment-{len(report['segments']):02d}"
    segment.mkdir()
    segment_started_at = bench.utc()
    started = time.monotonic()
    deadline = started + 1200
    samples, stop = [], threading.Event()
    monitor = threading.Thread(target=bench.telemetry, args=(stop, samples), daemon=True)
    monitor.start()

    def idle(path):
        state = bench.slots(args.base_url)
        bench.atomic_json(path, state)
        if not state or any(slot.get('is_processing', True) for slot in state):
            raise ValueError('Server idle not confirmed')

    try:
        idle(segment / 'initial-slots.json')
        bench.capture(segment, args.container, args.base_url, root.name, 1)
        for index in range(len(report['rows']), len(plan)):
            case, warmup = plan[index]
            if deadline-time.monotonic() < 30:
                raise TimeoutError('Twenty-minute invocation deadline reached')
            directory = root / f'case-{index:03d}'
            directory.mkdir()
            request = dict(model='bonsai2-27b', messages=[dict(role='user', content=case['prompt'])],
                reasoning_effort='medium', max_tokens=8192, temperature=0, seed=4711, cache_prompt=True, id_slot=0)
            bench.atomic_json(directory / 'request.json', request)
            issued, returned = [], []
            case_started = time.monotonic()
            case_deadline = min(deadline-20, case_started+240)

            def call(body, phase, path):
                # Transport-only slot placement; archived profile validators
                # intentionally reject runtime-specific keys on their input.
                body.setdefault('id_slot', 0)
                available = case_deadline-time.monotonic()
                if available < 1:
                    raise TimeoutError('Per-task 240-second deadline reached')
                attempt = directory / f'attempt-{len(issued):03d}'
                attempt.mkdir()
                idle(attempt / 'initial-slots.json')
                bench.atomic_json(attempt / 'request.json', body)
                bench.atomic_json(attempt / 'phase.json', dict(phase=phase, path=path))
                issued.append(body)
                raw = bench.post(args.base_url, '/v1/chat/completions', body, available)
                bench.atomic_json(attempt / 'response.json', raw)
                if not bench.known_usage(raw):
                    raise RuntimeError('Unknown actual usage')
                returned.append(raw)
                idle(attempt / 'final-slots.json')
                return raw

            error, response = None, None
            try:
                if args.policy == 'three-path-judge':
                    response = run(request, call)
                elif args.policy == 'baseline':
                    response = call(request, 'baseline', 1)
                elif args.policy == 'native-margin12':
                    body = dict(request, reasoning_end_margin=12, reasoning_end_min_tokens=64)
                    response = call(body, 'native-margin12', 1)
                elif args.policy == 'bounded-delimiter':
                    profile_request = {key: value for key, value in request.items() if key != 'id_slot'}
                    response = profile_run(profile_request, args.policy,
                        lambda body: call(body, 'model', 1), 128)
                else:
                    tool_count = [0]
                    def execute(arguments):
                        tool_count[0] += 1
                        return python_execute(arguments, directory / f'python-{tool_count[0]:02d}', separate_streams=True)
                    response = terminal_run(request, lambda body: call(body, 'model', 1), execute)
                bench.atomic_json(directory / 'response.json', response)
            except ValueError as failure:
                # A completed, known-cost protocol failure is a failed case.
                # No retries, answer repair, or benchmark-dependent fallback.
                if len(issued) != len(returned) or not returned:
                    raise
                error = str(failure)
                bench.atomic_json(directory / 'error.json', dict(error=error))
            elapsed = time.monotonic()-case_started
            message = response['choices'][0]['message'] if response else {}
            normal = bool(response and response['choices'][0]['finish_reason'] in ('stop', 'controller_stop')
                          and (message.get('content') or '').strip()
                          and (message.get('reasoning_content') or '').strip())
            quality = (bench.grade(case, message['content'], directory,
                       timeout=max(1, min(15, deadline-time.monotonic()-15))) if normal else
                       dict(passed=False, error=error or 'Incomplete selected final response'))
            bench.atomic_json(directory / 'grade.json', quality)
            controller = response.get('bonsai_controller', {}) if response else {}
            phases = [json.loads(path.read_text()) for path in sorted(directory.glob('attempt-*/phase.json'))]
            phase_costs = {}
            direct_judge_yes = None
            previous_phase = None
            for phase, raw in zip(phases, returned):
                group = phase_costs.setdefault(phase['phase'], dict(calls=0, prompt_tokens=0,
                    completion_tokens=0, total_tokens=0))
                group['calls'] += 1
                for key in ('prompt_tokens', 'completion_tokens', 'total_tokens'):
                    group[key] += raw['usage'][key]
                # Count a returned direct Yes even if later finalization fails.
                if phase['phase'] == 'judge' and previous_phase == 'initial':
                    try:
                        if parse_judge(raw):
                            direct_judge_yes = phase['path']
                    except ValueError:
                        pass  # Invalid judge is a protocol failure, never a Yes.
                previous_phase = phase['phase']
            row = dict(case_id=case['id'], family=case['family'], difficulty=case.get('difficulty'),
                policy=args.policy, warmup=warmup, artifact=directory.name,
                normal_completion=normal, passed=bool(quality['passed']), seconds=elapsed,
                **{key: sum(raw['usage'][key] for raw in returned) for key in
                   ('prompt_tokens', 'completion_tokens', 'total_tokens')},
                direct_attempt=controller.get('direct_attempt'),
                direct_judge_yes_attempt=direct_judge_yes,
                stop_reason=controller.get('stop_reason'), selected_path=controller.get('selected_path'),
                initial_paths=sum(phase['phase'] == 'initial' for phase in phases),
                phase_costs=phase_costs, error=error,
                reasoning_tokens=None, reasoning_tokens_source='unavailable: repeated prefixes not retokenized as new thinking',
                cached_tokens=(sum(raw['usage'].get('prompt_tokens_details', {}).get('cached_tokens', 0) for raw in returned)
                    if all(type(raw['usage'].get('prompt_tokens_details', {}).get('cached_tokens')) is int for raw in returned) else None),
                server_timings=[raw.get('timings') for raw in returned])
            report['rows'].append(row)
            bench.atomic_json(root / 'report.json', report)
            print(f"{index+1}/{len(plan)} warmup={warmup} {case['id']} pass={row['passed']} "
                  f"direct={row['direct_attempt']} stop={row['stop_reason']} C={row['completion_tokens']} cached={row['cached_tokens']} seconds={elapsed:.2f}", flush=True)
        report['status'] = 'completed'
    except Exception as failure:
        report.update(status='incomplete', error=f'{type(failure).__name__}: {failure}')
    finally:
        stop.set()
        monitor.join(timeout=3)
        bench.atomic_json(segment / 'gpu-telemetry.json', samples)
        # Preserve independent evidence even if an earlier cleanup check fails.
        # A failed idle check must still invalidate the run.
        finalization_errors = []
        try:
            idle(segment / 'final-slots.json')
        except Exception as failure:
            finalization_errors.append(f'idle: {failure}')
        try:
            logs = subprocess.run(['podman', 'logs', '--timestamps', '--since', segment_started_at,
                                  args.container], capture_output=True, timeout=10, check=True)
            (segment / 'server.log').write_bytes(logs.stdout+logs.stderr)
        except Exception as failure:
            finalization_errors.append(f'logs: {failure}')
        try:
            report['sources_unchanged'] = all(
                bench.digest(bench.ROOT / name) == value for name, value in sources.items())
            if not report['sources_unchanged']:
                raise ValueError('Source mutation during run')
        except Exception as failure:
            finalization_errors.append(f'sources: {failure}')
        if finalization_errors:
            report.update(status='incomplete', finalization_error='; '.join(finalization_errors))
        measured = [row for row in report['rows'] if not row['warmup']]
        report['totals'] = dict(cases=len(measured), correct=sum(row['passed'] for row in measured),
            normal=sum(row['normal_completion'] for row in measured),
            **{key: sum(row[key] for row in measured) for key in
               ('prompt_tokens', 'completion_tokens', 'total_tokens', 'seconds')})
        report['totals']['cached_tokens'] = (sum(row['cached_tokens'] for row in measured)
            if all(type(row['cached_tokens']) is int for row in measured) else None)
        report['totals']['weighted_cache_hit_rate'] = (report['totals']['cached_tokens'] / report['totals']['prompt_tokens']
            if report['totals']['cached_tokens'] is not None and report['totals']['prompt_tokens'] else None)
        report['direct_attempts'] = {}
        for number in (1, 2, 3):
            group = [row for row in measured
                     if row.get('direct_judge_yes_attempt', row['direct_attempt']) == number]
            reached = sum((row.get('initial_paths') or 0) >= number for row in measured)
            report['direct_attempts'][str(number)] = dict(reached=reached, judge_yes=len(group),
                scope='completed measured tasks; direct Yes from returned raw judge response',
                final_correct=sum(row['passed'] for row in group),
                final_incorrect=sum(not row['passed'] for row in group),
                completion_tokens=sum(row['completion_tokens'] for row in group),
                total_tokens=sum(row['total_tokens'] for row in group), seconds=sum(row['seconds'] for row in group))
        costs, unknown = [], []
        for path in sorted(root.glob('case-*/attempt-*/request.json')):
            raw_path = path.with_name('response.json')
            if not raw_path.exists():
                unknown.append(str(path.relative_to(root)))
            else:
                raw = json.loads(raw_path.read_text())
                if bench.known_usage(raw):
                    costs.append(raw['usage'])
                else:
                    unknown.append(str(raw_path.relative_to(root)))
        # Keep the historical P+C field, and explicitly expose actual generation.
        # These known costs include warmups and returned calls of partial tasks.
        report['all_issued_tokens_including_warmups'] = sum(usage['total_tokens'] for usage in costs)
        report['all_known_generated_including_warmups_and_partial'] = sum(
            usage['completion_tokens'] for usage in costs)
        report['all_known_prompt_including_warmups_and_partial'] = sum(
            usage['prompt_tokens'] for usage in costs)
        report['unknown_cost_artifacts'] = unknown
        if unknown:
            report['status'] = 'incomplete'
        report['finished_at'] = bench.utc()
        report['segments'].append(dict(directory=segment.name, started_at=segment_started_at,
            finished_at=report['finished_at'], seconds=time.monotonic()-started,
            status=report['status'], rows_retained=len(report['rows'])))
        report['complete_suite_within_twenty_minutes'] = (report['status'] == 'completed' and
            sum(part['seconds'] for part in report['segments']) <= 1200)
        bench.atomic_json(root / 'report.json', report)
        bench.save_index(root, report['status'])
        print(json.dumps({key: value for key, value in report.items() if key != 'rows'}, indent=2), flush=True)
    return 0 if report['status'] == 'completed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
