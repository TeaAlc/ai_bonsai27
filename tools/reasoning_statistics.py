#!/usr/bin/env -S python3 -B
"""Exploratory paired statistics over audited, complete development runs."""
import sys
sys.dont_write_bytecode = True
import argparse
import csv
import datetime
import json
import math
import random
import statistics
from pathlib import Path
from compare_reasoning_runs import load_screen, grader_fingerprint
from reasoning_diagnostics import sha


def gpu_summary(directory, attempts):
    samples = json.loads((directory / 'gpu-telemetry.json').read_text())
    parsed = []
    for sample in samples:
        if sample.get('returncode') != 0 or not sample.get('csv'):
            continue
        try:
            fields = next(csv.reader([sample['csv']]))
            parsed.append({'timestamp': datetime.datetime.fromisoformat(sample['at']).timestamp(),
                'memory_mib': float(fields[1]), 'utilization_percent': float(fields[2]),
                'temperature_celsius': float(fields[3]), 'power_watts': float(fields[4])})
        except (ValueError, IndexError):
            continue
    parsed.sort(key=lambda sample: sample['timestamp'])
    windows = []
    for attempt in attempts:
        timing = attempt['http_timing']
        if timing:
            windows.append((datetime.datetime.fromisoformat(timing['started_at']).timestamp(),
                            datetime.datetime.fromisoformat(timing['returned_at']).timestamp()))
    windows.sort()
    if any(left[1] > right[0] for left, right in zip(windows, windows[1:])):
        raise ValueError('Overlapping measured HTTP windows cannot be energy-accounted twice')
    joules, coverage = 0.0, 0.0
    for first, second in zip(parsed, parsed[1:]):
        delta = second['timestamp'] - first['timestamp']
        if not 0 < delta <= 6:
            continue
        for start, end in windows:
            low, high = max(start, first['timestamp']), min(end, second['timestamp'])
            if high > low:
                slope = (second['power_watts'] - first['power_watts']) / delta
                low_power = first['power_watts'] + slope * (low - first['timestamp'])
                high_power = first['power_watts'] + slope * (high - first['timestamp'])
                joules += (high - low) * (low_power + high_power) / 2
                coverage += high - low
    duration = sum(end - start for start, end in windows)
    return {'raw_samples': len(samples), 'numeric_samples': len(parsed),
        'host_load_average_distributions': {
            str(minutes) + '_minutes': distribution([
                sample['host_load_average_1_5_15_minutes'][index] for sample in samples
                if isinstance(sample.get('host_load_average_1_5_15_minutes'), list)
                and len(sample['host_load_average_1_5_15_minutes']) == 3])
            for index, minutes in enumerate((1, 5, 15))},
        'whole_run_sample_distributions': {key: distribution([row[key] for row in parsed])
            for key in ('memory_mib', 'utilization_percent', 'temperature_celsius', 'power_watts')},
        'measured_http_window_seconds': duration if windows else None,
        'power_covered_seconds': coverage if windows else None,
        'power_coverage_fraction': coverage / duration if duration else None,
        'covered_http_gpu_energy_joules_estimate': joules if coverage else None,
        'scope': 'GPU0 board power, trapezoidal2s samples in measured HTTP windows only; '
                 'no extrapolation across gaps>6s, no CPU energy or idle-power subtraction. '
                 'Run-wide sample distributions include excluded warmup.'}


def quantile(values, fraction):
    values = sorted(values)
    position = fraction * (len(values) - 1)
    low = math.floor(position)
    high = math.ceil(position)
    return values[low] + (values[high] - values[low]) * (position - low)


def distribution(values):
    if not values:
        return None
    mean = statistics.mean(values)
    deviation = statistics.stdev(values) if len(values) > 1 else None
    return {'n': len(values), 'sum': sum(values), 'mean': mean,
            'standard_deviation': deviation,
            'coefficient_of_variation': deviation / mean if deviation is not None and mean else None,
            'minimum': min(values), 'p25': quantile(values, .25),
            'median': statistics.median(values), 'p75': quantile(values, .75),
            'p95_interpolated': quantile(values, .95), 'maximum': max(values)}


def effect(pairs):
    return {'completion_reduction': 1 - sum(b['completion_tokens'] for a, b in pairs) /
                sum(a['completion_tokens'] for a, b in pairs),
            'time_reduction': 1 - sum(b['seconds'] for a, b in pairs) /
                sum(a['seconds'] for a, b in pairs),
            'accuracy_difference_percentage_points':
                100 * sum(int(b['passed']) - int(a['passed']) for a, b in pairs) / len(pairs)}


