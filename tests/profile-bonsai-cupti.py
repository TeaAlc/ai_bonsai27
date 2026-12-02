#!/usr/bin/env python3
"""Split an identified Bonsai CUPTI activity capture by client request phase."""
import sys
sys.dont_write_bytecode = True

import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def phase_windows(directory, windows):
    measured = []
    warmups = defaultdict(dict)
    seen = set()
    previous_end = 0
    for window in sorted(windows, key=lambda row: row['wall_start_ns']):
        start, end = window['wall_start_ns'], window['wall_end_ns']
        if start < previous_end or start >= end:
            raise ValueError('Overlapping or invalid request windows')
        previous_end = end
        group, case_id = window['group'], window['id']
        if case_id in seen or not re.fullmatch(r'[a-z0-9-]+', case_id):
            raise ValueError('Invalid or duplicate request ID')
        seen.add(case_id)
        result_bytes = (directory / case_id / 'result.json').read_bytes()
        result = json.loads(result_bytes)
        markers = window['timings']
        if (result['id'] != case_id or result['group'] != group or result['warmup'] != window['warmup']
                or result['markers_seconds'] != markers or result['errors']
                or result['cached_prompt_tokens'] != 0):
            raise ValueError(f'{case_id} failed the uncached request checks')
        if window['warmup']:
            warmups[group][case_id] = sha256(result_bytes)
            continue
        excluded_warmups = warmups[group].copy()
        if len(excluded_warmups) < 2:
            raise ValueError(f'{case_id} has fewer than two preceding warmups')
        first, last, done = (round(markers[key] * 1e9) for key in
                             ('first_generated_delta', 'last_generated_delta', 'done'))
        # The caller brackets a probe that prepares and saves evidence outside
        # the SSE stopwatch. Bound the epoch of stopwatch zero on both sides.
        slack = end - start - done
        if not 0 < first < last <= done or not 0 <= slack < min(first, last - first):
            raise ValueError(f'{case_id} has incompatible client clocks or markers')
        measured.append({
            'id': case_id, 'group': group, 'wall_start_ns': start, 'wall_end_ns': end,
            'bounds': {
                'prefill': (start + slack, start + first),
                'decode': (start + first + slack, start + last),
            },
            'client_clock_mapping_slack_ns': slack,
            'warmup_result_sha256': excluded_warmups, 'result_sha256': sha256(result_bytes),
            'usage': result['usage'], 'native_phases': result['phases'],
            'native_timings': result['raw_timings'], 'sse_markers_seconds': markers,
        })
    if not measured:
        raise ValueError('No measured requests')
    return measured


def family(symbol):
    for label, fragments in (
        ('attention-vector', ('flash_attn_ext_vec',)),
        ('attention-tiled', ('flash_attn_ext_f16', 'flash_attn_ext_tile', 'flash_attn_ext_mma')),
        ('attention-other', ('flash_attn',)),
        ('top-k-or-sort', ('top_k', 'topk', 'argsort', 'RadixSort')),
        ('activation-transform', ('fwht', 'rotate_ptq')),
        ('activation-quantize', ('quantize_mmq_q8', 'quantize_q8')),
        ('ptq-mmvq', ('mul_mat_vec_ptq1_0',)),
        ('mmq', ('mul_mat_q',)),
        ('gdn', ('gated_delta_net',)),
    ):
        if any(fragment in symbol for fragment in fragments):
            return label
    return 'other'


def summarize(stats):
    return {'calls': stats[0], 'summed_ms': round(stats[1] / 1e6, 6),
            'graph_calls': stats[2]}


def profile(directory):
    windows_bytes = (directory / 'windows.json').read_bytes()
    identity_bytes = (directory / 'image-inspect.json').read_bytes()
    image, = json.loads(identity_bytes)
    requests = phase_windows(directory, json.loads(windows_bytes))
    ends = [row['wall_end_ns'] for row in requests]
    activity = {row['id']: defaultdict(lambda: [0, 0, 0]) for row in requests}
    untimed = Counter()
    trace_hash = hashlib.sha256()
    version = None
    with (directory / 'activity.tsv').open('rb') as stream:
        for line in stream:
            trace_hash.update(line)
            kind, *columns = line.decode().rstrip('\n').split('\t')
            if kind == 'cupti_version' and version is None:
                version = int(columns[0])
                continue
            if kind == 'dropped' and int(columns[0]) == 0:
                continue
            if kind not in ('kernel', 'api'):
                raise ValueError(f'Unexpected CUPTI record {kind}: {columns[:1]}')
            start, end, _registers, _local, graph, symbol = columns
            start, end, graph = int(start), int(end), int(graph)
            if start <= 0 or end < start:
                untimed[kind] += 1
                continue
            index = bisect_right(ends, start)
            if index == len(requests):
                continue
            request = requests[index]
            if end < request['wall_start_ns'] or (end == request['wall_start_ns'] and start < end):
                continue
            if index + 1 < len(requests) and end > requests[index + 1]['wall_start_ns']:
                raise ValueError('CUPTI activity crosses two measured request windows')
            phase = next((name for name, (lower, upper) in request['bounds'].items()
                          if lower <= start < upper and end <= upper), 'ambiguous')
            stat = activity[request['id']][phase, kind, symbol]
            stat[0] += 1
            stat[1] += end - start
            stat[2] += bool(graph)
    if not version:
        raise ValueError('Missing CUPTI version')

    symbols = sorted({symbol for by_phase in activity.values()
                      for _, kind, symbol in by_phase if kind == 'kernel'})
    demangled = subprocess.check_output(['c++filt'], input='\n'.join(symbols) + '\n',
                                        text=True).splitlines()
    names = dict(zip(symbols, demangled, strict=True))
    for request in requests:
        phases = {name: {'kernels': [], 'runtime_api': {}, 'families': {}}
                  for name in ('prefill', 'decode', 'ambiguous')}
        families = defaultdict(lambda: [0, 0, 0])
        for (phase, kind, symbol), stats in sorted(activity[request['id']].items(),
                                                 key=lambda item: -item[1][1]):
            if kind == 'api':
                phases[phase]['runtime_api'][symbol] = summarize(stats)
                continue
            label = family(names[symbol])
            totals = families[phase, label]
            for index, value in enumerate(stats):
                totals[index] += value
            if label != 'other':
                phases[phase]['kernels'].append({
                    'symbol': names[symbol],
                    'family': label, **summarize(stats),
                })
        for (phase, label), totals in sorted(families.items(), key=lambda item: -item[1][1]):
            phases[phase]['families'][label] = summarize(totals)
        if not all(phases[name]['families'] for name in ('prefill', 'decode')):
            raise ValueError(f'Incomplete CUDA phase coverage for {request["id"]}')
        request['activity'] = phases
    return {'image_id': image['Id'], 'cupti_version': version,
            'scope': 'Client SSE-relative windows. CUPTI sums are not native phase or critical-path time.',
            'boundary_note': 'Clock mapping assumes no wall-clock step. SSE delivery and buffering can shift work across buckets.',
            'runtime_api_scope': 'The current collector records synchronization calls only.',
            'activity_sha256': trace_hash.hexdigest(), 'windows_sha256': sha256(windows_bytes),
            'image_inspect_sha256': sha256(identity_bytes), 'untimed_records': dict(untimed),
            'requests': requests}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture', type=Path)
    args = parser.parse_args()
    print(json.dumps(profile(args.capture), indent=2))


if __name__ == '__main__':
    main()
