#!/usr/bin/env -S python3 -B
"""Compare checksum-bound development screens, including fully costed failures.

This is descriptive evidence review, not successful benchmark acceptance.
"""
import sys
sys.dont_write_bytecode = True
import argparse
import ast
import json
from pathlib import Path
from reasoning_diagnostics import analyze_run, sha, usage_counts
from reasoning_policy import apply_policy
from reasoning_fallback import (CONTROLLERS, VARIANTS, EXPERIMENTS, PROFILES, CONTINUATIONS, MARKERS, NATIVE, PLANNING, ROOM, FALLBACK, LIVE,
                                   IDLE_GATED, replay, run as run_controller)


def grader_fingerprint(directory):
    tree = ast.parse((directory / 'source-snapshot/tests/reasoning_benchmark.py').read_text())
    nodes = [node for node in tree.body if
             isinstance(node, ast.FunctionDef) and node.name in ('grade', 'final_line') or
             isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and
                 target.id == 'GRADER_VERSION' for target in node.targets)]
    if len(nodes) != 3:
        raise ValueError('Missing archived grader definitions')
    import hashlib
    material = '\n'.join(ast.dump(node, include_attributes=False) for node in nodes)
    material += sha(directory / 'source-snapshot/tests/coding_runner.py')
    return hashlib.sha256(material.encode()).hexdigest()