def paired(left, right, repetitions=10000):
    if set(left) != set(right):
        raise ValueError('Paired statistics require identical complete case IDs')
    pairs = [(left[key][0], right[key][0]) for key in sorted(left)]
    strata = {}
    for pair in pairs:
        if pair[0].get('difficulty') != pair[1].get('difficulty'):
            raise ValueError('Difficulty differs between paired tasks')
        strata.setdefault(pair[0].get('difficulty'), []).append(pair)
    rng = random.Random(20261112)
    replicates = [effect([rng.choice(group) for group in strata.values()
                          for _ in range(len(group))]) for _ in range(repetitions)]
    losses = [a['case_id'] for a, b in pairs if a['passed'] and not b['passed']]
    wins = [a['case_id'] for a, b in pairs if not a['passed'] and b['passed']]
    discordant = len(losses) + len(wins)
    exact = min(1.0, 2 * sum(math.comb(discordant, i)
                for i in range(min(len(losses), len(wins)) + 1)) / 2 ** discordant) if discordant else 1.0
    return {'tasks': len(pairs), **effect(pairs), 'paired_losses': losses, 'paired_wins': wins,
            'exact_mcnemar_two_sided_p': exact,
            'bootstrap': {'seed': 20261112, 'replicates': repetitions,
                'method': 'Paired task bootstrap within fixed difficulty strata; percentile95%, exploratory',
                'intervals': {key: [quantile([item[key] for item in replicates], .025),
                                     quantile([item[key] for item in replicates], .975)]
                              for key in effect(pairs)}},
            'zero_paired_loss_one_sided_95pct_iid_upper':
                1 - .05 ** (1 / len(pairs)) if not losses else None,
            'zero_loss_bound_caveat': 'Hypothetical IID diagnostic only; adaptive development reuse and selection invalidate confirmatory coverage. This bounds joint paired-loss probability, not net accuracy noninferiority.'}


def matched_outer_requests(left, right):
    """Controller interventions may differ; their original task contracts may not."""
    if set(left) != set(right):
        raise ValueError('Request matching requires identical complete case IDs')
    for case_id in left:
        if left[case_id][1] != right[case_id][1]:
            raise ValueError('Unmatched original task request: ' + case_id)
    return {'tasks': len(left), 'exact_original_outer_requests': True,
            'scope': 'All original messages and controls match; audited controller attempts may differ.'}


def attempt_summary(attempts):
    def complete_sum(values):
        return sum(values) if values and all(isinstance(v, (int, float)) for v in values) else None
    prompt = complete_sum([row['prompt_tokens'] for row in attempts])
    cached = complete_sum([row['cached_tokens'] for row in attempts])
    timings = [row.get('server_timings') or {} for row in attempts]
    predicted = complete_sum([row.get('predicted_n') for row in timings])
    predicted_ms = complete_sum([row.get('predicted_ms') for row in timings])
    draft = complete_sum([row.get('draft_n') for row in timings])
    accepted = complete_sum([row.get('draft_n_accepted') for row in timings])
    return {'calls': len(attempts),
        'completion_tokens': sum(row['completion_tokens'] for row in attempts),
        'prompt_tokens': prompt, 'cached_tokens': cached,
        'weighted_prompt_cache_hit_fraction': cached / prompt if prompt and cached is not None else None,
        'unknown_cache_calls': sum(row['cached_tokens'] is None for row in attempts),
        'token_weighted_server_decode_tokens_per_second':
            1000 * predicted / predicted_ms if predicted is not None and predicted_ms else None,
        'draft_acceptance_fraction': accepted / draft if accepted is not None and draft else None,
        'server_counter_distributions': {key: distribution([
            row[key] for row in timings if isinstance(row.get(key), (int, float))])
            for key in sorted({key for row in timings for key in row})},
        'notice': 'Server decode rate excludes prefill and HTTP; ratios use aggregate actual counters, unknown counters stay null.'}


