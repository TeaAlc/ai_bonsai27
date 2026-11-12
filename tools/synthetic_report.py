#!/usr/bin/env -S python3 -B
"""Record completed or partial independent feasibility screens without reranking 60 tasks."""
import sys
sys.dont_write_bytecode = True
import argparse
import datetime
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def summarize(directory):
    report = json.loads((directory / 'report.json').read_text())
    plan = json.loads((directory / 'plan.json').read_text())
    rows = [row for row in report['rows'] if not row['warmup']]
    ids = {case['id'] for case in plan['cases']}
    baseline = {row['id']: row for row in rows if row['arm'] == 'baseline'}
    summaries = {}
    for arm, _ in plan['arms']:
        group = [row for row in rows if row['arm'] == arm]
        counts = [row['usage']['total_tokens'] for row in group]
        total = sum(counts)
        losses = [row['id'] for row in group if row['id'] in baseline and baseline[row['id']]['passed'] and not row['passed']]
        wins = [row['id'] for row in group if row['id'] in baseline and not baseline[row['id']]['passed'] and row['passed']]
        summaries[arm] = dict(cases=len(group), correct=sum(row['passed'] for row in group),
            normal=sum(row['normal'] for row in group), total_tokens=total,
            seconds=sum(row['seconds'] for row in group), paired_losses=losses, paired_wins=wins,
            visible_internal_tags=sum(row['visible_internal_tag'] for row in group),
            complete=len(group)==len(ids) and {row['id'] for row in group}==ids)
    base = summaries['baseline']
    for arm, result in summaries.items():
        complete = report['status']=='completed' and report.get('sources_unchanged') is True and report.get('idle') is True and result['complete'] and base['complete'] and report.get('total_issued_tokens') is not None
        saving = 1-result['total_tokens']/base['total_tokens'] if complete and base['total_tokens'] else None
        result['token_reduction'] = saving
        minimum = 0.5 if plan['experiment'] in ('python-terminal', 'text-compute') else 0.2
        runtime_ok = (result['seconds'] < base['seconds'] if plan['experiment'] in ('compact-style', 'python-terminal', 'text-compute', 'rank-entropy', 'skills') else True)
        result['eligible_for_next_gate'] = bool(arm!='baseline' and complete and saving>=minimum and runtime_ok and not result['paired_losses'] and result['normal']==len(ids) and not result['visible_internal_tags'])
    eligible = [arm for arm, result in summaries.items() if result['eligible_for_next_gate']]
    selected = min(eligible, key=lambda arm:summaries[arm]['total_tokens']) if eligible else None
    index = directory / 'benchmark-index.json'
    return dict(recorded_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        experiment=plan['experiment'], run=str(directory.relative_to(ROOT)),
        status=report['status'], error=report.get('error'), arms=summaries,
        total_issued_tokens=report.get('total_issued_tokens'),
        known_issued_tokens_lower_bound=report.get('known_issued_tokens_lower_bound'),
        unknown_usage_artifacts=report.get('unknown_usage_artifacts'),
        elapsed_seconds=report.get('elapsed_seconds'), selected_for_next_gate=selected,
        evidence_index_sha256=hashlib.sha256(index.read_bytes()).hexdigest(),
        quality_acceptance=False, interpretation='Independent synthetic feasibility only. This cannot establish 0.5 percentage-point noninferiority or full-benchmark performance.')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run',type=Path)
    parser.add_argument('slug')
    args=parser.parse_args()
    result=summarize(args.run.resolve())
    output=ROOT/'data/research/strategic-20261112'/f'{args.slug}-measurement.json'
    with output.open('x') as file:json.dump(result,file,indent=2);file.write('\n')
    with (ROOT/'RESEARCH.md').open('a') as file:
        file.write(f"\n### Independent {result['experiment']} screen: {result['status']}\n\n")
        for arm, row in result['arms'].items():
            saving='unknown' if row['token_reduction'] is None else f"{100*row['token_reduction']:.4f}%"
            file.write(f"- {arm}: {row['correct']}/{row['cases']} correct, {row['normal']} normal; {row['total_tokens']} measured prompt+completion tokens, {row['seconds']:.3f} seconds; reduction {saving}; baseline-correct losses {row['paired_losses']}; wins {row['paired_wins']}.\n")
        file.write(f"\nAll issued calls including excluded warmups: {result['total_issued_tokens']} tokens; unknown artifacts {result['unknown_usage_artifacts']}. Selected for the next independent/development gate: {result['selected_for_next_gate']}. See `{output.name}`. {result['interpretation']}\n")
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
