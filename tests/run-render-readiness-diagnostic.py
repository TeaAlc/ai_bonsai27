#!/usr/bin/env -S python3 -B
"""Independent diagnostic only: no finalization, stopping or quality claim."""
import sys
sys.dont_write_bytecode = True
import json
import shutil
import subprocess
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
import reasoning_benchmark as bench
from reasoning_path_judge import QUESTION, parse_judge


def main():
    fixture = ROOT / 'data/research/strategic-20261112/independent-render-readiness-cases.json'
    data = json.loads(fixture.read_text())
    output = ROOT / 'results/strategic-20261112/independent-render-readiness'
    output.mkdir(parents=True, exist_ok=False)
    questions = {'original': QUESTION, 'render-readiness': data['candidate_question']}
    plan = [(case, arm, True) for arm in questions for case in data['warmups']]
    for index, case in enumerate(data['cases']):
        # Alternate by pair, so each readiness label has both arm orders.
        order = list(questions) if (index // 2) % 2 == 0 else list(reversed(questions))
        plan.extend((case, arm, False) for arm in order)
    bench.atomic_json(output / 'plan.json', plan)
    snapshot = [Path(__file__), fixture, *sorted((ROOT / 'tools').glob('*.py')),
                ROOT / 'tests/reasoning_benchmark.py', ROOT / 'tests/benchmark_evidence.py',
                ROOT / 'tests/api_http.py', ROOT / 'tests/coding_runner.py']
    sources = {str(path): bench.digest(path) for path in snapshot}
    bench.atomic_json(output / 'sources.json', sources)
    for index, path in enumerate(snapshot):
        shutil.copyfile(path, output / f'source-{index:02d}-{path.name}')
    report = dict(status='running', purpose=data['purpose'], started_at=bench.utc(),
                  fixture_sha256=bench.digest(fixture), rows=[], frozen_gate=data['gate'])
    samples, stop = [], threading.Event()
    monitor = threading.Thread(target=bench.telemetry, args=(stop, samples), daemon=True)
    monitor.start()

    def idle(path):
        slots = bench.slots('http://127.0.0.1:8090')
        bench.atomic_json(path, slots)
        if not slots or any(slot.get('is_processing', True) for slot in slots):
            raise RuntimeError('Idle GPU slots not confirmed')

    try:
        idle(output / 'initial-slots.json')
        bench.capture(output, 'bonsai-reasoning-cache-dev', 'http://127.0.0.1:8090', output.name, 1)
        for number, (case, arm, warmup) in enumerate(plan):
            directory = output / f'call-{number:03d}'
            directory.mkdir()
            body = dict(model='bonsai2-27b', messages=[
                dict(role='system', content=questions[arm]),
                dict(role='user', content=json.dumps(dict(messages=[dict(role='user', content=case['task'])],
                    partial_solution=case['draft']), ensure_ascii=False))],
                chat_template_kwargs={'enable_thinking': False}, reasoning_effort='medium',
                max_tokens=8, temperature=0, seed=4711, cache_prompt=True, id_slot=1)
            idle(directory / 'initial-slots.json')
            bench.atomic_json(directory / 'request.json', body)
            started = time.monotonic()
            raw = bench.post('http://127.0.0.1:8090', '/v1/chat/completions', body, 30)
            elapsed = time.monotonic() - started
            bench.atomic_json(directory / 'response.json', raw)
            idle(directory / 'final-slots.json')
            if not bench.known_usage(raw):
                raise RuntimeError('Unknown actual usage')
            valid, prediction, error = True, None, None
            try:
                prediction = parse_judge(raw)
            except ValueError as failure:
                valid, error = False, str(failure)
            row = dict(id=case['id'], arm=arm, warmup=warmup, ready=case['ready'],
                       prediction=prediction, valid=valid, error=error, seconds=elapsed,
                       artifact=directory.name, **raw['usage'])
            report['rows'].append(row)
            bench.atomic_json(output / 'report.json', report)
            print(f"{number+1}/{len(plan)} {arm} {case['id']} ready={case['ready']} prediction={prediction} C={raw['usage']['completion_tokens']}", flush=True)
        report['status'] = 'completed'
    except Exception as failure:
        report.update(status='incomplete', error=f'{type(failure).__name__}: {failure}')
    finally:
        stop.set()
        monitor.join(timeout=3)
        bench.atomic_json(output / 'gpu-telemetry.json', samples)
        try:
            idle(output / 'final-slots.json')
            logs = subprocess.run(['podman', 'logs', '--timestamps', '--since', report['started_at'],
                                   'bonsai-reasoning-cache-dev'], check=True, capture_output=True, timeout=10)
            (output / 'server.log').write_bytes(logs.stdout + logs.stderr)
            report['sources_unchanged'] = all(bench.digest(Path(name)) == value for name, value in sources.items())
            if not report['sources_unchanged']:
                raise RuntimeError('Source changed during diagnostic')
        except Exception as failure:
            report.update(status='incomplete', finalization_error=str(failure))
        report['summary'] = {}
        for arm in questions:
            group = [row for row in report['rows'] if not row['warmup'] and row['arm'] == arm]
            report['summary'][arm] = dict(cases=len(group), valid=sum(row['valid'] for row in group),
                true_yes=sum(row['ready'] and row['prediction'] is True for row in group),
                false_yes=sum(not row['ready'] and row['prediction'] is True for row in group),
                false_no=sum(row['ready'] and row['prediction'] is False for row in group),
                true_no=sum(not row['ready'] and row['prediction'] is False for row in group),
                **{key: sum(row[key] for row in group) for key in ('completion_tokens', 'prompt_tokens', 'seconds')})
        candidate = report['summary']['render-readiness']
        report['diagnostic_gate_passed'] = (report['status'] == 'completed' and candidate['cases'] == 16
            and candidate['valid'] == 16 and candidate['false_yes'] == 0 and candidate['true_yes'] >= 7)
        known_costs, unknown = [], []
        for path in sorted(output.glob('call-*/request.json')):
            raw_path = path.with_name('response.json')
            if not raw_path.exists():
                unknown.append(str(path.relative_to(output)))
                continue
            raw = json.loads(raw_path.read_text())
            if bench.known_usage(raw):
                known_costs.append(raw['usage'])
            else:
                unknown.append(str(raw_path.relative_to(output)))
        report['all_generated_including_warmups'] = sum(usage['completion_tokens'] for usage in known_costs)
        report['all_known_input_including_warmups'] = sum(usage['prompt_tokens'] for usage in known_costs)
        report['all_known_returned_calls'] = len(known_costs)
        report['unknown_cost_artifacts'] = unknown
        if unknown:
            report.update(status='incomplete', diagnostic_gate_passed=False)
        report['finished_at'] = bench.utc()
        bench.atomic_json(output / 'report.json', report)
        bench.save_index(output, report['status'])
        print(json.dumps({key: value for key, value in report.items() if key != 'rows'}, indent=2), flush=True)
    return 0 if report['status'] == 'completed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
