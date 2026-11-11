#!/usr/bin/env -S python3 -B
"""Fixed three-prompt synthetic binary-judge diagnostic; no active routing."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
import subprocess
import time
from pathlib import Path
import reasoning_benchmark as bench
from reasoning_judge import PANEL, synthetic_cases, panel_request, panel_parse
from reasoning_diagnostics import usage_counts


def summarize(rows):
    valid = [row for row in rows if row['valid']]
    positives = [row for row in valid if row['contains_error']]
    negatives = [row for row in valid if not row['contains_error']]
    pairs = {row['pair'] for row in rows if row['pair']}
    return {
        'measured': len(rows), 'valid': len(valid), 'invalid': len(rows)-len(valid),
        'raw_digit_counts': {str(digit): sum(row['raw_digit'] == digit for row in valid) for digit in (0, 1)},
        'correct_local_classifications': sum(row['score'] == int(row['contains_error']) for row in valid),
        'detected_errors': sum(row['score'] == 1 for row in positives), 'valid_wrong_prefixes': len(positives),
        'false_alarms': sum(row['score'] == 1 for row in negatives), 'valid_error_free_prefixes': len(negatives),
        'pairs_both_correct': sum(all(row['valid'] and row['score'] == int(row['contains_error'])
            for row in rows if row['pair'] == pair) for pair in pairs), 'pairs': len(pairs),
        'request_seconds': sum(row['seconds'] for row in rows),
        'usage': {key: sum(row['usage'][key] for row in rows)
                  for key in ('prompt_tokens', 'completion_tokens', 'total_tokens')}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--container', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--success-probe-run', type=Path,
                        help='Instead run the fixed task/prefix probability diagnostic on archived delimiter128 evidence')
    args = parser.parse_args()
    directory = args.output.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    deadline = started + 1180
    rows, sources = [], {}
    report = {'kind': 'Fixed synthetic prompt/coding diagnostic; no benchmark grading or active routing',
              'started_at': bench.utc(), 'status': 'running', 'rows': rows}
    try:
        state = bench.slots(args.base_url)
        bench.atomic_json(directory / 'initial-slots.json', state)
        if not state or any(slot.get('is_processing', True) for slot in state):
            raise ValueError('Requires an idle server')
        bench.capture(directory, args.container, args.base_url, directory.name, 1)
        variants, make_request, parse_response, summarize_rows = PANEL, panel_request, panel_parse, summarize
        paths = [Path(__file__), bench.ROOT / 'tools/reasoning_judge.py',
                 bench.ROOT / 'tools/reasoning_diagnostics.py', bench.ROOT / 'tests/reasoning_benchmark.py',
                 bench.ROOT / 'tests/api_http.py', bench.ROOT / 'tests/benchmark_evidence.py',
                 bench.ROOT / 'tests/coding_runner.py', bench.ROOT / 'tools/reasoning_variants.py', bench.ROOT / 'tools/reasoning_experiments.py',
                 bench.ROOT / 'tools/strategic_reasoning.py', bench.ROOT / 'tools/reasoning_policy.py',
                 bench.ROOT / 'tools/reasoning_confidence.py']
        paths.append(bench.ROOT / 'tools/reasoning_success_probe.py')
        sources = {str(path.relative_to(bench.ROOT)): bench.digest(path) for path in paths}
        bench.atomic_json(directory / 'sources.json', sources)
        for path in paths:
            target = directory / 'source-snapshot' / path.relative_to(bench.ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(path.read_bytes())
        cases = synthetic_cases(7491303)
        warmups = [next(case for case in synthetic_cases(7491304) if case['kind'] == kind)
                   for kind in ('arithmetic', 'logic', 'constraint', 'tentative')]
        if args.success_probe_run:
            import reasoning_success_probe as success
            cases, warmups, source_index = success.archived_cases(args.success_probe_run)
            variants, make_request, parse_response, summarize_rows = (
                success.VARIANTS, success.request, success.parse, success.summarize)
            report['source_run'] = str(args.success_probe_run.resolve())
            report['source_run_index_sha256'] = source_index
            old_identity = json.loads((args.success_probe_run / 'identity.json').read_text())
            new_identity = json.loads((directory / 'identity.json').read_text())
            for key in ('image_id', 'container_id', 'argv', 'executable', 'models'):
                if old_identity[key] != new_identity[key]:
                    raise ValueError('Runtime differs from observed attempt: ' + key)
        plan = []
        for warmup, group in ((True, warmups), (False, cases)):
            for index, case in enumerate(group):
                # Cyclic ordering balances each measured variant's positions.
                offset = index % len(variants)
                order = variants[offset:] + variants[:offset]
                for variant in order:
                    plan.append({'warmup': warmup, 'variant': variant, 'case': case,
                                 'request': make_request(case, variant)})
        bench.atomic_json(directory / 'fixtures.json', {'seed': None if args.success_probe_run else 7491303, 'cases': cases})
        bench.atomic_json(directory / 'plan.json', plan)
        for index, item in enumerate(plan):
            artifact = directory / f'{index:03d}'
            bench.atomic_json(artifact / 'request.json', item['request'])
            available = min(60, deadline-time.monotonic()-15)
            if available <= 0:
                raise TimeoutError('Diagnostic deadline reached')
            before = time.monotonic()
            raw = bench.post(args.base_url, '/v1/chat/completions', item['request'], available)
            seconds = time.monotonic()-before
            bench.atomic_json(artifact / 'response.json', raw)
            row = {'artifact': artifact.name, 'variant': item['variant'], 'warmup': item['warmup'],
                   'case_id': item['case']['id'], 'seconds': seconds, 'usage': usage_counts(raw),
                   **parse_response(raw, item['variant'])}
            # Labels are joined only after raw request/response persistence.
            row.update(pair=item['case']['pair'], kind=item['case']['kind'])
            if args.success_probe_run:
                row.update({key:item['case'][key] for key in ('outcome', 'original_reasoning_characters',
                           'prefix_characters', 'prefix_is_entire_reasoning')})
            else:
                row['contains_error'] = item['case']['contains_error']
            rows.append(row)
            bench.atomic_json(directory / 'report.json', report)
            print(f"{index+1}/{len(plan)} {row['variant']} {row['case_id']} valid={row['valid']} error={row['score']}", flush=True)
        report['summary'] = {variant: summarize_rows([row for row in rows if not row['warmup'] and row['variant'] == variant]) for variant in variants}
        report['usage_including_excluded_warmups'] = {key: sum(row['usage'][key] for row in rows)
            for key in ('prompt_tokens', 'completion_tokens', 'total_tokens')}
        report['limitations'] = [
            'Diagnostic prompt development on narrow artificial families, not population validation.',
            'New RNG seed reuses family templates; logical forms can recur from J1.',
            'Synthetic demonstration examples are fixed before inference and not benchmark-derived.',
            'No pruning or repair; detecting a local error does not prove continuation should stop.',
            'Reversed coding has fixed semantic remapping and cannot be reinterpreted after results.']
        if args.success_probe_run:
            report['kind'] = 'Passive archived first-attempt probability diagnostic; no active routing or threshold fitting'
            common = set.intersection(*({row['case_id'] for row in rows
                if not row['warmup'] and row['variant'] == variant and row['valid']} for variant in variants))
            report['common_valid_tasks'] = len(common)
            report['common_valid_summary'] = {variant:summarize_rows([row for row in rows
                if not row['warmup'] and row['variant'] == variant and row['case_id'] in common]) for variant in variants}
            report['limitations'] = [
                'Known development screen with six negative outcomes; not independent calibration or population validation.',
                'Prefix uses Unicode code points, never native token boundaries; it may contain the entire reasoning field.',
                'Labels apply only to selected first attempts; no fallback outcome labels an unseen initial attempt.',
                'Brier prevalence reference is retrospective, not an available calibrated routing prediction.',
                'All judge costs are additional; no saved tokens or faster controller is established.']
        report['status'] = 'completed'
    except Exception as error:
        report.update(status='incomplete', error=f'{type(error).__name__}: {error}')
        raise
    finally:
        try:
            state = bench.slots(args.base_url)
            bench.atomic_json(directory / 'final-slots.json', state)
            report['server_idle_after_run'] = bool(state) and not any(slot.get('is_processing', True) for slot in state)
        except Exception as error:
            report.update(server_idle_after_run=False, final_state_error=f'{type(error).__name__}: {error}')
        if not report['server_idle_after_run']:
            report['status'] = 'incomplete'
        if any(bench.digest(bench.ROOT / name) != expected for name, expected in sources.items()):
            report.update(status='incomplete', source_changed=True)
        try:
            logs = subprocess.run(['podman', 'logs', '--timestamps', args.container], capture_output=True, timeout=5)
            (directory / 'server.log').write_bytes(logs.stdout+logs.stderr)
            if logs.returncode:
                report.update(status='incomplete', server_log_error=logs.returncode)
        except Exception as error:
            report.update(status='incomplete', server_log_error=f'{type(error).__name__}: {error}')
        issued = {str(path.parent.relative_to(directory)) for path in directory.glob('*/request.json')}
        report['unaccounted_issued_requests'] = sorted(issued-{row['artifact'] for row in rows})
        report['total_usage_known'] = not report['unaccounted_issued_requests']
        if not report['total_usage_known']:
            report['status'] = 'incomplete'
        report.update(finished_at=bench.utc(), elapsed_seconds=time.monotonic()-started)
        bench.atomic_json(directory / 'report.json', report)
        bench.save_index(directory, report['status'])
    print(json.dumps({key:value for key,value in report.items() if key != 'rows'}, indent=2))
    if report['status'] != 'completed':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
