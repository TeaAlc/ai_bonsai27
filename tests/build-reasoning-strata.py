#!/usr/bin/env -S python3 -B
"""Build outcome-independent 60-task splits with frozen difficulty provenance."""
import sys
sys.dont_write_bytecode = True
import argparse
import copy
import hashlib
import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = 'bonsai-stratified60-v1-20261111'
MATH_SOURCE = {
    'url': 'https://huggingface.co/datasets/HuggingFaceH4/MATH-500/resolve/6e4ed1a2a79af7d8630a6b768ec859cb5af4d3be/test.jsonl',
    'sha256': '35dc41080a3680858b27fa7e0533d2d547825316fc5dafe5d316f4ccc5a06132'}
TIERS = ('easy', 'medium', 'hard')
QUOTAS = {'humaneval': 6, 'math500': 6, 'gsm8k': 2, 'bbh': 4, 'arc': 2}
# Reviewed from complete published prompts, without reference implementations,
# hidden tests, model outputs, timings, or model token counts. Hard is relative
# to HumanEval, not a claim of competition-level programming difficulty.
EASY_CODE = {2, 4, 5, 7, 8, 11, 12, 14, 15, 16, 22, 23, 27, 28, 29, 30,
             34, 35, 42, 45, 48, 52, 53, 58, 60, 79, 85, 97, 100, 101,
             121, 131, 133, 136, 155, 157, 159, 162}
HARD_CODE = {
    25: 'Repeated prime factorization with multiplicity and ordered output.',
    32: 'Numerical root finding with a convergence and bracketing invariant.',
    39: 'Generate a recurrence and search for the nth prime member.',
    41: 'Derive a general collision count from a physical process.',
    59: 'Reduce a composite number while tracking its largest prime factor.',
    75: 'Determine factorization into exactly three primes with multiplicities.',
    83: 'Derive a digit-count formula with overlapping endpoint constraints.',
    109: 'Recognize a cyclic rotation of a sorted array including the boundary.',
    114: 'Maintain a nonempty minimum-subarray invariant across negative sums.',
    119: 'Check concatenation order and prefix balance for two bracket strings.',
    129: 'Construct a lexicographically minimal grid walk with fixed length.',
    130: 'Resolve an interdependent parity-conditioned recurrence.',
    132: 'Distinguish a nested valid subsequence from merely balanced counts.',
    147: 'Count index-constrained triples satisfying a modular arithmetic rule.',
}


def rank(seed, row):
    return hashlib.sha256((seed + ':' + row['id']).encode()).hexdigest()


def structural_features(family, text):
    if family == 'gsm8k':
        features = {'quantities': len(re.findall(r'\b\d+(?:\.\d+)?\b', text)),
                    'relations': len(re.findall(r'\b(?:each|per|times|twice|half|percent|remaining|left|more|less|after|before|total)\b', text, re.I))}
        score = features['quantities'] + 2 * features['relations']
    elif family == 'bbh':
        features = {'boolean_operators': len(re.findall(r'\b(?:and|or|not)\b', text)),
                    'parentheses': text.count('('),
                    'temporal_relations': len(re.findall(r'\b(?:before|after|ago|later|yesterday|tomorrow|today|week|month|year|anniversary|day|days)\b', text, re.I))}
        # These are family-relative input complexity proxies, not calibrated
        # failure probabilities or official BIG-Bench difficulty annotations.
        score = features['boolean_operators'] + features['parentheses'] + 2 * features['temporal_relations']
    else:
        stem = text.split('\n(')[0]
        features = {'causal_terms': len(re.findall(r'\b(?:why|because|cause|effect|explain|evidence|conclusion|experiment|predict|relationship|result|if|when)\b', stem, re.I)),
                    'clauses': len(re.findall(r'[;,:]|\b(?:and|but|which|that)\b', stem, re.I)),
                    'stem_words': len(stem.split())}
        score = 4 * features['causal_terms'] + features['clauses']
    return score, features


