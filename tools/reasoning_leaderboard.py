#!/usr/bin/env -S python3 -B
"""Build a descriptive ranking from strictly audited sixty-task runs."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
from pathlib import Path
from compare_reasoning_runs import compare, load_screen
from reasoning_diagnostics import sha


def build(baseline, candidates):
    left, _, measured, full = load_screen(baseline)
    if not full or len(measured) != 60 or left['single_policy'] != 'baseline':
        raise ValueError('Requires a fully costed sixty-task baseline')
    rows = [row for row, _ in measured.values()]
    baseline_total = {'cases': len(rows), 'correct': sum(row['passed'] for row in rows),
                      'normal': sum(row['normal_completion'] for row in rows),
                      'total_tokens': sum(row['total_tokens'] for row in rows),
                      'wall_seconds': sum(row['seconds'] for row in rows)}
    ranked, unranked = [], []
    seen = set()
    configurations = set()
    for path in candidates:
        path = path.resolve()
        if path in seen or path == baseline.resolve():
            raise ValueError('Duplicate candidate or baseline ranked as candidate')
        seen.add(path)
        try:
            result = compare(baseline, path)
            if not result['full_sixty_task_coverage']:
                raise ValueError('Not a fully costed sixty-task comparison')
            report = json.loads((path / 'report.json').read_text())
            reasoning_budget = None if report['single_policy'] in ('official-sampling', 'dry-greedy', 'marker-penalty', 'native-margin', 'native-markers', 'native-combined', 'algorithm-only') else report['budget']
            configuration = (report['single_policy'], reasoning_budget, result['max_tokens'])
            if configuration in configurations:
                raise ValueError('Repeated configuration cannot occupy another rank; use the frozen manifest')
            configurations.add(configuration)
            total = result['totals_on_retained_pairs']['candidate']
            warmups = [row for row in report['rows'] if row['warmup']]
            row = {'policy': report['single_policy'], 'budget': report['budget'],
                   'reasoning_budget': reasoning_budget,
                   'run': str(path), 'index_sha256': result['candidate_index_sha256'],
                   'status': report['status'], **total,
                   'paired_losses': len(result['paired_losses']),
                   'paired_wins': len(result['paired_wins']),
                   'loss_ids': result['paired_losses'], 'win_ids': result['paired_wins'],
                   'token_reduction': result['whole_suite_token_reduction'],
                   'time_reduction': result['whole_suite_time_reduction'],
                   'warmup_count': len(warmups),
                   'excluded_warmup_tokens': sum(item['total_tokens'] for item in warmups),
                   'excluded_warmup_seconds': sum(item['seconds'] for item in warmups)}
            ranked.append(row)
        except (ValueError, OSError, KeyError, TypeError) as error:
            unranked.append({'run': str(path), 'reason': f'{type(error).__name__}: {error}'})
    ranked.sort(key=lambda row: (row['paired_losses'], row['total_tokens'], row['request_seconds']))
    for rank, row in enumerate(ranked, 1):
        row['rank'] = rank
        # Pareto is descriptive aggregate quality, tokens and request time.
        row['pareto'] = not any(
            other['correct'] >= row['correct'] and
            other['total_tokens'] <= row['total_tokens'] and
            other['request_seconds'] <= row['request_seconds'] and
            (other['correct'] > row['correct'] or other['total_tokens'] < row['total_tokens'] or
             other['request_seconds'] < row['request_seconds'])
            for other in [*ranked, dict(baseline_total, request_seconds=baseline_total['wall_seconds'])]
        )
    return {'kind': 'Descriptive development ranking; not an independent quality guarantee',
            'tool_sha256': sha(Path(__file__)),
            'audit_source_sha256': {name: sha(Path(__file__).with_name(name)) for name in (
                'compare_reasoning_runs.py', 'reasoning_diagnostics.py', 'reasoning_policy.py',
                'strategic_reasoning.py', 'reasoning_variants.py', 'reasoning_experiments.py', 'reasoning_profiles.py', 'reasoning_controllers.py',
                'reasoning_continuation.py', 'reasoning_sampling.py', 'reasoning_native.py',
                'reasoning_planning.py', 'reasoning_code_exit.py', 'reasoning_room.py')},
            'baseline_run': str(baseline.resolve()), 'max_tokens': left.get('max_tokens', 4096),
            'baseline_index_sha256': sha(baseline / 'evidence-index.json'),
            'baseline': baseline_total, 'baseline_status': left['status'],
            'ranking_rule': 'Paired losses ascending, all-attempt actual prompt+completion tokens ascending, API/controller seconds ascending',
            'ranked': ranked, 'unranked': unranked,
            'limitations': ['Sixty development tasks cannot establish a 0.5 percentage point population margin.',
                           'Caps remain charged failures; incomplete acceptance can still be fully costed.',
                           'Unknown transport usage excludes full ranking.',
                           'Sequential warmed timing does not isolate temperature, clock or date effects.',
                           'Single seeded stochastic runs are single realizations.']}


def markdown(result):
    base = result['baseline']
    lines = ['# Reasoning development leaderboard', '',
             'Fully costed 60-task screens: 20 easy, 20 medium, 20 hard relative strata and 18 coding tasks.',
             'Actual tokens include every measured prompt/completion attempt. Warmups are excluded.',
             'Ranking: paired losses, then tokens, then API/controller seconds. Baseline is separate.', '',
             '| Rank | Policy / reasoning budget | Correct | Normal | Paired loss / win | Total tokens | Saving | API/controller seconds | Time saving |',
             '| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |',
             f"| — | Baseline /{result['max_tokens']} cap | {base['correct']}/60 | {base['normal']}/60 | — | {base['total_tokens']:,} | — | {base['wall_seconds']:.2f} | — |"]
    for row in result['ranked'][:10]:
        budget = row['reasoning_budget'] if row['reasoning_budget'] is not None else 'none'
        lines.append(f"| {row['rank']} | {row['policy']} /{budget} | {row['correct']}/60 | {row['normal']}/60 | {row['paired_losses']} / {row['paired_wins']} | {row['total_tokens']:,} | {100*row['token_reduction']:.2f}% | {row['request_seconds']:.2f} | {100*row['time_reduction']:.2f}% |")
    lines.extend(['', 'Sixty shared development tasks cannot establish the 0.5-percentage-point quality margin.',
                  'A failed normal-completion contract remains incomplete acceptance even when all costs are known.',
                  'The Pareto flag in JSON uses aggregate correctness, tokens and time; the ranking uses paired losses.',
                  'No production policy is promoted by this ranking.'])
    if len(result['ranked']) < 10:
        lines.extend(['', f"Only {len(result['ranked'])} fully costed candidates qualify; missing ranks are not filled with partial results."])
    if result['unranked']:
        lines.extend(['', 'Unranked runs:', ''])
        for row in result['unranked']:
            lines.append(f"- `{Path(row['run']).name}`: {row['reason']}")
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, action='append', default=[])
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--markdown', type=Path)
    args = parser.parse_args()
    for output in (args.output, args.markdown):
        if output and any(output.resolve().is_relative_to(path.resolve()) for path in [args.baseline, *args.candidate]):
            parser.error('Keep analysis outside immutable raw runs')
    result = build(args.baseline, args.candidate)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    if args.markdown:
        args.markdown.parent.mkdir(parents=True, exist_ok=True)
        args.markdown.write_text(markdown(result))
    print(json.dumps({'ranked': len(result['ranked']), 'unranked': result['unranked']}, indent=2))


if __name__ == '__main__':
    main()
