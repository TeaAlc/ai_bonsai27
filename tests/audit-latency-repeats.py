#!/usr/bin/env -S python3 -B
"""Audit saved fresh-cohort evidence; never regenerate grades or alter reports."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
from pathlib import Path

if not __debug__:
    raise RuntimeError('Evidence auditing requires Python without -O')

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'results/strategic-20261112'

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()

def read(path):
    return json.loads(path.read_text())

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--cohort-prefix', default='latency-repeat60')
args = parser.parse_args()
baseline_root = BASE / f'{args.cohort_prefix}-baseline'
reference_plan = read(baseline_root / 'plan.json')
reference_identity = read(baseline_root / 'segment-00/identity.json')
reference_sources = read(baseline_root / 'sources.json')
results = {}
for run in sorted(BASE.glob(f'{args.cohort_prefix}-*')):
    report_path = run / 'report.json'
    if not report_path.exists():
        continue
    report = read(report_path)
    if report['status'] != 'completed':
        continue
    assert report['sources_unchanged'] is True and report['unknown_cost_artifacts'] == [], run
    assert read(run / 'plan.json') == reference_plan, run
    assert len(report['rows']) == 75, run
    index = read(run / 'evidence-index.json')
    required = {'report.json', 'plan.json', 'sources.json', 'segment-00/identity.json'}
    assert required.issubset(index['files']), (run, 'missing required index entries')

    def checked_read(path):
        assert str(path.relative_to(run)) in index['files'], (run, path, 'unindexed input')
        return read(path)

    assert index['status'] == 'completed', run
    for name, expected in index['files'].items():
        path = (run / name).resolve()
        assert path.is_relative_to(run.resolve()) and digest(path) == expected, (run, name)
    identity = checked_read(run / 'segment-00/identity.json')
    for key in ('image_id', 'container_id', 'argv', 'executable', 'models', 'compute_capability'):
        assert identity[key] == reference_identity[key], (run, key)
    sources = checked_read(run / 'sources.json')
    for key in ('tests/reasoning_benchmark.py', 'tests/coding_runner.py', 'tests/reasoning-data/stratified60.json'):
        assert sources[key] == reference_sources[key], (run, key)
    actual = dict(prompt_tokens=0, completion_tokens=0, total_tokens=0)
    issued_count = 0
    for number, row in enumerate(report['rows']):
        case = run / row['artifact']
        expected_case, expected_warmup = reference_plan[number]
        assert row['case_id'] == expected_case['id'] and row['warmup'] == expected_warmup
        outer_request = checked_read(case / 'request.json')
        assert outer_request['messages'] == [dict(role='user', content=expected_case['prompt'])]
        costs = {key: 0 for key in actual}
        raw_responses = []
        for request_path in sorted(case.glob('attempt-*/request.json')):
            issued_count += 1
            checked_read(request_path)
            raw = checked_read(request_path.with_name('response.json'))
            raw_responses.append(raw)
            usage = raw['usage']
            assert all(type(usage.get(key)) is int and usage[key] >= 0 for key in actual)
            assert usage['prompt_tokens'] + usage['completion_tokens'] == usage['total_tokens']
            for key in actual:
                costs[key] += usage[key]
            for state_name in ('initial-slots.json', 'final-slots.json'):
                states = checked_read(request_path.with_name(state_name))
                assert states and all(slot.get('is_processing') is False for slot in states)
        assert all(row[key] == costs[key] for key in actual), (run, row['artifact'])
        assert row['passed'] == bool(checked_read(case / 'grade.json')['passed'])
        final_path = case / 'response.json'
        if final_path.exists():
            final = checked_read(final_path)
            selected_index = final.get('bonsai_controller', {}).get('selected_attempt', len(raw_responses)-1)
            assert type(selected_index) is int and 0 <= selected_index < len(raw_responses)
            selected = raw_responses[selected_index]['choices'][0]
            choice = final['choices'][0]
            assert choice['message'].get('content') == selected['message'].get('content')
            message = choice['message']
            normal = (choice['finish_reason'] in ('stop', 'controller_stop')
                and bool((message.get('content') or '').strip())
                and bool((message.get('reasoning_content') or '').strip()))
            if normal:
                assert selected['finish_reason'] == 'stop', (run, row['artifact'], 'capped selected raw answer')
        else:
            checked_read(case / 'error.json')
            normal = False
        assert row['normal_completion'] == normal, (run, row['artifact'], 'normal completion')
        if not row['warmup']:
            for key in actual:
                actual[key] += costs[key]
    assert all(actual[key] == report['totals'][key] for key in actual), run
    measured = [row for row in report['rows'] if not row['warmup']]
    assert len(measured) == 60 and len(report['rows']) - len(measured) == 15
    assert report['totals']['cases'] == len(measured)
    assert report['totals']['correct'] == sum(row['passed'] for row in measured)
    assert report['totals']['normal'] == sum(row['normal_completion'] for row in measured)
    results[run.name] = dict(index_sha256=digest(run/'evidence-index.json'),
        report_sha256=digest(report_path), indexed_files_checked=len(index['files']),
        issued_calls=issued_count, cases=report['totals']['cases'],
        correct=report['totals']['correct'], normal=report['totals']['normal'],
        actual_measured_usage=actual, matched_runtime=True, matched_frozen_plan=True,
        matched_original_grading_sources=True, sources_unchanged=True,
        all_saved_grade_decisions_preserved=True,
        quality_aggregates_recomputed=True, selected_answer_and_normal_status_checked=True,
        scope='identity, costs, index coverage and saved-grade preservation; not a full policy replay')
print(json.dumps(results, indent=2))