def build(source, excluded, seed=SEED):
    spec = importlib.util.spec_from_file_location('legacy_builder', ROOT / 'tests/build-reasoning-cases.py')
    legacy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(legacy)
    families = legacy.load_families(source)
    math_path = source / 'math-test.jsonl'
    if hashlib.sha256(math_path.read_bytes()).hexdigest() != MATH_SOURCE['sha256']:
        raise ValueError('Pinned MATH-500 checksum mismatch')
    families['math500'] = []
    for line in math_path.read_text().splitlines():
        row = json.loads(line)
        # Published answer format is an eligibility constraint, never a model
        # outcome filter. No reference solution is used for difficulty ranking.
        if re.fullmatch(r'-?[0-9]+', row['answer'].strip()):
            families['math500'].append({'id': 'math500/' + row['unique_id'], 'prompt': row['problem'],
                'answer': row['answer'].strip(), 'published_level': row['level'], 'subject': row['subject']})
    pools = {tier: {family: [] for family in QUOTAS} for tier in TIERS}
    for family, rows in families.items():
        if family in ('humaneval', 'math500'):
            for row in rows:
                if family == 'humaneval':
                    number = int(row['id'].split('/')[1])
                    tier = 'easy' if number in EASY_CODE else 'hard' if number in HARD_CODE else 'medium'
                    reason = ('Direct transformation or aggregation with a small local contract.' if tier == 'easy' else
                              HARD_CODE[number] if tier == 'hard' else 'Multiple conditions, parsing, ordered state, or composed transformations.')
                    method = 'structural_rubric'
                else:
                    level = row['published_level']
                    tier = 'easy' if level <= 2 else 'medium' if level == 3 else 'hard'
                    reason, method = f'Published MATH difficulty level {level}.', 'published_level'
                row.update(difficulty=tier, difficulty_reason=reason, difficulty_method=method)
                pools[tier][family].append(row)
        else:
            for row in rows:
                score, features = structural_features(family, row['prompt'])
                row.update(difficulty_features=features, structural_score=score)
            # Family-relative thirds use only input features. Hash breaks ties;
            # especially ARC/GSM tiers are proxies, not validated difficulty.
            rows.sort(key=lambda row: (row['structural_score'], rank(seed, row)))
            for i, row in enumerate(rows):
                tier = TIERS[min(2, 3 * i // len(rows))]
                row.update(difficulty=tier, difficulty_method='structural_rubric',
                           difficulty_reason=f'{family} input-feature complexity third: {tier}; score={row["structural_score"]}.')
                pools[tier][family].append(row)
    selected = {split: {tier: [] for tier in TIERS} for split in ('warmup', 'dev', 'holdout')}
    excluded = set(excluded)
    for tier in TIERS:
        for family, quota in QUOTAS.items():
            pool = sorted((row for row in pools[tier][family] if row['id'] not in excluded), key=lambda row: rank(seed, row))
            if len(pool) < 1 + 2 * quota:
                raise ValueError(f'Insufficient eligible tasks: {tier}/{family}')
            warmup = pool.pop(0)
            selected['warmup'][tier].append(warmup)
            if family == 'math500' and tier != 'medium':
                levels = (1, 2) if tier == 'easy' else (4, 5)
                for level in levels:
                    subset = [row for row in pool if row['published_level'] == level]
                    if len(subset) < 6:
                        raise ValueError('Insufficient balanced MATH levels')
                    selected['dev'][tier].extend(subset[:3])
                    selected['holdout'][tier].extend(subset[3:6])
            else:
                selected['dev'][tier].extend(pool[:quota])
                selected['holdout'][tier].extend(pool[quota:2 * quota])
    cases = []
    for split, groups in selected.items():
        # Interleave tiers so a deadline does not always censor hard tasks last.
        for i in range(len(groups['easy'])):
            for tier in TIERS:
                row = copy.deepcopy(groups[tier][i])
                row.update(split=split, family=next(f for f in QUOTAS if row in pools[tier][f]))
                if row['family'] == 'humaneval':
                    row['prompt'] = 'Complete this Python function. Return the complete implementation in one Python code block.\n\n' + row['prompt']
                elif row['family'] == 'math500':
                    row['prompt'] += '\nPut only the final answer as a plain integer on the last line.'
                else:
                    row['prompt'] += '\nPut only the final answer (number, choice label, or True/False) on the last line.'
                cases.append(row)
    sources = json.loads((ROOT / 'tests/reasoning-data/sources.json').read_text())
    sources['math-test.jsonl'] = MATH_SOURCE
    return {'schema_version': 2, 'seed': seed, 'selection': 'Frozen input-only family-relative tiers; SHA256(seed:id) within tier/family, excluded warmup then disjoint dev/holdout; MATH level-balanced.',
            'difficulty_caveat': 'Tiers are relative within each family. MATH uses published levels; other tiers are structural rubrics, not calibrated model difficulty or competition-level coding.',
            'math_subset': 'Only published answer fields matching -?[0-9]+; not the full MATH-500 benchmark.',
            'quotas_per_tier': QUOTAS, 'excluded_ids': sorted(excluded), 'sources': sources, 'cases': cases}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source_directory', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / 'tests/reasoning-data/stratified60.json')
    parser.add_argument('--exclude-fixtures', type=Path, action='append', required=True)
    parser.add_argument('--seed', default=SEED)
    args = parser.parse_args()
    excluded = {row['id'] for path in args.exclude_fixtures for row in json.loads(path.read_text())['cases']}
    data = build(args.source_directory, excluded, args.seed)
    args.output.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