def load_screen(directory):
    directory = directory.resolve()
    diagnostic = analyze_run(directory)
    if diagnostic['unassigned_attempt_requests']:
        raise ValueError('Unassigned issued requests prevent complete cost comparison')
    index = json.loads((directory / 'evidence-index.json').read_text())['files']

    def read(path):
        if str(path.relative_to(directory)) not in index:
            raise ValueError('Required comparison input was not indexed')
        return json.loads(path.read_text())

    report = read(directory / 'report.json')
    identity = read(directory / 'identity.json')
    sources = read(directory / 'sources.json')
    for name, expected in sources.items():
        path = directory / 'source-snapshot' / name
        if str(path.relative_to(directory)) not in index or sha(path) != expected:
            raise ValueError('Invalid archived source')
    if report.get('split') != 'dev' or not report.get('single_policy'):
        raise ValueError('Requires one policy and the development split')
    cap = report.get('max_tokens', 4096)
    if type(cap) is not int or cap not in (4096, 8192):
        raise ValueError('Invalid recorded cap')
    if report.get('server_idle_after_run') is not True:
        raise ValueError('Server was not confirmed idle')
    plan = read(directory / 'plan.json')
    if [{key: row[key] for key in ('case_id', 'policy', 'warmup')} for row in report['rows']] != plan[:len(report['rows'])]:
        raise ValueError('Saved rows differ from declared plan')
    fixtures = read(directory / 'fixtures.json')
    if sha(directory / 'fixtures.json') != sources[report['fixture_source']]:
        raise ValueError('Fixture source mismatch')
    if fixtures.get('schema_version') == 3:
        from reasoning_suite import expanded_suite
        if fixtures != expanded_suite():
            raise ValueError('120-task fixture differs from frozen expansion')
    cases = {case['id']: case for case in fixtures['cases']}
    if report['single_policy'] in CONTROLLERS and sources['tools/strategic_reasoning.py'] != sha(Path(__file__).with_name('strategic_reasoning.py')):
        raise ValueError('Controller replay requires the measured implementation')
    if report['single_policy'] in FALLBACK + LIVE:
        for name in ('reasoning_fallback.py', 'reasoning_profiles.py'):
            if sources.get('tools/' + name) != sha(Path(__file__).with_name(name)):
                raise ValueError('Fallback replay requires the measured implementation')
    if report['single_policy'] in VARIANTS and sources.get('tools/reasoning_variants.py') != sha(Path(__file__).with_name('reasoning_variants.py')):
        raise ValueError('Variant replay requires the measured implementation')
    if report['single_policy'] in EXPERIMENTS and sources.get('tools/reasoning_experiments.py') != sha(Path(__file__).with_name('reasoning_experiments.py')):
        raise ValueError('Experiment replay requires the measured implementation')
    if report['single_policy'] in PROFILES + CONTINUATIONS and sources.get('tools/reasoning_profiles.py') != sha(Path(__file__).with_name('reasoning_profiles.py')):
        raise ValueError('Profile replay requires the measured implementation')
    if report['single_policy'] in PLANNING + ROOM:
        names = ('reasoning_planning.py', 'reasoning_code_exit.py', 'reasoning_profiles.py',
                 'reasoning_native.py', 'reasoning_variants.py', 'reasoning_experiments.py')
        if report['single_policy'] in ROOM:
            names += ('reasoning_room.py',)
        for name in names:
            if sources.get('tools/' + name) != sha(Path(__file__).with_name(name)):
                raise ValueError('Planning/room replay requires the measured dependency: ' + name)
    if report['single_policy'] in NATIVE and sources.get('tools/reasoning_native.py') != sha(Path(__file__).with_name('reasoning_native.py')):
        raise ValueError('Native replay requires the measured implementation')
    if report['single_policy'] in MARKERS and sources.get('tools/reasoning_sampling.py') != sha(Path(__file__).with_name('reasoning_sampling.py')):
        raise ValueError('Marker replay requires the measured implementation')
    if report['single_policy'] in CONTINUATIONS:
        for name in ('reasoning_controllers.py', 'reasoning_continuation.py'):
            if sources.get('tools/' + name) != sha(Path(__file__).with_name(name)):
                raise ValueError('Continuation replay requires the measured implementation')
    if type(report.get('cache_prompt', False)) is not bool:
        raise ValueError('Invalid recorded cache setting')
    measured = {}
    for row, observation in zip(report['rows'], diagnostic['rows']):
        artifact = directory / row['artifact']
        request = read(artifact / 'request.json')
        if request.get('max_tokens') != cap or request.get('reasoning_effort') != 'medium':
            raise ValueError('Request cap or effort mismatch')
        case = cases.get(row['case_id'])
        if case is None and row['warmup'] and row['case_id'] == 'controller/warmup/boolean':
            case = {'family': 'bbh'}
        if case is None:
            raise ValueError('Task absent from frozen fixture')
        if 'prompt' in case:
            original = {'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content': case['prompt']}],
                        'reasoning_effort': 'medium', 'max_tokens': cap, 'temperature': 0,
                        'seed': 4711, 'cache_prompt': report.get('cache_prompt', False)}
            expected = apply_policy(original, 'baseline' if row['policy'] in CONTROLLERS else row['policy'], report['budget'])
            if report.get('observe_confidence'):
                expected.update(logprobs=True, top_logprobs=20)
            if request != expected:
                raise ValueError('Original request differs from frozen task contract')
        if row['family'] != case['family'] or row.get('difficulty') != case.get('difficulty'):
            raise ValueError('Case metadata mismatch')
        saved = [{'request': read(path), 'response': read(path.with_name('response.json'))}
                 for path in sorted(artifact.glob('attempt-*/request.json'))]
        if row['policy'] in IDLE_GATED:
            for i in range(1, len(saved)):
                state = read(artifact / f'attempt-{i:02d}' / 'before-retry-slots.json')
                if not state or any(slot.get('is_processing', True) for slot in state):
                    raise ValueError('Retry was not confirmed idle')
        if observation['all_returned_attempt_usage'] is None:
            raise ValueError('Unknown attempt cost cannot support a comparison')
        if (artifact / 'response.json').exists():
            response = read(artifact / 'response.json')
            if row['policy'] in CONTROLLERS:
                replay(request, row['policy'], response, report['budget'])
                if saved != response['bonsai_controller']['attempts']:
                    raise ValueError('Controller and saved attempts differ')
            elif saved != [{'request': request, 'response': response}]:
                raise ValueError('Single request and saved attempt differ')
            if usage_counts(response) != observation['all_returned_attempt_usage']:
                raise ValueError('Aggregate usage differs from raw attempts')
            grade = read(artifact / 'grade.json')
            if type(grade['passed']) is not bool or row['passed'] != grade['passed']:
                raise ValueError('Recorded grade mismatch')
            choice = response['choices'][0]
            message = choice['message']
            normal = (choice['finish_reason'] == 'stop' and
                      bool((message.get('content') or '').strip()) and
                      bool((message.get('reasoning_content') or '').strip()))
            if row['normal_completion'] != normal:
                raise ValueError('Recorded completion status differs from raw response')
        else:
            # Reproduce the issued calls and the terminal exception. A capped
            # failure has no invented selected response or successful grade.
            failure = read(artifact / 'error.json')
            if failure != row or row['normal_completion'] or row['passed']:
                raise ValueError('Invalid retained failure')
            pending = iter(saved)
            def call(expected):
                attempt = next(pending)
                if expected != attempt['request']:
                    raise ValueError('Failed attempt request differs from plan')
                return attempt['response']
            try:
                run_controller(request, row['policy'], call, report['budget'])
            except ValueError as error:
                if f'ValueError: {error}' != row['error']:
                    raise ValueError('Failure did not reproduce') from error
            else:
                raise ValueError('Archived failure no longer fails')
            if next(pending, None) is not None or saved[-1]['response']['choices'][0]['finish_reason'] != 'length':
                raise ValueError('Failure contains unused calls or is not a returned cap')
        for key, value in observation['all_returned_attempt_usage'].items():
            if row.get(key) != value:
                raise ValueError('Unknown or mismatched outer cost')
        if not row['warmup']:
            if row['case_id'] in measured:
                raise ValueError('Duplicate measured task')
            measured[row['case_id']] = (row, request)
    full = len(report['rows']) == report['expected_requests'] == len(plan)
    expected = {case['id'] for case in cases.values() if case['split'] == 'dev'}
    full = full and set(measured) == expected and len(expected) in (60, 120)
    warmup_ids = [row['case_id'] for row in report['rows'] if row['warmup']]
    expected_warmups = {case['id'] for case in cases.values() if case['split'] == 'warmup'}
    if report['single_policy'] in CONTROLLERS:
        expected_warmups.add('controller/warmup/boolean')
    if full and (set(warmup_ids) != expected_warmups or len(warmup_ids) != len(expected_warmups)):
        raise ValueError('Excluded warmup coverage differs from the declared configuration')
    return report, identity, measured, full


