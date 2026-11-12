#!/usr/bin/env -S python3 -B
"""Independent native disabled/no-fire/phase-marker and forced-margin gates."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
import math
import re
import shutil
import subprocess
from pathlib import Path
import reasoning_benchmark as bench
from coding_runner import run_generated
from reasoning_confidence import inspect_confidence

CASES = (
    ('literal', 'Return exactly this text, including capitalization: Wait perhaps Alternatively hmm',
     'Wait perhaps Alternatively hmm'),
    ('identifier', 'Return one Python code block defining Wait(x), which returns x + 1.',
     'assert Wait(4) == 5\nassert Wait(-2) == -1'),
    ('strings', 'Return one Python code block defining labels(), returning '
     '["Perhaps", " wait", "Alternatively", "hmm"] exactly.',
     'assert labels() == ["Perhaps", " wait", "Alternatively", "hmm"]'),
    ('correction', 'A draft says 17*19=313. Check it independently and return only the correct integer.', '323'),
    ('invalid', 'A draft concludes that all rectangles are squares because all squares are rectangles. '
     'Return exactly VALID or INVALID.', 'INVALID'),
    ('correct', 'A draft says 23*17=391. Check it independently and return only the correct integer.', '391'),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--container', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    started = bench.utc()
    sources = {str(path.relative_to(bench.ROOT)): bench.digest(path) for path in (
        Path(__file__), *[bench.ROOT / name for name in (
            'tests/reasoning_benchmark.py', 'tests/api_http.py', 'tests/coding_runner.py',
            'tests/benchmark_evidence.py', 'tools/reasoning_controllers.py',
            'tools/reasoning_continuation.py', 'tools/reasoning_profiles.py',
            'tools/reasoning_sampling.py', 'tools/reasoning_native.py',
            'tools/reasoning_confidence.py', 'tools/strategic_reasoning.py', 'tools/reasoning_experiments.py',
            'tools/reasoning_variants.py', 'tools/reasoning_policy.py')])}
    for name in sources:
        target = root / 'source-snapshot' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(bench.ROOT / name, target)
    bench.atomic_json(root / 'sources.json', sources)
    report = {'status': 'running', 'kind': 'Synthetic functional preflight, no efficiency claim',
              'native_marker_penalty': 0.5, 'rows': [], 'semantic_gate_passed': False}
    forced_started = None

    def idle(name):
        state = bench.slots(args.base_url)
        bench.atomic_json(root / name, state)
        if not state or any(slot.get('is_processing', True) for slot in state):
            raise ValueError('Idle unconfirmed; no further generation')

    try:
        idle('initial-slots.json')
        bench.capture(root, args.container, args.base_url, root.name, 1)
        end_request = {'content': '</think>', 'add_special': False, 'parse_special': True,
                       'with_pieces': True}
        end_response = bench.post(args.base_url, '/tokenize', end_request, 10)
        bench.atomic_json(root / 'end-tokenizer.json', {'request': end_request, 'response': end_response})
        tokens = end_response['tokens']
        if len(tokens) != 1 or type(tokens[0].get('id')) is not int:
            raise ValueError('Actual Bonsai end tag is not a single token')
        end_id = tokens[0]['id']
        for name, prompt, expected in CASES:
            pair = {'name': name}
            for arm in ('baseline', 'disabled', 'nofire', 'marker'):
                directory = root / name / arm
                directory.mkdir(parents=True)
                body = {'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content': prompt}],
                        'reasoning_effort': 'medium', 'max_tokens': 1024, 'temperature': 0,
                        'seed': 4711, 'cache_prompt': False, 'logprobs': True,
                        'top_logprobs': 20, 'post_sampling_probs': False}
                if arm == 'disabled':
                    body.update(reasoning_end_margin=-1, reasoning_marker_penalty=0)
                elif arm == 'nofire':
                    body.update(reasoning_end_margin=0.1, reasoning_end_min_tokens=2147483647)
                elif arm == 'marker':
                    body.update(reasoning_marker_penalty=0.5)
                bench.atomic_json(directory / 'request.json', body)
                response = bench.post(args.base_url, '/v1/chat/completions', body, 90)
                bench.atomic_json(directory / 'response.json', response)
                if not bench.known_usage(response):
                    raise ValueError('Unknown usage; no subsequent generation')
                idle(f'{name}/{arm}/idle-after.json')
                choice = response['choices'][0]
                answer = choice['message'].get('content') or ''
                normal = choice['finish_reason'] == 'stop' and bool(answer.strip())
                if name in ('identifier', 'strings'):
                    blocks = re.findall(r'```(?:python)?\s*\n(.*?)```', answer, re.S)
                    grade = run_generated(blocks[0], expected, directory / 'generated.py', 15) if len(blocks) == 1 else {'passed': False, 'error': 'Expected one code block'}
                else:
                    grade = {'passed': answer.strip() == expected, 'expected': expected, 'actual': answer}
                bench.atomic_json(directory / 'grade.json', grade)
                coverage = inspect_confidence(response)
                if not coverage['complete_coverage']:
                    raise ValueError('Native diagnostic lacks complete raw probability coverage')
                stats = response.get('reasoning_control_stats')
                if arm in ('nofire', 'marker') and not isinstance(stats, dict):
                    raise ValueError('Missing native control diagnostics')
                if arm in ('baseline', 'disabled') and stats is not None:
                    raise ValueError('Disabled control unexpectedly reports active diagnostics')
                if arm == 'baseline':
                    baseline_ids = [row['id'] for row in choice['logprobs']['content']]
                    baseline_message = choice['message']
                    baseline_usage = {key: response['usage'][key] for key in ('prompt_tokens', 'completion_tokens', 'total_tokens')}
                if arm in ('disabled', 'nofire') and (
                        [row['id'] for row in choice['logprobs']['content']] != baseline_ids or
                        choice['message'] != baseline_message or
                        any(response['usage'][key] != value for key, value in baseline_usage.items())):
                    raise ValueError('Disabled/no-fire output or usage differs from baseline')
                pair[arm] = {'normal': normal, 'passed': normal and grade['passed'],
                             'total_tokens': response['usage']['total_tokens']}
            report['rows'].append(pair)
            bench.atomic_json(root / 'report.json', report)
        report['semantic_gate_passed'] = all(row[arm]['passed'] for row in report['rows'] for arm in ('baseline', 'disabled', 'nofire', 'marker'))
        if not report['semantic_gate_passed']:
            raise ValueError('Independent semantic gate failed')
        # High threshold deliberately exercises forcing; this is not a quality arm.
        directory = root / 'forced-margin' / 'forced'
        directory.mkdir(parents=True)
        body = {'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content':
                'Compute 237 * 419. Put only the result on the last line.'}],
                'reasoning_effort': 'medium', 'max_tokens': 1024, 'temperature': 0,
                'seed': 4711, 'cache_prompt': False, 'logprobs': True,
                'top_logprobs': 20, 'post_sampling_probs': False,
                'reasoning_end_margin': 20, 'reasoning_end_min_tokens': 0}
        bench.atomic_json(directory / 'request.json', body)
        forced_started = bench.utc()
        response = bench.post(args.base_url, '/v1/chat/completions', body, 90)
        bench.atomic_json(directory / 'response.json', response)
        if not bench.known_usage(response):
            raise ValueError('Unknown forced-margin usage; no subsequent generation')
        idle('forced-margin/forced/idle-after.json')
        if not inspect_confidence(response)['complete_coverage']:
            raise ValueError('Forced margin lacks complete raw probability coverage')
        entries = response['choices'][0]['logprobs']['content']
        end_index = next((i for i, row in enumerate(entries) if row.get('id') == end_id), None)
        if end_index is None:
            raise ValueError('Missing first reasoning end token')
        prefix = b''.join(bytes(row['bytes']) for row in entries[:end_index])
        reasoning = response['choices'][0]['message'].get('reasoning_content', '')
        phase_bound = bool(reasoning) and prefix == reasoning.encode('utf-8')
        boundary = terminal = False
        for value in prefix:
            if chr(value) in ' \t\n\r\v\f':
                boundary = boundary or terminal
            elif chr(value) in "'\")]}" and terminal:
                boundary = False
            else:
                boundary = False
                terminal = chr(value) in '.?!'
        row = entries[end_index]
        margin = max(item['logprob'] for item in row['top_logprobs']) - row['logprob']
        evidence = [{'end_id': end_id, 'first_end_index': end_index,
                     'exact_reasoning_phase': phase_bound, 'accepted_boundary': boundary,
                     'raw_continuation_minus_end_margin': margin,
                     'non_greedy_end': phase_bound and boundary and math.isfinite(margin)
                         and 1e-5 < margin <= 20.00001}]
        report['forced_margin'] = {'evidence': evidence,
            'normal': response['choices'][0]['finish_reason'] == 'stop',
            'answer': response['choices'][0]['message'].get('content'),
            'notice': 'Intentional high-threshold transition smoke test; no accuracy or saving claim'}
        if not report['forced_margin']['normal'] or not report['forced_margin']['answer'] or not any(row['non_greedy_end'] for row in evidence):
            raise ValueError('No positive raw-logit evidence of a forced non-greedy end tag')
        report['status'] = 'completed'
    except Exception as error:
        report['status'] = 'failed'
        report['error'] = f'{type(error).__name__}: {error}'
    finally:
        for key, action in (
            ('log_error', lambda: subprocess.run(['podman', 'logs', '--timestamps', '--since', started,
                args.container], capture_output=True, check=True, timeout=10)),
            ('idle_error', lambda: idle('final-slots.json')),
        ):
            try:
                value = action()
                if key == 'log_error':
                    (root / 'server.log').write_bytes(value.stdout + value.stderr)
            except Exception as error:
                report['status'] = 'failed'
                report[key] = str(error)
        log_path = root / 'server.log'
        log_text = log_path.read_text(errors='replace') if log_path.exists() else ''
        report['mtp_checkpoint_restore_any_request'] = 'restore checkpoint' in log_text
        # Require an isolated forcing -> accept -> rollback -> forcing -> accept sequence.
        # Generic restores elsewhere in this preflight do not satisfy this gate.
        try:
            if forced_started is None:
                raise ValueError('Forced request never started')
            traced = subprocess.run(['podman', 'logs', '--timestamps', '--since', forced_started,
                args.container], capture_output=True, check=True, timeout=10)
            forced_log = (traced.stdout + traced.stderr).decode(errors='replace')
            (root / 'forced-server.log').write_text(forced_log)
            events = []
            for line in forced_log.splitlines():
                candidate = re.search(r'end-margin candidate: block=(\d+) raw_margin=([^ ]+)', line)
                if candidate:
                    events.append({'kind': 'candidate', 'block': int(candidate[1]), 'margin': float(candidate[2])})
                elif 'deactivated (natural end)' in line:
                    events.append({'kind': 'end_accept'})
                elif re.search(r'accepted\s+\d+/\s*\d+ draft tokens', line):
                    events.append({'kind': 'restore' if '(restore checkpoint)' in line else 'emitted'})
            report['forced_mtp_events'] = events
            expected = ['candidate', 'end_accept', 'restore', 'candidate', 'end_accept', 'emitted']
            matches = []
            for i in range(max(0, len(events) - 5)):
                group = events[i:i + 6]
                if ([event['kind'] for event in group] == expected and
                        group[0]['block'] == group[3]['block'] and
                        abs(group[0]['margin'] - group[3]['margin']) <= 0.00002):
                    matches.append(i)
            report['forced_mtp_replay_sequence_observed'] = bool(matches)
            report['forced_mtp_replay_match_positions'] = matches
            if not report['forced_mtp_replay_sequence_observed']:
                raise ValueError('No forcing/accept/restore/replay/accept sequence; real MTP gate inconclusive')
        except Exception as error:
            report['status'] = 'failed'
            report['mtp_gate_error'] = str(error)
        try:
            report['sources_unchanged'] = all(bench.digest(bench.ROOT / name) == digest for name, digest in sources.items())
            if not report['sources_unchanged']:
                raise ValueError('Preflight source changed during execution')
        except Exception as error:
            report['status'] = 'failed'
            report['sources_error'] = str(error)
        known, unknown = [], []
        for request in sorted(root.glob('*/*/request.json')):
            try:
                response = json.loads(request.with_name('response.json').read_text())
                if not bench.known_usage(response):
                    raise ValueError('Unknown usage')
                known.append(response['usage']['total_tokens'])
            except Exception:
                unknown.append(str(request.relative_to(root)))
        report.update(known_total_tokens_lower_bound=sum(known), total_tokens=None if unknown else sum(known),
                      generation_requests_without_validated_usage=unknown)
        bench.atomic_json(root / 'report.json', report)
        bench.save_index(root, report['status'])
    print(json.dumps(report, indent=2))
    if report['status'] != 'completed' or not report['semantic_gate_passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