def details(directory, report, identity, rows):
    attempts = []
    task_rows = []
    for row, _ in rows.values():
        paths = sorted((directory / row['artifact']).glob('attempt-*/response.json'))
        calls = []
        for number, path in enumerate(paths):
            raw = json.loads(path.read_text())
            timing_path = path.with_name('client-timing.json')
            timing = json.loads(timing_path.read_text()) if timing_path.exists() else None
            calls.append({'case_id': row['case_id'], 'attempt': number,
                'completion_tokens': raw['usage']['completion_tokens'],
                'prompt_tokens': raw['usage']['prompt_tokens'],
                'cached_tokens': raw['usage'].get('prompt_tokens_details', {}).get('cached_tokens'),
                'server_timings': raw.get('timings'), 'http_timing': timing,
                'native_stats': raw.get('reasoning_control_stats'),
                'checkpoint_stats': raw.get('completion_checkpoint_stats'),
                'finish_reason': raw['choices'][0]['finish_reason']})
        if sum(call['completion_tokens'] for call in calls) != row['completion_tokens']:
            raise ValueError('Raw generated counts differ from task total')
        attempts.extend(calls)
        task_rows.append({**row, 'attempt_count': len(calls)})
    return {'run': str(directory), 'evidence_index_sha256': sha(directory / 'evidence-index.json'),
        'policy': report['single_policy'], 'status': report['status'], 'image_id': identity['image_id'],
        'correct': sum(row['passed'] for row in task_rows),
        'normal': sum(row['normal_completion'] for row in task_rows),
        'distributions': {key: distribution([row[key] for row in task_rows])
                          for key in ('completion_tokens', 'prompt_tokens', 'seconds', 'attempt_count')},
        'fallback_tasks': sum(row['attempt_count'] > 1 for row in task_rows),
        'fallback_completion_tokens': sum(row['completion_tokens'] for row in attempts if row['attempt'] > 0),
        'first_completion_tokens': sum(row['completion_tokens'] for row in attempts if row['attempt'] == 0),
        'reasoning_token_sources': sorted({row['reasoning_tokens_source'] for row in task_rows}),
        'by_family': {family: {'tasks': len(group), 'correct': sum(row['passed'] for row in group),
            'completion_tokens': sum(row['completion_tokens'] for row in group),
            'seconds': sum(row['seconds'] for row in group)}
            for family in sorted({row['family'] for row in task_rows})
            for group in [[row for row in task_rows if row['family'] == family]]},
        'by_difficulty': {difficulty: {'tasks': len(group), 'correct': sum(row['passed'] for row in group),
            'completion_tokens': sum(row['completion_tokens'] for row in group),
            'seconds': sum(row['seconds'] for row in group)}
            for difficulty in sorted({row['difficulty'] for row in task_rows})
            for group in [[row for row in task_rows if row['difficulty'] == difficulty]]},
        'attempt_summaries': {'all': attempt_summary(attempts),
            'first': attempt_summary([row for row in attempts if row['attempt'] == 0]),
            'fallback': attempt_summary([row for row in attempts if row['attempt'] > 0])},
        'task_rows': task_rows, 'attempt_rows': attempts,
        'gpu': gpu_summary(directory, attempts),
        'time_to_first_token_seconds': None,
        'limitations': ['Nonstreaming requests do not observe TTFT.',
            'Sequential warmed runs do not isolate order, clocks, temperature or external-load effects.',
            'Reasoning retokenization is an estimate; completion usage is authoritative and counted once.',
            'Development reuse and multiple comparisons prevent confirmatory quality claims.']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original', type=Path, required=True)
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, action='append', default=[])
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    paths = [args.original, args.reference, *args.candidate]
    if any(args.output.resolve().is_relative_to(path.resolve()) for path in paths):
        parser.error('Derived statistics must remain outside immutable run directories')
    loaded = [load_screen(path) for path in paths]
    if any(not full for report, identity, rows, full in loaded):
        raise ValueError('Whole-suite statistics require all declared measured tasks and excluded warmups')
    fingerprints = {(sha(path / 'fixtures.json'), grader_fingerprint(path)) for path in paths}
    if len(fingerprints) != 1:
        raise ValueError('Original fixtures and graders must agree')
    summary = {'kind': 'Audited complete development runs; exploratory statistics, no independent noninferiority proof',
        'source_sha256': sha(Path(__file__)),
        'runs': [details(path, report, identity, rows)
                 for path, (report, identity, rows, full) in zip(paths, loaded)], 'comparisons': []}
    for i in range(1, len(paths)):
        for j in range(min(i, 2)):
            before, after = loaded[j], loaded[i]
            same = all(before[1][key] == after[1][key]
                       for key in ('image_id', 'container_id', 'argv', 'executable', 'models'))
            summary['comparisons'].append({'reference': str(paths[j]), 'candidate': str(paths[i]),
                'same_runtime_identity': same,
                'request_contract': matched_outer_requests(before[2], after[2]),
                **paired(before[2], after[2]),
                'runtime_caveat': None if same else 'Different runtime identity; report as cross-runtime descriptive comparison.'})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps({'runs': len(paths), 'comparisons': len(summary['comparisons'])}))


if __name__ == '__main__':
    main()
