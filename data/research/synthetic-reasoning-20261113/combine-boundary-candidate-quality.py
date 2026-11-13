"""Join complete candidate evidence with frozen prose and unchanged code grades."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tests'))
from synthetic_reasoning_benchmark import audit


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('review', type=Path)
    parser.add_argument('references', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--platform', required=True, choices=('wsl', 'sm89'))
    args = parser.parse_args()
    audit_result = audit(args.candidate)
    if args.output.exists():
        raise ValueError('Preserve prior results; output must be new')
    review = args.review
    report_path = args.candidate / 'report.json'
    report = json.loads(report_path.read_text())
    if report['policy'] != 'bounded-punctuation-grace':
        raise ValueError('Wrong policy')
    fixture = json.loads((args.candidate / 'fixtures.json').read_text())
    cases = {case['id']: case for case in fixture['cases']}
    task_hashes = {name: hashlib.sha256(json.dumps(case, sort_keys=True).encode()).hexdigest()
                   for name, case in cases.items()}
    consensus_path = review / 'consensus-before-unblinding.json'
    freeze_path = review / 'consensus-freeze.json'
    freeze = json.loads(freeze_path.read_text())
    if sha(consensus_path) != freeze['consensus_sha256']:
        raise ValueError('Changed frozen candidate consensus')
    grades = {row['review_id']: row for row in json.loads(consensus_path.read_text())}
    reused_path = review / 'frozen-reused-grades.json'
    for row in json.loads(reused_path.read_text()):
        original_path = ROOT / row['source_consensus']
        if sha(original_path) != row['source_sha256']:
            raise ValueError('Changed reused frozen source')
        grade = row['grade']
        originals = [value for value in json.loads(original_path.read_text())
                     if value['task_sha256'] == grade['task_sha256']
                     and value['answer_sha256'] == grade['answer_sha256']]
        if not originals or any(any(value[key] != grade[key] for key in
                ('criterion_scores', 'critical_errors', 'solved')) for value in originals):
            raise ValueError('Reused grade differs from its original frozen content')
        if grade['review_id'] in grades:
            raise ValueError('Duplicate reused and newly reviewed grade')
        grades[grade['review_id']] = grade
    packet_path = review / 'all-prose-packet.json'
    packet = {row['review_id']: row for row in json.loads(packet_path.read_text())}
    if len(grades) != 40 or set(grades) != set(packet):
        raise ValueError('Incomplete prose coverage')
    key_path = review / 'private-key.json'
    key = json.loads(key_path.read_text())
    answers_path = review / 'answers.jsonl'
    answer_list = list(map(json.loads, answers_path.read_text().splitlines()))
    answers = {row['response_id']: row for row in answer_list}
    measured = {row['case_id']: row for row in report['rows'] if not row['warmup']}
    if (len(answer_list) != 60 or len(answers) != 60 or
            {row['case_id'] for row in answer_list} != set(cases)):
        raise ValueError('Requires exactly60 source-bound review answers')
    for answer in answer_list:
        if answer['response_id'] != report['policy'] + ':' + answer['case_id']:
            raise ValueError('Review case and response identity mismatch')
        original = json.loads((args.candidate / measured[answer['case_id']]['artifact']
                               / 'response.json').read_text())
        content = original['choices'][0]['message'].get('content') or ''
        if answer['answer'] != content:
            raise ValueError('Review answer differs from audited candidate raw content')
    rows = []
    for item in key:
        grade, public = grades[item['review_id']], packet[item['review_id']]
        if (grade['task_sha256'] != task_hashes[item['case_id']] or
                grade['task_sha256'] != public['task_sha256'] or
                grade['answer_sha256'] != public['answer_sha256'] or
                grade['answer_sha256'] != item['answer_sha256'] or
                hashlib.sha256(answers[item['response_id']]['answer'].encode()).hexdigest()
                != item['answer_sha256']):
            raise ValueError('Prose task/answer identity mismatch')
        scores = grade['criterion_scores']
        if (len(scores) != len(public['rubric']['criteria']) or
                any(type(value) is not int or value not in (0, 1, 2) for value in scores) or
                type(grade['solved']) is not bool or
                not isinstance(grade['critical_errors'], list)):
            raise ValueError('Invalid frozen grade schema')
        rows.append({'case_id': item['case_id'], 'response_id': item['response_id'],
                     'answer_sha256': item['answer_sha256'],
                     'passed': grade['solved'] and all(value == 2 for value in scores)
                     and not grade['critical_errors'],
                     'assessment': 'frozen-independent-review-or-exact-frozen-reuse'})
    software_path = review / 'software-evidence/graded/grades.json'
    software_index = review / 'software-evidence/evidence-index.json'
    for name, expected in json.loads(software_index.read_text())['files'].items():
        if sha(software_index.parent / name) != expected:
            raise ValueError('Changed restricted software-grading evidence')
    software = json.loads(software_path.read_text())
    software_summary = json.loads((review / 'software-evidence/summary.json').read_text())
    if software_summary['status'] != 'completed' or len(software) != 20:
        raise ValueError('Incomplete executable quality evidence')
    for grade in software:
        answer = answers[grade['response_id']]
        if (grade['case_id'] != answer['case_id'] or
                grade['task_sha256'] != task_hashes[answer['case_id']] or
                hashlib.sha256(answer['answer'].encode()).hexdigest() != grade['answer_sha256']):
            raise ValueError('Software answer identity mismatch')
        rows.append({'case_id': grade['case_id'], 'response_id': grade['response_id'],
                     'answer_sha256': grade['answer_sha256'],
                     'passed': grade['functional_result']['passed'],
                     'assessment': 'unchanged-restricted-executable-checks'})
    if len(rows) != 60 or len({row['case_id'] for row in rows}) != 60 or {row['case_id'] for row in rows} != set(cases):
        raise ValueError('Requires full60 coverage')
    references = json.loads(args.references.read_text())
    expected_kind = {'wsl': 'complete-synthetic-development-quality',
                     'sm89': 'complete-sm89-synthetic-development-quality'}[args.platform]
    if references['kind'] != expected_kind:
        raise ValueError('Reference platform label mismatch')
    candidate_identity = json.loads((args.candidate / 'identity.json').read_text())
    paired = {}
    for policy in ('baseline', 'bounded-delimiter'):
        reference_folder = args.candidate.parent / policy
        audit(reference_folder)
        if sha(reference_folder / 'evidence-index.json') != references['policies'][policy]['evidence_index_sha256']:
            raise ValueError('Reference quality does not bind this cohort evidence')
        reference_identity = json.loads((reference_folder / 'identity.json').read_text())
        if any(reference_identity[key] != candidate_identity[key]
               for key in ('container_id', 'image_id', 'compute_capability')):
            raise ValueError('Reference and candidate have different runtime identities')
        previous = {row['case_id']: row['passed'] for row in references['rows']
                    if row['response_id'].startswith(policy + ':')}
        if set(previous) != set(cases):
            raise ValueError('Requires complete reference60')
        losses = [row['case_id'] for row in rows if previous[row['case_id']] and not row['passed']]
        gains = [row['case_id'] for row in rows if not previous[row['case_id']] and row['passed']]
        execution = references['policies'][policy]['execution']
        paired[policy] = {'losses': losses, 'gains': gains,
            'accuracy_change_pp': 100 * (len(gains) - len(losses)) / 60,
            'generated_token_change_fraction': report['summary']['generated_tokens'] / execution['generated_tokens'] - 1,
            'task_wall_change_fraction': report['summary']['task_generation_seconds'] / execution['task_generation_seconds'] - 1}
    paths = [consensus_path, freeze_path, reused_path, packet_path, key_path,
             answers_path, software_path, software_index,
             review / 'software-evidence/summary.json',
             report_path, args.candidate / 'evidence-index.json', args.references,
             Path(__file__)]
    result = {'kind': 'complete-boundary-grace-synthetic-development-quality',
        'platform': args.platform, 'policy': report['policy'], 'tasks': 60,
        'passed': sum(row['passed'] for row in rows), 'execution': report['summary'],
        'execution_audit': audit_result, 'by_domain': {}, 'by_difficulty': {},
        'paired': paired, 'review_freeze': freeze,
        'sources': {str(path.resolve().relative_to(ROOT)): sha(path) for path in paths},
        'rows': rows, 'notice': 'Development evidence only. Not population proof of<=0.5pp loss. Raw inference report remains unchanged with its original pending-quality status.'}
    for field, values in (('domain', ('proof', 'software', 'philosophy')),
                          ('difficulty', ('easy', 'hard'))):
        result['by_' + field] = {value: {'tasks': sum(cases[row['case_id']][field] == value for row in rows),
            'passed': sum(row['passed'] for row in rows if cases[row['case_id']][field] == value)}
            for value in values}
    result['full60_gate_met_vs_bounded'] = (not paired['bounded-delimiter']['losses']
        and paired['bounded-delimiter']['generated_token_change_fraction'] <= -.05
        and paired['bounded-delimiter']['task_wall_change_fraction'] <= -.05)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key: value for key, value in result.items() if key not in ('rows', 'sources', 'review_freeze')}, indent=2))


if __name__ == '__main__':
    main()
