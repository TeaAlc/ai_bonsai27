#!/usr/bin/env -S python3 -B
"""Independent native equivalence gate; no development benchmark tasks."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
from pathlib import Path
import reasoning_benchmark as bench

CASES = (
    ('unicode', 'Return exactly this text, preserving the decomposed accent: café café naïve Straße'),
    ('code', 'Return one Python code block defining labels() returning ["café", "café", "🐱"].'),
    ('literal', 'Return exactly: Wait perhaps Alternatively hmm'),
    ('arithmetic', 'A draft says 17*19=313. Check independently and return the correct integer.'),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--container', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    report = {'kind': 'Independent native protocol equivalence gate, no efficacy claim',
              'status': 'running', 'rows': [], 'completion_tokens': 0,
              'issued_calls': 0, 'known_returned_calls': 0, 'unknown_cost_calls': 0,
              'known_completion_tokens_lower_bound': 0}
    sources = {str(path.relative_to(bench.ROOT)): bench.digest(path) for path in
               (Path(__file__), bench.ROOT / 'tests/reasoning_benchmark.py',
                bench.ROOT / 'tools/blackwell-reasoning-controls.patch')}
    bench.atomic_json(root / 'sources.json', sources)
    try:
        bench.capture(root, args.container, args.base_url, root.name, 1)
        for name, prompt in CASES:
            baseline = None
            for arm, settings in (
                ('baseline', {}),
                ('defaults', {'reasoning_end_check_interval': 0, 'completion_soft_checkpoint': 0}),
                ('nofire0', {'reasoning_end_margin': 12, 'reasoning_end_min_tokens': 2147483647,
                             'reasoning_end_check_interval': 0}),
                ('nofire64', {'reasoning_end_margin': 12, 'reasoning_end_min_tokens': 2147483647,
                              'reasoning_end_check_interval': 64}),
                ('nofire128', {'reasoning_end_margin': 12, 'reasoning_end_min_tokens': 2147483647,
                               'reasoning_end_check_interval': 128}),
                ('checkpoint16', {'completion_soft_checkpoint': 16}),
            ):
                directory = root / name / arm
                directory.mkdir(parents=True)
                idle = bench.slots(args.base_url)
                bench.atomic_json(directory / 'initial-slots.json', idle)
                if not idle or any(slot.get('is_processing', True) for slot in idle):
                    raise ValueError('Idle unconfirmed; no further generation')
                request = dict(model='bonsai2-27b', messages=[{'role': 'user', 'content': prompt}],
                    reasoning_effort='medium', max_tokens=1024, temperature=0, seed=4711,
                    cache_prompt=False, logprobs=True, top_logprobs=20, post_sampling_probs=False,
                    **settings)
                bench.atomic_json(directory / 'request.json', request)
                report['issued_calls'] += 1
                raw = bench.post(args.base_url, '/v1/chat/completions', request, 120)
                bench.atomic_json(directory / 'response.json', raw)
                if not bench.known_usage(raw):
                    raise ValueError('Unknown attempt cost; no further generation')
                report['completion_tokens'] += raw['usage']['completion_tokens']
                report['known_completion_tokens_lower_bound'] = report['completion_tokens']
                report['known_returned_calls'] += 1
                final_slots = bench.slots(args.base_url)
                bench.atomic_json(directory / 'final-slots.json', final_slots)
                if not final_slots or any(slot.get('is_processing', True) for slot in final_slots):
                    raise ValueError('Post-response idle not confirmed')
                if 'reasoning_end_check_interval' in settings and final_slots[0]['params'].get(
                        'reasoning_end_check_interval') != settings['reasoning_end_check_interval']:
                    raise ValueError('Sparse interval was not accepted by native slot')
                choice = raw['choices'][0]
                signature = {'message': choice['message'], 'finish_reason': choice['finish_reason'],
                    'token_ids': [item['id'] for item in choice['logprobs']['content']],
                    'usage': {key: raw['usage'][key] for key in
                              ('prompt_tokens', 'completion_tokens', 'total_tokens')}}
                if len(signature['token_ids']) != raw['usage']['completion_tokens'] or any(
                        type(token) is not int for token in signature['token_ids']):
                    raise ValueError('Incomplete raw generated token IDs')
                if baseline is None:
                    baseline = signature
                    if choice['finish_reason'] != 'stop' or not choice['message'].get('reasoning_content'):
                        raise ValueError('Independent baseline did not finish with reasoning')
                if signature != baseline:
                    raise ValueError(f'Native equivalence failure: {name}/{arm}')
                if arm == 'checkpoint16':
                    stats = raw.get('completion_checkpoint_stats')
                    if not isinstance(stats, dict):
                        raise ValueError('Live checkpoint diagnostics missing')
                    if stats.get('threshold') != 16:
                        raise ValueError('Live checkpoint threshold not honored')
                    before = stats.get('generated_before_or_at_checkpoint')
                    after = stats.get('generated_after_checkpoint')
                    count = raw['usage']['completion_tokens']
                    if (type(before) is not int or type(after) is not int or
                            before != min(count, 16) or after != max(count - 16, 0) or
                            stats.get('reached') is not (count >= 16) or
                            stats.get('continued') is not (count > 16)):
                        raise ValueError('Checkpoint token accounting does not reconcile')
                report['rows'].append({'case': name, 'arm': arm, 'equivalent': True,
                    'completion_tokens': raw['usage']['completion_tokens']})
                bench.atomic_json(root / 'report.json', report)
        for interval in (64, 128):
            directory = root / f'active-{interval}'
            directory.mkdir()
            request = dict(model='bonsai2-27b', messages=[{'role': 'user', 'content':
                'An urn contains 7 red, 5 blue and 4 green balls. Four balls are drawn without '
                'replacement. Find the exact probability that exactly two colors appear. '
                'Return the reduced fraction on the last line.'}], reasoning_effort='medium',
                max_tokens=2048, temperature=0, seed=4711, cache_prompt=False,
                reasoning_end_margin=20, reasoning_end_min_tokens=0,
                reasoning_end_check_interval=interval, logprobs=True, top_logprobs=20,
                post_sampling_probs=False)
            bench.atomic_json(directory / 'request.json', request)
            report['issued_calls'] += 1
            raw = bench.post(args.base_url, '/v1/chat/completions', request, 120)
            bench.atomic_json(directory / 'response.json', raw)
            if not bench.known_usage(raw):
                raise ValueError('Unknown active-probe cost; no further generation')
            report['completion_tokens'] += raw['usage']['completion_tokens']
            report['known_completion_tokens_lower_bound'] = report['completion_tokens']
            report['known_returned_calls'] += 1
            choice = raw['choices'][0]
            ids = [item['id'] for item in choice['logprobs']['content']]
            end_positions = [index for index, token in enumerate(ids) if token == 248069]
            state = bench.slots(args.base_url)
            bench.atomic_json(directory / 'final-slots.json', state)
            if (not state or any(slot.get('is_processing', True) for slot in state) or
                    state[0]['params'].get('reasoning_end_check_interval') != interval or
                    choice['finish_reason'] != 'stop' or not choice['message'].get('reasoning_content') or
                    not choice['message'].get('content') or not isinstance(raw.get('reasoning_control_stats'), dict)):
                raise ValueError('Active sparse API protocol gate failed')
            report['rows'].append({'case': 'urn-independent', 'arm': f'active-{interval}',
                'completion_tokens': raw['usage']['completion_tokens'],
                'thinking_end_positions': end_positions,
                'forced_vs_natural_end': 'Not distinguishable from emitted end tag; no firing claim',
                'quality': 'Not graded; independent protocol gate only'})
            bench.atomic_json(root / 'report.json', report)
        if any(bench.digest(bench.ROOT / name) != value for name, value in sources.items()):
            raise ValueError('Probe sources changed during the run')
        report['status'] = 'passed'
    except Exception as error:
        report['status'] = 'failed'
        report['error'] = f'{type(error).__name__}: {error}'
    finally:
        report['unknown_cost_calls'] = report['issued_calls'] - report['known_returned_calls']
        if report['unknown_cost_calls']:
            report['completion_tokens'] = None
        bench.atomic_json(root / 'report.json', report)
        # Capture final server log separately; never alter raw responses or grades.
        try:
            import subprocess
            (root / 'server.log').write_bytes(subprocess.check_output(['podman', 'logs', args.container], stderr=subprocess.STDOUT))
        finally:
            bench.save_index(root, report['status'])
    print(json.dumps(report))
    if report['status'] != 'passed':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