def compare(baseline, candidate):
    left, li, ld, lf = load_screen(baseline)
    right, ri, rd, rf = load_screen(candidate)
    if left['single_policy'] != 'baseline':
        raise ValueError('Left screen must be baseline')
    for key in ('image_id', 'container_id', 'argv', 'executable', 'models'):
        if li[key] != ri[key]:
            raise ValueError('Runtime identity differs: ' + key)
    if left.get('max_tokens', 4096) != right.get('max_tokens', 4096):
        raise ValueError('Cannot compare different completion caps')
    if sha(baseline / 'fixtures.json') != sha(candidate / 'fixtures.json') or grader_fingerprint(baseline) != grader_fingerprint(candidate):
        raise ValueError('Fixtures or grader differ')
    pairs = []
    for case_id in sorted(set(ld) & set(rd)):
        lrow, lrequest = ld[case_id]
        rrow, rrequest = rd[case_id]
        # Non-controller prompt policies deliberately add instructions; retain
        # the original user task and all generation controls for comparison.
        controls = ('model', 'reasoning_effort', 'max_tokens', 'temperature', 'seed', 'cache_prompt')
        if any(lrequest.get(key) != rrequest.get(key) for key in controls) or lrequest['messages'][-1] != rrequest['messages'][-1]:
            raise ValueError('Unmatched task or generation controls')
        if right['single_policy'] in CONTROLLERS and lrequest != rrequest:
            raise ValueError('Unmatched controller outer request')
        if right['single_policy'] not in CONTROLLERS and apply_policy(lrequest, right['single_policy'], right['budget']) != rrequest:
            raise ValueError('Candidate prompt policy does not reproduce')
        pairs.append({'case_id': case_id, 'difficulty': lrow.get('difficulty'),
                      'baseline_passed': lrow['passed'], 'candidate_passed': rrow['passed'],
                      'baseline_normal': lrow['normal_completion'], 'candidate_normal': rrow['normal_completion'],
                      'baseline_tokens': lrow['total_tokens'], 'candidate_tokens': rrow['total_tokens'],
                      'baseline_seconds': lrow['seconds'], 'candidate_seconds': rrow['seconds']})
    totals = {}
    for label in ('baseline', 'candidate'):
        totals[label] = {'correct': sum(row[label + '_passed'] for row in pairs),
                         'normal': sum(row[label + '_normal'] for row in pairs),
                         'total_tokens': sum(row[label + '_tokens'] for row in pairs),
                         'request_seconds': sum(row[label + '_seconds'] for row in pairs)}
    full = lf and rf and len(pairs) == len(ld) == len(rd)
    return {'kind': 'Descriptive checksum-bound development comparison; no population quality guarantee',
            'source_sha256': sha(Path(__file__)), 'baseline_run': str(baseline.resolve()),
            'candidate_run': str(candidate.resolve()), 'baseline_status': left['status'],
            'candidate_status': right['status'], 'baseline_index_sha256': sha(baseline / 'evidence-index.json'),
            'candidate_index_sha256': sha(candidate / 'evidence-index.json'),
            'max_tokens': left.get('max_tokens', 4096), 'full_sixty_task_coverage': full and len(pairs) == 60,
            'full_suite_coverage': full, 'suite_tasks': len(ld),
            'paired_tasks': len(pairs), 'totals_on_retained_pairs': totals,
            'whole_suite_token_reduction': 1 - totals['candidate']['total_tokens'] / totals['baseline']['total_tokens'] if full else None,
            'whole_suite_time_reduction': 1 - totals['candidate']['request_seconds'] / totals['baseline']['request_seconds'] if full else None,
            'timing_protocol': 'Sequential warmed configuration runs; order, temperature and clock effects are not isolated.',
            'paired_losses': [row['case_id'] for row in pairs if row['baseline_passed'] and not row['candidate_passed']],
            'paired_wins': [row['case_id'] for row in pairs if not row['baseline_passed'] and row['candidate_passed']],
            'acceptance': 'Not established: all answers must finish normally and an independent quality evaluation is required.',
            'pairs': pairs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if any(args.output.resolve().is_relative_to(path.resolve()) for path in (args.baseline, args.candidate)):
        parser.error('Keep analysis outside immutable raw run directories')
    result = compare(args.baseline, args.candidate)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key: value for key, value in result.items() if key != 'pairs'}, indent=2))


if __name__ == '__main__':
    main()
