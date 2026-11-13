"""Join checksum-bound complete component evidence with frozen independent grades."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import importlib.util
import json
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / 'tests'), str(ROOT / 'tools')]
from benchmark_evidence import atomic_json, digest
spec = importlib.util.spec_from_file_location('component', HERE / 'run-final-concision-component.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--review', type=Path, required=True)
    parser.add_argument('--software', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('Do not overwrite a recorded analysis')
    for directory in (args.baseline, args.candidate):
        runner.audit(directory)
    relative = HERE.relative_to(ROOT)
    for name in ('fixtures.json', 'source-snapshot/' + str(relative / 'final-concision-component-rubrics.json'),
                 'source-snapshot/' + str(relative / 'final-concision-component-checks.json')):
        if digest(args.baseline / name) != digest(args.candidate / name):
            raise ValueError('Different paired frozen task or grading input: ' + name)
    fixture = json.loads((args.baseline / 'fixtures.json').read_text())
    cases_by_id = {case['id']: case for case in fixture['cases']}
    frozen_rubrics = json.loads((args.baseline / 'source-snapshot' / relative / 'final-concision-component-rubrics.json').read_text())
    consensus = json.loads((args.review / 'consensus.json').read_text())
    packet = json.loads((args.review / 'packet.json').read_text())
    if consensus['packet_sha256'] != digest(args.review / 'packet.json'):
        raise ValueError('Changed blinded packet')
    for name, checksum in consensus['initials'].items():
        if digest(args.review / name) != checksum:
            raise ValueError('Changed independent initial review')
    prose = {row['review_id']: row for row in consensus['grades']}
    mapping = json.loads((args.review / 'private-key.json').read_text())
    packet_by_id = {row['review_id']: row for row in packet['items']}
    if len(prose) != 16 or len(mapping) != 16 or len(packet_by_id) != 16:
        raise ValueError('Incomplete prose review coverage')
    indexed = {}
    for key in mapping:
        value = prose[key['review_id']]
        item = packet_by_id[key['review_id']]
        checksum = hashlib.sha256(item['answer'].encode()).hexdigest()
        if checksum != key['answer_sha256'] or checksum != value['answer_sha256']:
            raise ValueError('Changed prose answer')
        if len(value['scores']) != len(item['criteria']):
            raise ValueError('Changed prose criteria coverage')
        indexed[key['response_id']] = dict(value, answer=item['answer'], raw_sha256=key['raw_sha256'], criteria=item['criteria'], prompt=item['prompt'])
    software_index = json.loads((args.software / 'evidence-index.json').read_text())
    for name, checksum in software_index['files'].items():
        path = (args.software / name).resolve()
        if not path.is_relative_to(args.software.resolve()) or digest(path) != checksum:
            raise ValueError('Changed software execution evidence')
    functional = json.loads((args.software / 'functional-grades.json').read_text())
    manual = json.loads((args.software / 'manual-grades.json').read_text())
    if manual['functional_grades_sha256'] != digest(args.software / 'functional-grades.json'):
        raise ValueError('Changed manual-review source')
    manual_by_id = {row['response_id']: row for row in manual['grades']}
    if len(functional) != 16 or len(manual_by_id) != 16:
        raise ValueError('Incomplete software coverage')
    for row in functional:
        value = manual_by_id[row['response_id']]
        checksum = hashlib.sha256(row['answer'].encode()).hexdigest()
        if checksum != row['answer_sha256'] or checksum != value['answer_sha256']:
            raise ValueError('Changed manually graded software answer')
        if len(value['scores']) != len(row['manual_criteria']):
            raise ValueError('Missing manual criterion')
        full = row['functional_result']['passed'] and row['normal_finish'] and all(x == 2 for x in value['scores']) and not value['critical_errors']
        if value['full_pass'] != full:
            raise ValueError('Wrong manually graded software full pass')
        indexed[row['response_id']] = dict(value, answer=row['answer'], raw_sha256=row['raw_sha256'], functional_pass=row['functional_result']['passed'], criteria=row['manual_criteria'])
    identities = [json.loads((directory / 'identity.json').read_text()) for directory in (args.baseline, args.candidate)]
    for name in ('container_id', 'image_id', 'argv', 'models'):
        if identities[0][name] != identities[1][name]:
            raise ValueError('Different same-platform runtime identity: ' + name)
    output = {'kind': 'complete-development-concision16-comparison', 'status': 'completed',
              'quality_notice': 'Development screen, not an independent holdout or a population0.5pp assurance.',
              'arms': {}, 'cases': {}, 'source_bindings': {}}
    for directory, arm in ((args.baseline, 'baseline'), (args.candidate, 'final-concision')):
        report = json.loads((directory / 'report.json').read_text())
        if report['policy'] != arm:
            raise ValueError('Wrong arm policy')
        cases = {}
        measured = [row for row in report['rows'] if not row['warmup']]
        for row in measured:
            response_id = directory.name + ':' + row['case_id']
            grade = indexed.pop(response_id)
            case = cases_by_id[row['case_id']]
            rubric_group = 'software_manual' if case['domain'] == 'software' else 'prose'
            expected_criteria = frozen_rubrics[rubric_group][row['case_id'].split('/')[-1]]['criteria']
            if grade['criteria'] != expected_criteria or len(grade['scores']) != len(expected_criteria):
                raise ValueError('Review criteria differ from the frozen rubric')
            if rubric_group == 'prose' and grade['prompt'] != case['prompt']:
                raise ValueError('Review prompt differs from the frozen task')
            raw_path = directory / row['artifact'] / 'response.json'
            raw = json.loads(raw_path.read_text())
            if grade['answer'] != (raw['choices'][0]['message'].get('content') or '') or grade['raw_sha256'] != digest(raw_path):
                raise ValueError('Grade is not bound to the original raw answer')
            if any(type(x) is not int or not 0 <= x <= 2 for x in grade['scores']):
                raise ValueError('Invalid criterion scores')
            full = row['normal_finish'] and all(x == 2 for x in grade['scores']) and not grade['critical_errors'] and grade.get('functional_pass', True)
            cases[row['case_id']] = {'full_pass': bool(full), 'scores': grade['scores'], 'critical_errors': grade['critical_errors'],
                                     'generated_tokens': row['completion_tokens'], 'seconds': row['seconds'], 'finish': row['terminal_finish_reason']}
        output['cases'][arm] = cases
        warmups = [row for row in report['rows'] if row['warmup']]
        output['arms'][arm] = dict(report['summary'], full_passes=sum(row['full_pass'] for row in cases.values()),
            warmup_generated_tokens=sum(row['completion_tokens'] for row in warmups), warmup_seconds=sum(row['seconds'] for row in warmups),
            arm_elapsed_seconds=report['elapsed_seconds'], median_task_seconds=statistics.median(row['seconds'] for row in measured),
            max_task_seconds=max(row['seconds'] for row in measured), max_task_generated_tokens=max(row['completion_tokens'] for row in measured))
        output['arms'][arm]['quality'] = {'full_passes': sum(row['full_pass'] for row in cases.values()), 'tasks': len(cases)}
        output['arms'][arm]['quality_notice'] = 'Completed frozen software checks/manual inspection and two substantive prose reviews; development evidence only.'
        output['source_bindings'][str(directory / 'evidence-index.json')] = digest(directory / 'evidence-index.json')
    if indexed:
        raise ValueError('Unmatched quality outputs')
    base, candidate = output['cases']['baseline'], output['cases']['final-concision']
    losses = [key for key in base if base[key]['full_pass'] and not candidate[key]['full_pass']]
    gains = [key for key in base if not base[key]['full_pass'] and candidate[key]['full_pass']]
    criteria_losses = {key: [i for i, (x, y) in enumerate(zip(base[key]['scores'], candidate[key]['scores'])) if y < x] for key in base}
    criteria_losses = {key: value for key, value in criteria_losses.items() if value}
    b, c = output['arms']['baseline'], output['arms']['final-concision']
    token_saving = 1 - c['generated_tokens'] / b['generated_tokens']
    time_saving = 1 - c['task_generation_seconds'] / b['task_generation_seconds']
    output['comparison'] = {'paired_full_pass_losses': losses, 'paired_full_pass_gains': gains,
                            'new_mandatory_criterion_losses': criteria_losses,
                            'generated_token_saving_fraction': token_saving,
                            'summed_task_time_saving_fraction': time_saving,
                            'screen_pass': not losses and not criteria_losses and token_saving >= .05 and time_saving >= .05}
    for path in (args.review / 'consensus.json', args.review / 'packet.json', args.review / 'private-key.json', args.software / 'evidence-index.json', args.software / 'manual-grades.json', Path(__file__)):
        output['source_bindings'][str(path)] = digest(path)
    for directory in (args.baseline, args.candidate):
        for name in ('fixtures.json', 'source-snapshot/' + str(relative / 'final-concision-component-rubrics.json'),
                     'source-snapshot/' + str(relative / 'final-concision-component-checks.json')):
            output['source_bindings'][str(directory / name)] = digest(directory / name)
    atomic_json(args.output, output)
    print(json.dumps({'arms': output['arms'], 'comparison': output['comparison']}, indent=2))


if __name__ == '__main__':
    main()
