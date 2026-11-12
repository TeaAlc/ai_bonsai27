#!/usr/bin/env -S python3 -B
"""Grade-free saved-trace cost bounds, not measured policy interventions.

Run audit-latency-repeats.py first. No requests, grader changes or timing sums.
The default inputs are the explicitly named frozen November 12 development arms.
"""
import sys
sys.dont_write_bytecode = True
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from reasoning_code_exit import make_detector


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    base = ROOT / 'results/strategic-20261112'
    output = ROOT / 'data/research/strategic-20261112'
    baseline_root = base / 'latency-repeat60-baseline'
    bounded_root = base / 'latency-repeat60-bounded-delimiter-v2'
    native_root = base / 'latency-repeat60-native-margin12'
    reports = [read(path / 'report.json') for path in (baseline_root, bounded_root, native_root)]
    if any(report['status'] != 'completed' or report['unknown_cost_artifacts'] for report in reports):
        raise ValueError('Bounds require complete known-cost input arms')
    rows = [{row['case_id']: row for row in report['rows'] if not row['warmup']}
            for report in reports]
    baseline, bounded, native = rows
    if any(set(group) != set(baseline) or len(group) != 60 for group in rows):
        raise ValueError('Bounds require identical sixty-case plans')
    detector = ROOT / 'tools/reasoning_code_exit.py'
    if read(baseline_root / 'sources.json')['tools/reasoning_code_exit.py'] != digest(detector):
        raise ValueError('Saved baseline detector differs from current detector')
    total = reports[0]['totals']['completion_tokens']
    matched = []
    for row in baseline.values():
        case_root = baseline_root / row['artifact']
        request = read(case_root / 'request.json')
        message = read(case_root / 'response.json')['choices'][0]['message']
        # Simulate detection during reasoning, before a visible answer exists.
        hit = make_detector(request)(message.get('reasoning_content', ''), '')
        if hit:
            matched.append(dict(case_id=row['case_id'],
                actual_entire_task_completion_tokens=row['completion_tokens'], detector=hit))
    upper_bound = sum(row['actual_entire_task_completion_tokens'] for row in matched)
    code_result = dict(kind='optimistic whole-affected-task bound; not measured intervention',
        baseline_index_sha256=digest(baseline_root / 'evidence-index.json'),
        detector_sha256=digest(detector), baseline_completion_tokens=total, matched=matched,
        optimistic_max_saving_completion_tokens=upper_bound,
        optimistic_max_saving_fraction=upper_bound / total)

    fallbacks, losses = [], []
    projected = 0
    correct = 0
    for row in bounded.values():
        requests = sorted((bounded_root / row['artifact']).glob('attempt-*/request.json'))
        if len(requests) == 2:
            first = read(requests[0].with_name('response.json'))['usage']['completion_tokens']
            original_fallback = read(requests[1])
            native_request = read(native_root / native[row['case_id']]['artifact'] /
                                  'attempt-000/request.json')
            for key in ('reasoning_end_margin', 'reasoning_end_min_tokens'):
                native_request.pop(key)
            if native_request != original_fallback:
                raise ValueError('Original fallback and native request differ')
            replacement = native[row['case_id']]
            cost, passed = first + replacement['completion_tokens'], replacement['passed']
            fallbacks.append(dict(case_id=row['case_id'], first_completion_tokens=first,
                native_fallback_completion_tokens=replacement['completion_tokens']))
        elif len(requests) == 1:
            cost, passed = row['completion_tokens'], row['passed']
        else:
            raise ValueError('Unexpected bounded policy attempt count')
        projected += cost
        correct += passed
        # Quality is descriptive only; it never selects which arm to substitute.
        if baseline[row['case_id']]['passed'] and not passed:
            losses.append(row['case_id'])
    composition = dict(kind='offline composition projection; no new inference or synthetic timing',
        baseline_index_sha256=digest(baseline_root / 'evidence-index.json'),
        bounded_index_sha256=digest(bounded_root / 'evidence-index.json'),
        native_index_sha256=digest(native_root / 'evidence-index.json'),
        fallbacks=fallbacks, projected_completion_tokens=projected,
        baseline_completion_tokens=total, saving_fraction=1 - projected / total,
        projected_correct=correct, projected_paired_losses=losses,
        meets_fifty_percent_necessary_bound=projected <= total // 2)
    for name, result in (('code-reuse-whole-task-bound.json', code_result),
                         ('fixed-fallback-composition-bound.json', composition)):
        (output / name).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(dict(code_reuse_max_fraction=upper_bound / total,
                         composition_saving=1 - projected / total), indent=2))


if __name__ == '__main__':
    main()
