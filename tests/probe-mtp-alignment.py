#!/usr/bin/env -S python3 -B
"""Compare MTP target probabilities with one-token teacher-forced predictions."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
import math
import re
import statistics
import shutil
import subprocess
import time
import urllib.error
from pathlib import Path
import reasoning_benchmark as bench


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--container', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--ordinary-control', action='store_true',
                        help='Require ordinary decoding instead of speculative trace groups')
    args = parser.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    sources = [Path(__file__), Path(bench.__file__), bench.ROOT / 'tests/api_http.py',
               bench.ROOT / 'tests/benchmark_evidence.py', bench.ROOT / 'tools/reasoning_policy.py',
               bench.ROOT / 'tools/strategic_reasoning.py', bench.ROOT / 'tests/coding_runner.py']
    hashes = {str(path.relative_to(bench.ROOT)): bench.digest(path) for path in sources}
    bench.atomic_json(root / 'sources.json', hashes)
    for path in sources:
        target = root / 'source-snapshot' / path.relative_to(bench.ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    initial = bench.slots(args.base_url)
    if not initial or any(slot.get('is_processing', True) for slot in initial):
        raise ValueError('Server must be idle')
    bench.atomic_json(root / 'initial-slots.json', initial)
    bench.capture(root, args.container, args.base_url, root.name, 1)
    counter = 0

    def server_log():
        result = subprocess.run(['podman', 'logs', '--timestamps', args.container], capture_output=True, check=True, timeout=5)
        return result.stdout + result.stderr

    def call(path, body, expected_error=False):
        nonlocal counter
        artifact = root / f'{counter:03d}'
        counter += 1
        bench.atomic_json(artifact / 'request.json', {'path': path, 'body': body})
        start = time.monotonic()
        try:
            response = bench.post(args.base_url, path, body, 90)
        except urllib.error.HTTPError as error:
            response = {'http_status': error.code, 'body': error.read().decode()}
            bench.atomic_json(artifact / 'response.json', response)
            if not expected_error:
                raise
            return response
        bench.atomic_json(artifact / 'response.json', response)
        bench.atomic_json(artifact / 'timing.json', {'seconds': time.monotonic() - start})
        return response

    report = {'kind': 'Functional token-alignment diagnostic; no quality or throughput claim',
              'status': 'running', 'ordinary_control': args.ordinary_control, 'paths': [],
              'alignment_failures': []}
    try:
        prompt = call('/tokenize', {'content': 'A short story about a clockmaker in Zürich:\n', 'add_special': True})['tokens']
        rare_id = call('/tokenize', {'content': ' zirconium', 'add_special': False})['tokens'][0]
        for temperature, forced in ((0, False), (1.2, False), (0, True)):
            body = {'prompt': prompt, 'n_predict': 48, 'temperature': temperature, 'seed': 4711,
                    'top_k': 0, 'top_p': 1.0, 'min_p': 0.0, 'cache_prompt': False,
                    'return_tokens': True, 'n_probs': 20, 'post_sampling_probs': False}
            if forced:
                body['logit_bias'] = [[rare_id, 100.0]]
            before_log = server_log()
            raw = call('/completion', body)
            after_log = server_log()
            if not after_log.startswith(before_log):
                raise ValueError('Cannot isolate the request server trace')
            trace = after_log[len(before_log):].decode()
            (root / f'path-{len(report["paths"])}.log').write_text(trace)
            groups = [int(match.group(1)) + 1 for match in re.finditer(
                r'accepted\s+(\d+)/\s*\d+ draft tokens\s*\n', trace)]
            entries = raw['completion_probabilities']
            ids = raw['tokens']
            if ids != [entry['id'] for entry in entries] or len(ids) != raw['tokens_predicted']:
                raise ValueError('Emitted token IDs, usage and probability positions differ')
            if any(len(entry['top_logprobs']) != 20 for entry in entries):
                raise ValueError('Missing target probability coverage')
            # First token is ordinary; with this short prefix and fixed limit,
            # at most the final remaining token may also bypass speculation.
            if args.ordinary_control and groups:
                raise ValueError('Ordinary control unexpectedly used speculation')
            if not args.ordinary_control and sum(groups) not in (len(ids) - 1, len(ids) - 2):
                raise ValueError('Trace does not establish speculative output positions; use LLAMA_TRACE=1')
            speculative_positions = set(range(1, min(len(ids), 1 + sum(groups))))
            comparisons = []
            # First ordinary token and successive speculative positions, plus
            # the end of the output. One-token requests have no draft to verify.
            positions = sorted(set(range(min(12, len(ids)))) | {len(ids) - 1})
            for i in positions:
                reference = call('/completion', {**body, 'prompt': prompt + ids[:i], 'n_predict': 1,
                                 'temperature': 0, 'logit_bias': [[ids[i], 100.0]]})
                observed = reference['completion_probabilities'][0]
                if observed['id'] != ids[i]:
                    raise ValueError('Teacher-forced reference did not emit requested token')
                error = abs(entries[i]['logprob'] - observed['logprob'])
                left = {row['id']: row['logprob'] for row in entries[i]['top_logprobs']}
                right = {row['id']: row['logprob'] for row in observed['top_logprobs']}
                common = left.keys() & right.keys()
                top_error = max((abs(left[token] - right[token]) for token in common), default=math.inf)
                comparisons.append({'position': i, 'token_id': ids[i], 'selected_logprob_error': error,
                                    'common_top20_ids': len(common), 'max_common_logprob_error': top_error,
                                    'missing_reference_top20_ids': sorted(right.keys() - left.keys()),
                                    'speculative_position_from_trace': i in speculative_positions,
                                    'selected_outside_top20': ids[i] not in left})
                # Batch shape can change floating point summation; retain raw
                # errors and reject gross row misalignment rather than exact bits.
                if not math.isfinite(error) or error > .1 or top_error > .1 or len(common) < 18:
                    report['alignment_failures'].append({
                        'path': len(report['paths']), 'position': i,
                        'selected_logprob_error': error, 'max_common_logprob_error': top_error,
                        'common_top20_ids': len(common)})
            report['paths'].append({'temperature': temperature, 'tokens': len(ids),
                                    'forced_rare_token': forced,
                                    'trace_group_token_counts': groups,
                                    'server_timings': raw.get('timings'), 'comparisons': comparisons})
            bench.atomic_json(root / 'report.json', report)
        rejection = call('/completion', {**body, 'post_sampling_probs': True}, expected_error=True)
        if rejection.get('http_status') not in (400, 501):
            raise ValueError('Post-sampling speculative reporting was not rejected')
        report['post_sampling_rejected'] = True
        report['outside_top20_positions_checked'] = sum(
            row['selected_outside_top20'] and row['speculative_position_from_trace']
            for path in report['paths'] for row in path['comparisons'])
        if not args.ordinary_control and not report['outside_top20_positions_checked']:
            raise ValueError('Outside-top20 acceptance case was not exercised')
        if not args.ordinary_control and not any((path['server_timings'] or {}).get('draft_n_accepted', 0) > 0 for path in report['paths']):
            raise ValueError('No accepted draft token was observed')
        errors = [row['selected_logprob_error'] for path in report['paths'] for row in path['comparisons']]
        report['selected_logprob_error'] = {'maximum': max(errors), 'median': statistics.median(errors)}
        report['status'] = 'failed' if report['alignment_failures'] else 'completed'
        if report['alignment_failures']:
            report['error'] = 'Target probability differs from its own prefix reference'
    except Exception as error:
        report['status'] = 'failed'
        report['error'] = f'{type(error).__name__}: {error}'
    finally:
        try:
            final = bench.slots(args.base_url)
            bench.atomic_json(root / 'final-slots.json', final)
            if not final or any(slot.get('is_processing', True) for slot in final):
                raise ValueError('Server not idle after diagnostic')
            (root / 'server.log').write_bytes(server_log())
        except Exception as error:
            report['status'] = 'failed'
            report['finalization_error'] = f'{type(error).__name__}: {error}'
        report['sources_unchanged'] = all(bench.digest(bench.ROOT / name) == expected for name, expected in hashes.items())
        if not report['sources_unchanged']:
            report['status'] = 'failed'
        bench.atomic_json(root / 'report.json', report)
        bench.save_index(root, report['status'])
    print(json.dumps(report, indent=2))
    if report['status'] != 'completed' or not report['sources_unchanged']:
        sys.exit(1)


if __name__ == '__main__':
    main()
