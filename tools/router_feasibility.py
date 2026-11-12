#!/usr/bin/env -S python3 -B
"""Hindsight endpoint bound on independent training data, never an inference router."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
from pathlib import Path


def oracle(rows):
    paired = {}
    for row in rows:
        if row['warmup']:
            continue
        arm = row['arm']
        if arm not in ('baseline', 'cheap32'):
            raise ValueError('Unexpected endpoint')
        pair = paired.setdefault(row['id'], {})
        if arm in pair:
            raise ValueError('Duplicate endpoint')
        usage = row['usage']
        if any(type(usage.get(k)) is not int or usage[k] < 0 for k in
               ('prompt_tokens', 'completion_tokens', 'total_tokens')):
            raise ValueError('Unknown endpoint cost')
        if usage['prompt_tokens'] + usage['completion_tokens'] != usage['total_tokens']:
            raise ValueError('Inconsistent endpoint cost')
        pair[arm] = row
    if not paired or any(set(p) != {'baseline', 'cheap32'} for p in paired.values()):
        raise ValueError('Incomplete endpoint pairs')
    selected, baseline_tokens, selected_tokens = [], 0, 0
    for name, pair in paired.items():
        baseline = pair['baseline']
        eligible = [(arm, r) for arm, r in pair.items()
                    if r['normal'] and not r.get('visible_internal_tag', False)
                    and (not baseline['passed'] or r['passed'])]
        if not eligible:
            raise ValueError('No normal quality-preserving endpoint')
        arm, best = min(eligible, key=lambda item: (item[1]['usage']['total_tokens'], item[0]))
        baseline_tokens += baseline['usage']['total_tokens']
        selected_tokens += best['usage']['total_tokens']
        selected.append(dict(id=name, oracle_endpoint=arm,
            baseline_correct=baseline['passed'], cheap_correct=pair['cheap32']['passed'],
            cheap_loses_baseline=baseline['passed'] and not pair['cheap32']['passed'],
            oracle_tokens=best['usage']['total_tokens']))
    reduction = 1-selected_tokens/baseline_tokens if baseline_tokens else None
    return dict(cases=len(selected), baseline_correct=sum(r['baseline_correct'] for r in selected),
        baseline_measured_tokens=baseline_tokens, counterfactual_oracle_tokens=selected_tokens,
        counterfactual_oracle_reduction=reduction, oracle_selection=selected,
        training_endpoint_bound_feasible=reduction is not None and reduction >= .5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--fixtures', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = json.loads((args.run/'report.json').read_text())
    if (report['status'] != 'completed' or report['idle'] is not True
            or report['sources_unchanged'] is not True or report['unknown_usage_artifacts']):
        raise ValueError('Only completed, idle, unchanged, known-cost experiments are eligible')
    fixture = json.loads(args.fixtures.read_text())['cases']
    if not fixture or any(r['partition'] != 'train' for r in fixture):
        raise ValueError('Feasibility selection is restricted to independent training data')
    outcome = oracle(report['rows'])
    if {r['id'] for r in outcome['oracle_selection']} != {r['id'] for r in fixture}:
        raise ValueError('Fixture membership mismatch')
    outcome.update(run=str(args.run), fixtures=str(args.fixtures),
        fixture_sha256=hashlib.sha256(args.fixtures.read_bytes()).hexdigest(),
        actual_all_evaluation_tokens=report['total_issued_tokens'],
        evidence_index_sha256=hashlib.sha256((args.run/'benchmark-index.json').read_bytes()).hexdigest(),
        quality_acceptance=False, deployed_router_measured=False,
        interpretation='The oracle uses observed correctness and costs retrospectively. It is an optimistic endpoint-selection bound, not deployable routing or measured production savings.')
    with args.output.open('x') as stream:
        json.dump(outcome, stream, indent=2)
        stream.write('\n')
    print(json.dumps({k:v for k,v in outcome.items() if k != 'oracle_selection'}, indent=2))


if __name__ == '__main__':
    main()
