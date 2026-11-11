#!/usr/bin/env -S python3 -B
"""Recreate the small, outcome-independent benchmark selection from pinned files."""
import sys
sys.dont_write_bytecode = True
import argparse
import gzip
import hashlib
import json
import zipfile
from pathlib import Path

SEED = 'bonsai-reasoning-v1-20261111'
SOURCES = {
    'gsm-test.jsonl': 'https://raw.githubusercontent.com/openai/grade-school-math/3101c7d5072418e28b9008a6636bde82a006892c/grade_school_math/data/test.jsonl',
    'bbh-boolean_expressions.json': 'https://raw.githubusercontent.com/suzgunmirac/BIG-Bench-Hard/9ee07bd481feebf959a6b59d61ea57bdcf30964d/bbh/boolean_expressions.json',
    'bbh-date_understanding.json': 'https://raw.githubusercontent.com/suzgunmirac/BIG-Bench-Hard/9ee07bd481feebf959a6b59d61ea57bdcf30964d/bbh/date_understanding.json',
    'humaneval.jsonl.gz': 'https://raw.githubusercontent.com/openai/human-eval/b9453e8f1865df0a0057a1383767caa400acfbcf/data/HumanEval.jsonl.gz',
    'arc.zip': 'https://ai2-public-datasets.s3.amazonaws.com/arc/ARC-V1-Feb2018.zip',
}


def load_families(source):
    manifest = json.loads((Path(__file__).parent / 'reasoning-data/sources.json').read_text())
    for name, url in SOURCES.items():
        actual = hashlib.sha256((source / name).read_bytes()).hexdigest()
        if manifest[name] != {'url': url, 'sha256': actual}:
            raise ValueError('Pinned source checksum mismatch: ' + name)
    families = {name: [] for name in ('gsm8k', 'bbh', 'arc', 'humaneval')}
    for i, line in enumerate((source / 'gsm-test.jsonl').read_text().splitlines()):
        row = json.loads(line)
        families['gsm8k'].append({'id': f'gsm8k/test/{i}', 'prompt': row['question'],
                                 'answer': row['answer'].split('#### ')[-1].strip()})
    for task in ('boolean_expressions', 'date_understanding'):
        for i, row in enumerate(json.loads((source / f'bbh-{task}.json').read_text())['examples']):
            families['bbh'].append({'id': f'bbh/{task}/{i}', 'prompt': row['input'], 'answer': row['target']})
    with zipfile.ZipFile(source / 'arc.zip') as archive:
        raw = archive.read('ARC-V1-Feb2018-2/ARC-Challenge/ARC-Challenge-Test.jsonl')
    for line in raw.splitlines():
        row = json.loads(line)
        choices = '\n'.join(f"({x['label']}) {x['text']}" for x in row['question']['choices'])
        families['arc'].append({'id': 'arc/' + row['id'], 'prompt': row['question']['stem'] + '\n' + choices,
                                'answer': row['answerKey']})
    for line in gzip.decompress((source / 'humaneval.jsonl.gz').read_bytes()).splitlines():
        row = json.loads(line)
        families['humaneval'].append({'id': row['task_id'], 'prompt': row['prompt'],
                                     'tests': row['test'], 'entry_point': row['entry_point']})
    return families


def build(source, seed=SEED, excluded=None, holdout_only=False):
    families = load_families(source)
    cases = []
    excluded = set(excluded or ())
    for family, rows in families.items():
        rows = [row for row in rows if row['id'] not in excluded]
        rows.sort(key=lambda row: hashlib.sha256((seed + ':' + row['id']).encode()).hexdigest())
        for i, row in enumerate(rows[:6 if holdout_only else 11]):
            row.update(family=family, split='warmup' if i == 0 else 'holdout' if holdout_only else 'dev' if i <= 5 else 'holdout')
            if family == 'humaneval':
                row['prompt'] = 'Complete this Python function. Return the complete implementation in one Python code block.\n\n' + row['prompt']
            else:
                row['prompt'] += '\nPut only the final answer (number, choice label, or True/False) on the last line.'
            cases.append(row)
    result = {'schema_version': 1, 'seed': seed, 'selection': f'SHA256(seed:id), first {6 if holdout_only else 11} per family; no outcome filtering',
            'sources': {name: {'url': url, 'sha256': hashlib.sha256((source / name).read_bytes()).hexdigest()}
                        for name, url in SOURCES.items()}, 'cases': cases}
    if excluded:
        result['excluded_ids'] = sorted(excluded)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source_directory', type=Path)
    parser.add_argument('--output', type=Path, default=Path(__file__).parent / 'reasoning-data/cases.json')
    parser.add_argument('--seed', default=SEED)
    parser.add_argument('--exclude-fixtures', type=Path)
    parser.add_argument('--holdout-only', action='store_true')
    args = parser.parse_args()
    excluded = [case['id'] for case in json.loads(args.exclude_fixtures.read_text())['cases']] if args.exclude_fixtures else None
    args.output.write_text(json.dumps(build(args.source_directory, args.seed, excluded, args.holdout_only), indent=2, ensure_ascii=False) + '\n')
