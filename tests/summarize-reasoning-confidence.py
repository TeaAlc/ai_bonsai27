#!/usr/bin/env -S python3 -B
"""Checksum-bound passive development analysis; never an acceptance audit."""
import sys
sys.dont_write_bytecode = True
import argparse
import ast
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from reasoning_confidence import inspect_windows


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def auc(pairs):
    """Fixed direction: larger score predicts correct; ties count one half."""
    positive = [score for score, correct in pairs if correct]
    negative = [score for score, correct in pairs if not correct]
    if not positive or not negative:
        return None
    return sum((left > right) + 0.5 * (left == right)
               for left in positive for right in negative) / (len(positive) * len(negative))


def grader_fingerprint(root):
    """Compare recorded grader code without executing archived Python."""
    source = root / 'source-snapshot/tests/reasoning_benchmark.py'
    tree = ast.parse(source.read_text())
    nodes = [node for node in tree.body if
             isinstance(node, ast.FunctionDef) and node.name in ('grade', 'final_line') or
             isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and
                 target.id == 'GRADER_VERSION' for target in node.targets)]
    if len(nodes) != 3:
        raise ValueError('Missing recorded grader definitions')
    material = '\n'.join(ast.dump(node, include_attributes=False) for node in nodes)
    material += digest(root / 'source-snapshot/tests/coding_runner.py')
    return hashlib.sha256(material.encode()).hexdigest()


def load_run(root):
    root = root.resolve()
    index = json.loads((root / 'evidence-index.json').read_text())
    for name, expected in index['files'].items():
        path = (root / name).resolve()
        if not path.is_relative_to(root) or digest(path) != expected:
            raise ValueError('Changed or escaped indexed evidence: ' + name)
    required = {'report.json', 'identity.json', 'sources.json', 'plan.json', 'fixtures.json',
                'initial-slots.json', 'final-slots.json', 'server.log', 'gpu-telemetry.json'}
    if not required.issubset(index['files']):
        raise ValueError('Missing run evidence')
    report = json.loads((root / 'report.json').read_text())
    identity = json.loads((root / 'identity.json').read_text())
    sources = json.loads((root / 'sources.json').read_text())
    for name, expected in sources.items():
        snapshot = root / 'source-snapshot' / name
        if str(snapshot.relative_to(root)) not in index['files'] or digest(snapshot) != expected:
            raise ValueError('Changed source snapshot')
    if report.get('observe_confidence') and sources.get('tools/reasoning_confidence.py') != digest(ROOT / 'tools/reasoning_confidence.py'):
        raise ValueError('Current observer differs from the measured implementation')
    if report.get('single_policy') != 'baseline' or report.get('split') != 'dev':
        raise ValueError('Only single-policy development baselines qualify')
    rows = report['rows']
    plan = json.loads((root / 'plan.json').read_text())
    if [{key: row[key] for key in ('case_id', 'policy', 'warmup')} for row in rows] != plan[:len(rows)]:
        raise ValueError('Rows differ from frozen plan')
    if report.get('server_idle_after_run') is not True:
        raise ValueError('Run did not release the server')
    fixtures = json.loads((root / 'fixtures.json').read_text())
    if digest(root / 'fixtures.json') != sources[report['fixture_source']]:
        raise ValueError('Fixture source mismatch')
    cases = {case['id']: case for case in fixtures['cases']}
    data = {}
    for row in rows:
        artifact = root / row['artifact']
        for name in ('request.json', 'response.json', 'grade.json'):
            if str((artifact / name).relative_to(root)) not in index['files']:
                raise ValueError('Missing request artifact')
        request = json.loads((artifact / 'request.json').read_text())
        raw = json.loads((artifact / 'response.json').read_text())
        grade = json.loads((artifact / 'grade.json').read_text())
        if row['passed'] != bool(grade['passed']):
            raise ValueError('Stored grade mismatch')
        for key in ('prompt_tokens', 'completion_tokens', 'total_tokens'):
            if row[key] != raw['usage'][key]:
                raise ValueError('Usage mismatch')
        case = cases[row['case_id']]
        if row['family'] != case['family'] or row.get('difficulty') != case.get('difficulty'):
            raise ValueError('Case metadata mismatch')
        if row['case_id'] in data:
            raise ValueError('Duplicate task')
        if report.get('observe_confidence'):
            confidence = artifact / 'confidence.json'
            if str(confidence.relative_to(root)) not in index['files']:
                raise ValueError('Missing confidence artifact')
            if json.loads(confidence.read_text()) != inspect_windows(raw):
                raise ValueError('Confidence observation mismatch')
        data[row['case_id']] = (row, request, raw)
    return report, identity, data


