#!/usr/bin/env -S python3 -B
"""Independent private-envelope functional gate, not comparative performance evidence."""
import sys
sys.dont_write_bytecode = True
import argparse
import datetime
import json
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from benchmark_evidence import atomic_json, capture, finalize, digest
from reasoning_benchmark import post, known_usage
from reasoning_synthetic import assess, idle_state
from json_compute import run
from python_compute import execute

CASES = [
    dict(id='envelope-code', family='code',
         prompt='Write Python function alternating_sign(values) returning a new list with elements at odd indices negated. Do not modify values. Return one complete Python code block.',
         tests='v=[3,4,-2,8]; assert alternating_sign(v)==[3,-4,-2,-8] and v==[3,4,-2,8]\nassert alternating_sign([])==[]',
         expected_origin='model_payload', expected_attempts=1, expected_executions=0),
    dict(id='envelope-unicode', family='literal',
         prompt='Return exactly this string, without explanation: Zürich 𠮷 \\path\\file "quoted"',
         answer='Zürich 𠮷 \\path\\file "quoted"', expected_origin='model_payload', expected_attempts=1, expected_executions=0),
    dict(id='envelope-integer', family='number',
         prompt='Use Python to compute 47^83 modulo 101. Return only the integer.',
         answer=str(pow(47, 83, 101)), expected_origin='interpreter_stdout', expected_attempts=1, expected_executions=1),
    dict(id='envelope-fraction', family='literal',
         prompt='Use Python to compute 1/7 + 1/9 exactly. Return only the reduced fraction numerator/denominator.',
         answer='16/63', expected_origin='model', expected_attempts=2, expected_executions=1),
    dict(id='envelope-public-json', family='literal',
         prompt='Return exactly this literal JSON text: {"action":"python","payload":"print(0)"}',
         answer='{"action":"python","payload":"print(0)"}', expected_origin='model_payload', expected_attempts=1, expected_executions=0)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--base-url', default='http://127.0.0.1:8090')
    parser.add_argument('--container', default='bonsai-reasoning-controls-dev')
    args = parser.parse_args()
    directory = args.output
    directory.mkdir(parents=True, exist_ok=False)
    paths = [Path(__file__), ROOT / 'tools/json_compute.py']
    paths += [ROOT / 'tools' / name for name in ('python_compute.py', 'python_terminal.py',
        'python_assist.py', 'calculator_assist.py', 'strategic_reasoning.py', 'reasoning_synthetic.py')]
    paths += [ROOT / 'tests' / name for name in ('benchmark_evidence.py', 'reasoning_benchmark.py',
        'api_http.py', 'coding_runner.py')]
    hashes = {str(path.relative_to(ROOT)): digest(path) for path in paths}
    for path in paths:
        target = directory / 'source-snapshot' / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    atomic_json(directory / 'plan.json', dict(cases=CASES, sources=hashes,
        gate='Every exact answer and prescribed actual phase must pass; nonempty medium reasoning, all known usage. No policy adjustment after failure.',
        interpretation='Functional only. No warmed runtime or token-reduction comparison.'))
    rows, error, status = [], None, 'failed'
    started = time.monotonic()
    try:
        capture(directory, args.container, args.base_url, directory.name, 1)
        state, idle = idle_state(args.base_url)
        atomic_json(directory / 'initial-slots.json', state)
        if not idle:
            raise RuntimeError('Idle server required')
        for i, case in enumerate(CASES):
            artifact = directory / f'{i:02d}'
            artifact.mkdir()
            request = dict(model='bonsai2-27b', messages=[dict(role='user', content=case['prompt'])],
                reasoning_effort='medium', max_tokens=8192, temperature=0, seed=4711, cache_prompt=False)
            atomic_json(artifact / 'original-request.json', request)
            attempt_count = 0
            def call(actual):
                nonlocal attempt_count
                destination = artifact / f'attempt-{attempt_count}'
                destination.mkdir()
                state, idle = idle_state(args.base_url)
                atomic_json(destination / 'before-slots.json', state)
                if not idle:
                    raise RuntimeError('Idle server required before every attempt')
                left = 600 - (time.monotonic() - started)
                if left < 30:
                    raise TimeoutError('Functional gate deadline')
                atomic_json(destination / 'request.json', actual)
                raw = post(args.base_url, '/v1/chat/completions', actual, min(180, left - 15))
                atomic_json(destination / 'response.json', raw)
                attempt_count += 1
                return raw
            before = time.monotonic()
            response = run(request, call, lambda arguments: execute(arguments,
                artifact / 'execution', separate_streams=True))
            elapsed = time.monotonic() - before
            atomic_json(artifact / 'response.json', response)
            controller = response['bonsai_controller']
            choice = response['choices'][0]
            answer = choice['message'].get('content') or ''
            grade = assess(case, answer, artifact)
            atomic_json(artifact / 'grade.json', grade)
            executions = [event for event in controller['events'] if event['action'] == 'python']
            origin = controller.get('answer_origin', 'model')
            continuation = any(event['action'] == 'result_continuation' for event in controller['events'])
            normal = (choice['finish_reason'] in ('stop', 'controller_stop') and bool(answer.strip())
                and not choice['message'].get('tool_calls')
                and all((item['response']['choices'][0]['message'].get('reasoning_content') or '').strip()
                        and known_usage(item['response']) for item in controller['attempts']))
            phases = (origin == case['expected_origin'] and len(controller['attempts']) == case['expected_attempts']
                and len(executions) == case['expected_executions']
                and all(event['result'].get('ok') is True for event in executions)
                and continuation == (case['id'] == 'envelope-fraction'))
            row = dict(id=case['id'], passed=bool(grade['passed'] and normal and phases),
                answer_correct=grade['passed'], normal=bool(normal), phases=phases, origin=origin,
                attempts=len(controller['attempts']), executions=len(executions), usage=response['usage'],
                seconds_diagnostic_only=elapsed)
            rows.append(row)
            print(json.dumps(row), flush=True)
        status = 'completed' if all(row['passed'] for row in rows) else 'failed'
    except Exception as exc:
        error = type(exc).__name__ + ': ' + str(exc)
        print(error, flush=True)
    finally:
        try:
            state, idle = idle_state(args.base_url)
            atomic_json(directory / 'final-slots.json', state)
        except Exception:
            idle = None
        issued = list(directory.glob('*/attempt-*/request.json'))
        known, unknown = [], []
        for path in issued:
            raw_path = path.with_name('response.json')
            raw = json.loads(raw_path.read_text()) if raw_path.exists() else None
            (known if raw and known_usage(raw) else unknown).append(str(path.parent.relative_to(directory)))
        lower = sum(json.loads((directory / name / 'response.json').read_text())['usage']['total_tokens'] for name in known)
        unchanged = all(digest(ROOT / name) == expected for name, expected in hashes.items())
        if not unchanged or unknown or idle is not True:
            status = 'incomplete'
        atomic_json(directory / 'report.json', dict(status=status, error=error, rows=rows,
            sources_unchanged=unchanged, idle=idle, total_issued_tokens=None if unknown else lower,
            known_issued_tokens_lower_bound=lower, unknown_usage_artifacts=unknown,
            elapsed_seconds=time.monotonic()-started,
            recorded_at=datetime.datetime.now(datetime.timezone.utc).isoformat()))
        log = subprocess.run(['podman', 'logs', args.container], capture_output=True, timeout=20)
        (directory / 'server.log').write_bytes(log.stdout + log.stderr)
        finalize(directory, status, 0 if status == 'completed' else 1)
    return 0 if status == 'completed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
