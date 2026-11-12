#!/usr/bin/env -S python3 -B
"""Synthetic native control preflight; no benchmark or quality claim."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
import reasoning_benchmark as bench

CONTROL_PATH = '/v1/chat/completions/control'
TRANSITION_MARKER = '[CONTROL_PREFLIGHT_57ec8df3_TRANSITION]'


def idle(base, timeout=10):
    deadline = time.monotonic() + timeout
    while True:
        state = bench.slots(base)
        if state and all(not slot.get('is_processing', True) for slot in state):
            return state
        if time.monotonic() >= deadline:
            raise TimeoutError('Server not idle; no further generation permitted')
        time.sleep(.1)


def control(base, completion_id, action='reasoning_end'):
    body = {'id': completion_id, 'action': action}
    try:
        response = bench.post(base, CONTROL_PATH, body, 5)
        return {'request': body, 'http_status': 200, 'response': response}
    except urllib.error.HTTPError as error:
        return {'request': body, 'http_status': error.code,
                'body': error.read().decode('utf-8', errors='replace')}


def streamed(base, body, directory, force_after=None):
    """Retain every SSE line, including on error. Never retry generation."""
    bench.atomic_json(directory / 'request.json', body)
    request = urllib.request.Request(base + '/v1/chat/completions',
        json.dumps(body, ensure_ascii=False).encode('utf-8'), {'Content-Type': 'application/json'})
    events, controls, reasoning, answer, ids, usage, finishes = [], [], '', '', set(), [], []
    forced_chars = None
    done = False
    started = time.monotonic()
    with (directory / 'stream.sse').open('wb') as saved:
        with bench.urlopen(request, timeout=45) as response:
            for line in response:
                saved.write(line)
                saved.flush()
                if time.monotonic() - started > 90:
                    raise TimeoutError('Synthetic stream exceeded90s; no retry')
                if not line.startswith(b'data: '):
                    continue
                payload = line[6:].strip()
                if payload == b'[DONE]':
                    done = True
                    break
                event = json.loads(payload.decode('utf-8'))
                if event.get('error'):
                    raise ValueError('Server error event in stream')
                events.append(event)
                if event.get('id'):
                    ids.add(event['id'])
                if event.get('usage'):
                    usage.append(event['usage'])
                for choice in event.get('choices', []):
                    if choice.get('index') != 0:
                        raise ValueError('Unexpected choice index')
                    delta = choice.get('delta', {})
                    reasoning += delta.get('reasoning_content') or ''
                    answer += delta.get('content') or ''
                    if choice.get('finish_reason'):
                        finishes.append(choice['finish_reason'])
                if force_after is not None and forced_chars is None and len(reasoning) >= force_after:
                    if len(ids) != 1:
                        raise ValueError('Cannot target exactly one completion ID')
                    forced_chars = len(reasoning)
                    for number in range(2):
                        control_request = {'id': next(iter(ids)), 'action': 'reasoning_end'}
                        bench.atomic_json(directory / f'control-{number}-request.json',
                            {'request': control_request, 'at': bench.utc(),
                             'reasoning_characters_received': len(reasoning)})
                        record = control(base, next(iter(ids)))
                        record['at'] = bench.utc()
                        bench.atomic_json(directory / f'control-{number}-response.json', record)
                        controls.append(record)
                        if number == 0 and (record['http_status'] != 200 or
                                record.get('response', {}).get('success') is not True):
                            raise ValueError('Initial manual control rejected')
    result = {'ids': sorted(ids), 'reasoning': reasoning, 'answer': answer,
              'usage': usage, 'finish_reasons': finishes, 'controls': controls,
              'force_at_reasoning_characters': forced_chars,
              'reasoning_characters_after_force': len(reasoning) - forced_chars if forced_chars is not None else None,
              'seconds': time.monotonic() - started, 'done_received': done}
    bench.atomic_json(directory / 'events.json', events)
    bench.atomic_json(directory / 'result.json', result)
    if len(ids) != 1 or len(usage) != 1 or not bench.known_usage({'usage': usage[0]}):
        raise ValueError('Missing or inconsistent stream identity/usage')
    if not done or finishes != ['stop'] or not answer:
        raise ValueError('Synthetic completion did not finish normally')
    if force_after is not None and (forced_chars is None or not answer or not reasoning):
        raise ValueError('Did not exercise an active reasoning-to-answer transition')
    if force_after is not None and TRANSITION_MARKER not in reasoning + answer:
        raise ValueError('Forced sentinel absent: ACK did not establish sampler transition')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--container', required=True)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    started_at = bench.utc()
    bench.atomic_json(root / 'initial-slots.json', idle(args.base_url))
    bench.capture(root, args.container, args.base_url, root.name, 1)
    paths = [Path(__file__), *[bench.ROOT / name for name in (
        'tests/reasoning_benchmark.py', 'tests/api_http.py', 'tests/benchmark_evidence.py',
        'tests/coding_runner.py', 'tools/reasoning_policy.py', 'tools/strategic_reasoning.py',
        'tools/reasoning_profiles.py', 'tools/reasoning_experiments.py',
        'tools/reasoning_variants.py', 'tools/reasoning_confidence.py')]]
    sources = {str(path.relative_to(bench.ROOT)): bench.digest(path) for path in paths}
    bench.atomic_json(root / 'sources.json', sources)
    for path in paths:
        target = root / 'source-snapshot' / path.relative_to(bench.ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    report = {'status': 'running', 'kind': 'Synthetic functional preflight; not benchmark timing or quality', 'rows': []}
    try:
        common = {'model': 'bonsai2-27b', 'reasoning_effort': 'medium',
                  'max_tokens': 2048, 'temperature': 0, 'seed': 4711,
                  'cache_prompt': False, 'reasoning_budget_tokens': -1,
                  'reasoning_budget_message': ''}
        identity = json.loads((root / 'identity.json').read_text())
        # Body -1 falls back to the native server default. Retain the process
        # arguments and reject an explicit server-wide automatic budget.
        argv = identity['argv']
        if any(arg.startswith('--reasoning-budget') or arg.startswith('--thinking-budget')
               for arg in argv):
            raise ValueError('Automatic server budget override requires separate verification')
        environment = identity['container'].get('Config', {}).get('Env', [])
        if any(setting.startswith(('LLAMA_ARG_THINK_BUDGET=', 'LLAMA_ARG_REASONING_BUDGET='))
               for setting in environment):
            raise ValueError('Automatic environment budget override requires separate verification')
        report['automatic_budget'] = 'Explicit request -1; no server CLI budget override; pinned server option defaults to -1'
        # No task, answer or test from the benchmark fixtures is read here.
        for name, prompt, threshold in (
            ('unicode', 'Copy exactly: Zürich 𠮷 🦊. Do not add other text.', None),
            ('arithmetic', 'Compute 237 * 419. Put only the result on the last line.', None),
            ('controlled', 'Find the smallest positive integer divisible by17,23 and29. Explain your calculation briefly.', 80)):
            directory = root / name
            directory.mkdir()
            body = dict(common, messages=[{'role': 'user', 'content': prompt}])
            bench.atomic_json(directory / 'plain-request.json', body)
            plain = bench.post(args.base_url, '/v1/chat/completions', body, 90)
            bench.atomic_json(directory / 'plain-response.json', plain)
            if not bench.known_usage(plain) or plain['choices'][0]['finish_reason'] != 'stop':
                raise ValueError('Plain synthetic request incomplete; no more generation')
            bench.atomic_json(directory / 'idle-after-plain.json', idle(args.base_url))
            body.update(stream=True, stream_options={'include_usage': True})
            if threshold is not None:
                body['reasoning_control'] = True
                # A forced-only sentinel proves that the sampler acted. It is
                # not present in the prompt and is never a benchmark policy.
                body['reasoning_budget_message'] = '\n' + TRANSITION_MARKER + '\n'
                marker_directory = directory / 'armed-marker-untriggered'
                marker_directory.mkdir()
                marker_control = streamed(args.base_url, body, marker_directory)
                bench.atomic_json(marker_directory / 'idle-after.json', idle(args.base_url))
                if TRANSITION_MARKER in marker_control['reasoning'] + marker_control['answer']:
                    raise ValueError('Sentinel appeared without manual control')
                if (marker_control['answer'] != (plain['choices'][0]['message'].get('content') or '')
                        or marker_control['reasoning'] != (plain['choices'][0]['message'].get('reasoning_content') or '')
                        or marker_control['usage'] != [plain['usage']]):
                    raise ValueError('Armed marker control changed the untriggered completion')
            result = streamed(args.base_url, body, directory, threshold)
            bench.atomic_json(directory / 'idle-after.json', idle(args.base_url))
            message = plain['choices'][0]['message']
            row = {'case': name, 'plain_usage': plain['usage'], 'stream_usage': result['usage'][0],
                   'uncontrolled_visible_equal': result['answer'] == (message.get('content') or '') if threshold is None else None,
                   'uncontrolled_reasoning_equal': result['reasoning'] == (message.get('reasoning_content') or '') if threshold is None else None,
                   'force_exercised': result['force_at_reasoning_characters'] is not None,
                   'stream_finish': result['finish_reasons']}
            report['rows'].append(row)
            if threshold is None and (not row['uncontrolled_visible_equal'] or not row['uncontrolled_reasoning_equal']):
                raise ValueError('Uncontrolled stream text differs from plain completion')
            if threshold is None:
                if row['plain_usage'] != row['stream_usage']:
                    raise ValueError('Uncontrolled streaming changed actual usage')
                armed_directory = directory / 'armed-untriggered'
                armed_directory.mkdir()
                armed = streamed(args.base_url, dict(body, reasoning_control=True), armed_directory)
                bench.atomic_json(armed_directory / 'idle-after.json', idle(args.base_url))
                if any(armed[key] != result[key] for key in ('answer', 'reasoning', 'usage')):
                    raise ValueError('Arming without firing changed the completion')
            if threshold is not None:
                late = control(args.base_url, result['ids'][0])
                bench.atomic_json(directory / 'late-control.json', late)
                if late.get('response', {}).get('success') is not False:
                    raise ValueError('Completed completion was not rejected by control')
        # No generation follows these invalid-control checks.
        unknown = control(args.base_url, 'chatcmpl-nonexistent-preflight')
        bench.atomic_json(root / 'unknown-control.json', unknown)
        if unknown.get('response', {}).get('success') is not False:
            raise ValueError('Unknown completion ID was not rejected')
        invalid = control(args.base_url, 'chatcmpl-nonexistent-preflight', 'invalid')
        bench.atomic_json(root / 'invalid-action.json', invalid)
        if invalid['http_status'] != 400:
            raise ValueError('Invalid action was not rejected')
        report['status'] = 'passed'
        report['limitation'] = 'Forced sentinel and final usage establish this synthetic transition, not correctness or exact force-token position.'
    except Exception as error:
        report['status'] = 'failed'
        report['error'] = f'{type(error).__name__}: {error}'
    finally:
        try:
            bench.atomic_json(root / 'final-slots.json', idle(args.base_url))
        except Exception as error:
            report['idle_error'] = str(error)
            report['status'] = 'failed'
        try:
            logs = subprocess.run(['podman', 'logs', '--timestamps', '--since', started_at, args.container], capture_output=True, timeout=5, check=True)
            (root / 'server.log').write_bytes(logs.stdout + logs.stderr)
            report['native_trace_log_observed'] = b'forced into forcing state (manual transition)' in logs.stdout + logs.stderr
        except Exception as error:
            report['status'] = 'failed'
            report['log_error'] = str(error)
        try:
            unchanged = all(bench.digest(bench.ROOT / name) == expected for name, expected in sources.items())
        except Exception as error:
            unchanged = False
            report['source_check_error'] = str(error)
        if not unchanged:
            report['status'] = 'failed'
            report['error'] = 'Source changed during preflight'
        unknown = []
        known = []
        for request_path in sorted(root.rglob('*request.json')):
            if request_path.name.startswith('control-'):
                continue
            response_path = request_path.with_name('plain-response.json' if request_path.name == 'plain-request.json' else 'result.json')
            try:
                response = json.loads(response_path.read_text())
                usage = response['usage'] if request_path.name == 'plain-request.json' else response['usage'][0]
                if not bench.known_usage({'usage': usage}):
                    raise ValueError('Unvalidated usage')
                known.append(usage)
            except Exception:
                unknown.append(str(request_path.relative_to(root)))
        report['generation_requests_without_validated_usage'] = unknown
        report['total_usage_known'] = not unknown
        report['known_total_tokens_lower_bound'] = sum(usage['total_tokens'] for usage in known)
        report['total_tokens'] = None if unknown else report['known_total_tokens_lower_bound']
        bench.atomic_json(root / 'report.json', report)
        bench.save_index(root, report['status'])
    print(json.dumps(report, indent=2))
    if report['status'] != 'passed':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