def summarize(baseline, observed):
    left, left_identity, left_data = load_run(baseline)
    right, right_identity, right_data = load_run(observed)
    for key in ('image_id', 'models', 'executable', 'argv'):
        if left_identity[key] != right_identity[key]:
            raise ValueError('Comparison identity mismatch: ' + key)
    grader = grader_fingerprint(baseline)
    if grader != grader_fingerprint(observed) or left.get('grader_version') != right.get('grader_version'):
        raise ValueError('Recorded grader source mismatch')
    if left.get('observe_confidence') or right.get('observe_confidence') is not True:
        raise ValueError('Expected baseline versus passive observation')
    if digest(baseline / 'fixtures.json') != digest(observed / 'fixtures.json'):
        raise ValueError('Different suites')
    if digest(baseline / 'plan.json') != digest(observed / 'plan.json'):
        raise ValueError('Different request order or warmup plan')
    records, mismatches = [], []
    for case_id, (row, request, raw) in right_data.items():
        if case_id not in left_data:
            raise ValueError('Observed task absent from baseline')
        old_row, old_request, old = left_data[case_id]
        expected = dict(old_request, logprobs=True, top_logprobs=20)
        if request != expected:
            raise ValueError('Request differs beyond passive flags')
        changes = []
        for key in ('message', 'finish_reason'):
            if raw['choices'][0][key] != old['choices'][0][key]:
                changes.append(key)
        if raw['usage'] != old['usage']:
            changes.append('usage')
        if row['passed'] != old_row['passed']:
            changes.append('grade')
        if changes:
            mismatches.append({'case_id': case_id, 'warmup': row['warmup'], 'changed': changes})
        if row['warmup']:
            continue
        observation = inspect_windows(raw)
        reasoning = observation['reasoning_windows']
        primary = reasoning['32']['first_window'] if reasoning else None
        length = row['completion_tokens']
        records.append({'case_id': case_id, 'family': row['family'], 'difficulty': row['difficulty'],
                        'correct': row['passed'], 'normal_completion': row['normal_completion'],
                        'completion_tokens': length,
                        'length_bucket': '<128' if length < 128 else '128-511' if length < 512 else '512-2047' if length < 2048 else '>=2048',
                        'complete_coverage': observation['coverage']['complete_coverage'],
                        'reasoning_boundary': observation['reasoning_boundary'],
                        'primary_score': primary})
    available = [(row['primary_score'], row['correct']) for row in records if row['primary_score'] is not None]
    groups = {}
    for field in ('family', 'difficulty', 'length_bucket', 'correct', 'normal_completion'):
        groups[field] = {}
        for value in sorted({str(row[field]) for row in records}):
            members = [row for row in records if str(row[field]) == value]
            eligible = [(row['primary_score'], row['correct']) for row in members if row['primary_score'] is not None]
            groups[field][value] = {'tasks': len(members),
                'complete_coverage': sum(row['complete_coverage'] for row in members),
                'primary_available': len(eligible),
                'primary_correct': sum(correct for _, correct in eligible),
                'primary_incorrect': sum(not correct for _, correct in eligible),
                'fixed_direction_auroc': auc(eligible)}
    measured_left = [row for row, _, _ in left_data.values() if not row['warmup']]
    measured_right = [row for row, _, _ in right_data.values() if not row['warmup']]
    complete_plan = set(left_data) == set(right_data) and len(right_data) == right['expected_requests'] == left['expected_requests']
    return {'kind': 'Passive exploratory analysis; not an acceptance audit or online stopping validation',
            'baseline': str(baseline), 'observed': str(observed),
            'baseline_status': left['status'], 'observed_status': right['status'],
            'all_60_observations_retained': len(records) == 60,
            'same_complete_plan': complete_plan,
            'same_recorded_grader_sha256': grader,
            'grading_limit': 'Stored grades agree with reports; identical recorded grading code, without independent re-execution.',
            'output_mismatches': mismatches, 'measured_tasks': len(records),
            'primary_available': len(available), 'primary_correct': sum(correct for _, correct in available),
            'primary_incorrect': sum(not correct for _, correct in available),
            'primary_missing': len(records) - len(available), 'fixed_direction_auroc': auc(available),
            'coverage_and_missingness': groups,
            'boundary_counts': dict(Counter(row['reasoning_boundary'] for row in records)),
            'measured_request_seconds': {'baseline': sum(row['seconds'] for row in measured_left) if complete_plan else None,
                                         'observed': sum(row['seconds'] for row in measured_right) if complete_plan else None},
            'timing_availability': 'Comparable plan totals only when both complete plans were retained; otherwise null.',
            'timing_limit': 'Sequential configuration runs; descriptive overhead only, not randomized paired timing.',
            'selection_bias': 'Availability requires full later coverage and an exact closed reasoning boundary; truncations can be excluded systematically.',
            'quality_limit': 'Known development outcomes; few errors; no threshold fitting, no holdout promotion and no 0.5pp claim.',
            'records': records}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--observed', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = summarize(args.baseline, args.observed)
    result['analysis_source_sha256'] = digest(Path(__file__))
    result['observer_sha256'] = digest(ROOT / 'tools/reasoning_confidence.py')
    result['evidence_indices'] = {str(root): digest(root / 'evidence-index.json') for root in (args.baseline, args.observed)}
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key: value for key, value in result.items() if key != 'records'}, indent=2))
