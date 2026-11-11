#!/usr/bin/env -S python3 -B
"""Identified synthetic no-thinking judge diagnostic; never changes a policy."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
import subprocess
import time
from pathlib import Path
import reasoning_benchmark as bench
from reasoning_judge import synthetic_cases, request, parse
from reasoning_diagnostics import usage_counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--container', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    directory = args.output.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    before = time.monotonic()
    deadline = before + 1180
    rows = []
    sources = {}
    report = {'kind': 'Independent synthetic local-error diagnostic; no pruning, repair or benchmark grading',
              'started_at': bench.utc(), 'status': 'running', 'rows': rows}
    try:
        state = bench.slots(args.base_url)
        bench.atomic_json(directory / 'initial-slots.json', state)
        if not state or any(slot.get('is_processing', True) for slot in state):
            raise ValueError('Diagnostic requires an idle server')
        bench.capture(directory, args.container, args.base_url, directory.name, 1)
        paths = [Path(__file__), bench.ROOT / 'tests/reasoning_benchmark.py',
                 bench.ROOT / 'tools/reasoning_judge.py', bench.ROOT / 'tools/reasoning_diagnostics.py',
                 bench.ROOT / 'tools/reasoning_variants.py', bench.ROOT / 'tools/reasoning_experiments.py', bench.ROOT / 'tools/strategic_reasoning.py',
                 bench.ROOT / 'tools/reasoning_policy.py', bench.ROOT / 'tools/reasoning_confidence.py',
                 bench.ROOT / 'tests/api_http.py', bench.ROOT / 'tests/benchmark_evidence.py',
                 bench.ROOT / 'tests/coding_runner.py']
        sources = {str(path.relative_to(bench.ROOT)): bench.digest(path) for path in paths}
        bench.atomic_json(directory / 'sources.json', sources)
        for path in paths:
            target = directory / 'source-snapshot' / path.relative_to(bench.ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(path.read_bytes())
        measured = synthetic_cases()
        warmups = [
            {'id': 'warmup-arithmetic', 'task': 'Compute (2 + 3) * 4.', 'prefix': 'First, 2 + 3 = 5.'},
            {'id': 'warmup-logic', 'task': 'P is true and Q is false. Determine P and Q.', 'prefix': 'P and Q is true.'},
            {'id': 'warmup-constraint', 'task': 'Choose an even integer between 4 and 8.', 'prefix': 'Choose 6.'},
            {'id': 'warmup-tentative', 'task': 'Compute 12 + 13.', 'prefix': 'Perhaps the result is 26; I will check this hypothesis.'}]
        plan = [{'case': case, 'warmup': warmup} for warmup, group in ((True, warmups), (False, measured)) for case in group]
        # Freeze all labels and exact requests before the first inference.
        bench.atomic_json(directory / 'fixtures.json', {'origin': 'New deterministic independent generators; no benchmark input', 'cases': measured})
        bench.atomic_json(directory / 'plan.json', [{**item, 'request': request(item['case'])} for item in plan])
        for index, item in enumerate(plan):
            artifact = directory / f'{index:02d}'
            body = request(item['case'])
            bench.atomic_json(artifact / 'request.json', body)
            available = min(60, deadline - time.monotonic() - 15)
            if available <= 0:
                raise TimeoutError('Judge diagnostic deadline reached')
            start = time.monotonic()
            raw = bench.post(args.base_url, '/v1/chat/completions', body, available)
            seconds = time.monotonic() - start
            bench.atomic_json(artifact / 'response.json', raw)
            usage = usage_counts(raw)
            result = parse(raw)
            row = {'case_id': item['case']['id'], 'warmup': item['warmup'],
                   'artifact': artifact.name, 'seconds': seconds, 'usage': usage, **result}
            # Attach independent labels only after the judge response is saved.
            if not item['warmup']:
                row.update(kind=item['case']['kind'], pair=item['case']['pair'],
                           contains_error=item['case']['contains_error'])
            rows.append(row)
            bench.atomic_json(directory / 'report.json', report)
            print(f"{index + 1}/{len(plan)} {row['case_id']} valid={row['valid']} score={row['score']}", flush=True)
        selected = [row for row in rows if not row['warmup']]
        valid = [row for row in selected if row['valid']]
        negatives = [row for row in valid if not row['contains_error']]
        positives = [row for row in valid if row['contains_error']]
        pairs = {row['pair'] for row in selected if row['pair']}
        report['summary'] = {
            'measured': len(selected), 'valid': len(valid), 'invalid': len(selected) - len(valid),
            'correct_local_classifications': sum(row['score'] == int(row['contains_error']) for row in valid),
            'false_alarms': sum(row['score'] == 1 for row in negatives), 'valid_error_free_prefixes': len(negatives),
            'detected_errors': sum(row['score'] == 1 for row in positives), 'valid_wrong_prefixes': len(positives),
            'pairs_both_classified_correctly': sum(all(row['valid'] and row['score'] == int(row['contains_error'])
                for row in selected if row['pair'] == pair) for pair in pairs),
            'pairs': len(pairs), 'measured_request_seconds': sum(row['seconds'] for row in selected),
            'measured_usage': {key: sum(row['usage'][key] for row in selected) for key in ('prompt_tokens', 'completion_tokens', 'total_tokens')},
            'usage_including_excluded_warmups': {key: sum(row['usage'][key] for row in rows) for key in ('prompt_tokens', 'completion_tokens', 'total_tokens')}}
        report['limitations'] = [
            'Artificial error prevalence and narrow generators do not establish deployment precision.',
            'Local errors may be repaired later; detecting one does not justify abandoning a path.',
            'No-thinking is requested explicitly and visible reasoning must be empty; no hidden-state claim.',
            'These are fresh synthetic diagnostic cases, not benchmark tasks or router training labels.']
        report['status'] = 'completed'
    except Exception as error:
        report.update(status='incomplete', error=f'{type(error).__name__}: {error}')
        raise
    finally:
        try:
            state = bench.slots(args.base_url)
            bench.atomic_json(directory / 'final-slots.json', state)
        except Exception as error:
            state = None
            report['final_state_error'] = f'{type(error).__name__}: {error}'
        report['server_idle_after_run'] = bool(state) and not any(slot.get('is_processing', True) for slot in state)
        if not report['server_idle_after_run']:
            report['status'] = 'incomplete'
        if any(bench.digest(bench.ROOT / name) != expected for name, expected in sources.items()):
            report.update(status='incomplete', source_changed=True)
        try:
            logs = subprocess.run(['podman', 'logs', '--timestamps', args.container], capture_output=True, timeout=5)
            (directory / 'server.log').write_bytes(logs.stdout + logs.stderr)
            if logs.returncode:
                report.update(status='incomplete', server_log_error=logs.returncode)
        except Exception as error:
            report.update(status='incomplete', server_log_error=f'{type(error).__name__}: {error}')
        issued = {str(path.parent.relative_to(directory)) for path in directory.glob('*/request.json')}
        accounted = {row['artifact'] for row in rows}
        report['unaccounted_issued_requests'] = sorted(issued - accounted)
        if issued - accounted:
            report.update(status='incomplete', total_usage_known=False)
        else:
            report['total_usage_known'] = True
        report.update(finished_at=bench.utc(), elapsed_seconds=time.monotonic() - before)
        bench.atomic_json(directory / 'report.json', report)
        bench.save_index(directory, report['status'])
    print(json.dumps({key: value for key, value in report.items() if key != 'rows'}, indent=2))
    if report['status'] != 'completed':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
