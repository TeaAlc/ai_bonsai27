#!/usr/bin/env -S python3 -B
"""Validate synthetic development probes; export model inputs and blinded reviews."""
import sys
sys.dont_write_bytecode = True
import argparse
import ast
import hashlib
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'tests/reasoning-data/synthetic60.json'


def validate(fixture):
    cases = fixture['cases']
    if fixture.get('kind') != 'synthetic-development-only' or len(cases) != 60:
        raise ValueError('Requires the 60-task synthetic development suite')
    if len({row['id'] for row in cases}) != 60 or len({row['prompt'] for row in cases}) != 60:
        raise ValueError('Duplicate task ID or prompt')
    for tier in ('easy', 'hard'):
        for domain in ('proof', 'software', 'philosophy'):
            selected = [row for row in cases if row['difficulty'] == tier and row['domain'] == domain]
            if len(selected) != 10:
                raise ValueError('Each difficulty/domain cell must contain ten tasks')
    for row in cases:
        evaluation = row['evaluation']
        if not row['id'].startswith('synthetic/') or not evaluation.get('reference') or not row['diagnostic']['hazard']:
            raise ValueError('Missing synthetic identity, reference or diagnostic purpose')
        if row['domain'] == 'software':
            if evaluation['kind'] != 'isolated_python':
                raise ValueError('Software requires isolated functional checks')
            ast.parse(evaluation['assertions'])
        elif evaluation['kind'] != 'blind_rubric' or not evaluation.get('criteria'):
            raise ValueError('Proof and philosophy require substantive blind review')
    warmups = fixture.get('excluded_warmups', [])
    if (len(warmups) != 6 or len({row['id'] for row in warmups}) != 6 or
            len({row['prompt'] for row in warmups}) != 6 or
            {row['id'] for row in warmups} & {row['id'] for row in cases} or
            {(row['difficulty'], row['domain']) for row in warmups} !=
            {(tier, domain) for tier in ('easy', 'hard')
             for domain in ('proof', 'software', 'philosophy')} or
            {row['prompt'] for row in warmups} & {row['prompt'] for row in cases}):
        raise ValueError('Requires six separate excluded domain/difficulty warmups')
    return cases


def requests(fixture, completion_cap=8192, warmup=False):
    """Never send private evaluation data, reference sketches or difficulty labels."""
    if type(completion_cap) is not int or completion_cap not in (128, 256, 512, 1024, 2048, 4096, 8192):
        raise ValueError('Unsupported completion cap')
    cases = validate(fixture)
    return [{'case_id': row['id'], 'request': {
        'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content': row['prompt']}],
        'reasoning_effort': 'medium', 'temperature': 0, 'seed': 4711,
        'cache_prompt': True, 'max_tokens': completion_cap}}
        for row in (fixture['excluded_warmups'] if warmup else cases)]


def blinded_packet(fixture, answers):
    cases = {row['id']: row for row in validate(fixture)}
    if len({row['response_id'] for row in answers}) != len(answers):
        raise ValueError('Response IDs must be unique')
    shuffled = list(answers)
    random.Random(4711).shuffle(shuffled)
    packet, key = [], []
    for number, row in enumerate(shuffled):
        case = cases[row['case_id']]
        if case['domain'] == 'software':
            continue
        answer = row['answer']
        if not isinstance(answer, str):
            raise ValueError('Answers must be text')
        anonymous = f'review-{number + 1:04d}'
        checksum = hashlib.sha256(answer.encode()).hexdigest()
        packet.append({'review_id': anonymous, 'answer_sha256': checksum,
            'task_sha256': hashlib.sha256(json.dumps(case, sort_keys=True).encode()).hexdigest(),
            'prompt': case['prompt'], 'answer': answer,
            'rubric': case['evaluation'], 'quality': None, 'review_notes': ''})
        key.append({'review_id': anonymous, 'response_id': row['response_id'],
            'case_id': row['case_id'], 'answer_sha256': checksum})
    return packet, key


def grade_software(fixture, answers, directory):
    """Run private assertions in the existing restricted container, never in the host."""
    sys.path.insert(0, str(ROOT / 'tests'))
    from coding_runner import run_generated
    cases = {row['id']: row for row in validate(fixture)}
    if len({row['response_id'] for row in answers}) != len(answers):
        raise ValueError('Response IDs must be unique')
    directory.mkdir(parents=True, exist_ok=False)
    results = []
    for number, row in enumerate(answers):
        case = cases[row['case_id']]
        if case['domain'] != 'software':
            continue
        answer = row['answer']
        code = answer.strip()
        fenced = code.startswith('```') and code.endswith('```')
        if fenced:
            code = '\n'.join(code.splitlines()[1:-1])
        artifact = directory / f'{number:04d}'
        artifact.mkdir()
        result = run_generated(code, case['evaluation']['assertions'], artifact / 'solution.py')
        results.append({'response_id': row['response_id'], 'case_id': row['case_id'],
            'answer_sha256': hashlib.sha256(answer.encode()).hexdigest(),
            'task_sha256': hashlib.sha256(json.dumps(case, sort_keys=True).encode()).hexdigest(),
            'functional_result': result, 'markdown_fenced': fenced,
            'notice': 'Private executable checks only; not proof of correctness on every input.'})
    (directory / 'grades.json').write_text(json.dumps(results, indent=2) + '\n')
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture', type=Path, default=FIXTURE)
    parser.add_argument('--requests', type=Path, help='Export public requests as JSONL; no inference is issued')
    parser.add_argument('--warmup-requests', type=Path, help='Export six separate excluded warmup requests')
    parser.add_argument('--completion-cap', type=int, choices=(128, 256, 512, 1024, 2048, 4096, 8192), default=8192)
    parser.add_argument('--review-answers', type=Path, help='JSONL: response_id, case_id, answer')
    parser.add_argument('--review-output', type=Path)
    parser.add_argument('--grade-software', type=Path, help='Grade answer JSONL in the restricted Python container')
    parser.add_argument('--grade-output', type=Path)
    args = parser.parse_args()
    fixture = json.loads(args.fixture.read_text())
    validate(fixture)
    if args.requests:
        args.requests.write_text(''.join(json.dumps(row, ensure_ascii=False) + '\n'
                                       for row in requests(fixture, args.completion_cap)))
    if args.warmup_requests:
        args.warmup_requests.write_text(''.join(json.dumps(row, ensure_ascii=False) + '\n'
            for row in requests(fixture, args.completion_cap, warmup=True)))
    if args.grade_software:
        if not args.grade_output:
            parser.error('--grade-software requires --grade-output')
        answers = [json.loads(line) for line in args.grade_software.read_text().splitlines() if line.strip()]
        grade_software(fixture, answers, args.grade_output)
    if args.review_answers:
        if not args.review_output:
            parser.error('--review-answers requires --review-output')
        answers = [json.loads(line) for line in args.review_answers.read_text().splitlines() if line.strip()]
        packet, key = blinded_packet(fixture, answers)
        args.review_output.mkdir(parents=True, exist_ok=False)
        for name, rows in (('packet.json', packet), ('private-key.json', key)):
            (args.review_output / name).write_text(json.dumps(rows, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps({'tasks': 60, 'easy': 30, 'hard': 30, 'functional_tasks': 20,
                      'blind_review_tasks': 40, 'issued_inference_requests': 0}))


if __name__ == '__main__':
    main()
