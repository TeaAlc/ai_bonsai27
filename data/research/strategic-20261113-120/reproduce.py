#!/usr/bin/env -S python3 -B
"""Reproduce the frozen November 13 nested cohort tables from retained local runs."""
import sys
sys.dont_write_bytecode = True
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tools'))
from compare_reasoning_runs import load_screen, grader_fingerprint, sha
from reasoning_statistics import paired
META = ROOT / 'data/research/strategic-20261113-120'
old = json.loads((ROOT / 'data/research/strategic-20261112-followup/statistics.json').read_text())
new = json.loads((META / 'statistics.json').read_text())
parent = json.loads((ROOT / 'tests/reasoning-data/stratified60.json').read_text())
old_ids = {row['id'] for row in parent['cases'] if row['split'] == 'dev'}
rows = []
for before, after in zip(old['runs'], new['runs']):
    if before['policy'] != after['policy']:
        raise ValueError('Policy order changed')
    old_dir, new_dir = Path(before['run']), Path(after['run'])
    left, li, ld, lf = load_screen(old_dir)
    right, ri, rd, rf = load_screen(new_dir)
    if not lf or not rf or len(ld) != 60 or len(rd) != 120 or set(ld) != old_ids:
        raise ValueError('Incomplete nested coverage')
    if grader_fingerprint(old_dir) != grader_fingerprint(new_dir):
        raise ValueError('Grading changed')
    if any(li[key] != ri[key] for key in ('image_id','container_id','argv','executable','models')):
        raise ValueError('Runtime changed')
    for case_id in ld:
        if ld[case_id][1] != rd[case_id][1]:
            raise ValueError('Shared task outer request changed')
    cohorts = {}
    for label, selected in [('previous60', ld), ('repeated60', {k:v for k,v in rd.items() if k in old_ids}),
                             ('added60', {k:v for k,v in rd.items() if k not in old_ids}), ('all120', rd)]:
        cohorts[label] = {'tasks':len(selected), 'correct':sum(r['passed'] for r,q in selected.values()),
            'normal':sum(r['normal_completion'] for r,q in selected.values()),
            'completion_tokens':sum(r['completion_tokens'] for r,q in selected.values()),
            'seconds':sum(r['seconds'] for r,q in selected.values())}
    rows.append({'policy':after['policy'], 'cohorts':cohorts,
        'old_run_index_sha256':before['evidence_index_sha256'], 'new_run_index_sha256':after['evidence_index_sha256'],
        'repeated60_paired':paired(ld,{k:v for k,v in rd.items() if k in old_ids})})
result = {'generator_sha256': sha(Path(__file__)), 'notice':'Nested development comparison. Old totals use one frozen matched 60-task cohort, not mixed repeat timings. Added60 consumes former holdout. No population quality guarantee.', 'rows':rows}
(META / 'comparison-60-120.json').write_text(json.dumps(result,indent=2)+'\n')
lines = ['# Expanded 120-task reasoning evaluation','',
'Six unchanged configurations were evaluated on 40 easy, 40 medium and 40 hard',
'original benchmark tasks. Every earlier development task remains included.',
'The additional tasks are the previously frozen holdout60, now consumed as',
'development data. No prompts, answers, grading rules or difficulty labels changed.',
'Each tier contains 12 HumanEval, 12 MATH-500, four GSM8K, eight BBH and four ARC tasks.',
'MATH uses published levels; other difficulty labels use the original structural rubrics.', '',
'## Full suite comparison','',
'Generated tokens include reasoning and visible answers across every attempt, counted once.',
'Time is the sum of measured task generation wall times, including controller overhead and',
'all attempts; excluded warmups, grading and diagnostic retokenization are outside it.',
'The 60-task figures are the entire previous matched first cohort. Larger totals',
'should be compared within suite size; per-task means and nested subsets follow.', '',
'| Configuration | Correct /60 | Generated /60 | Seconds /60 | Correct /120 | Generated /120 | Seconds /120 |',
'|---|---:|---:|---:|---:|---:|---:|']
for row in rows:
    a,b=row['cohorts']['previous60'],row['cohorts']['all120']
    lines.append(f"| {row['policy']} | {a['correct']}/60 | {a['completion_tokens']:,} | {a['seconds']:.2f} | {b['correct']}/120 | {b['completion_tokens']:,} | {b['seconds']:.2f} |")
lines += ['','## Nested task cohorts','',
'The repeated60 and added60 are subsets of the single 120-task run, not separately timed runs.', '',
'| Configuration | Repeated60 correct | Added60 correct | Tokens/task 60 → 120 | Seconds/task 60 → 120 | Normal /120 |',
'|---|---:|---:|---:|---:|---:|']
for row in rows:
    c=row['cohorts'];a,b=c['previous60'],c['all120']
    lines.append(f"| {row['policy']} | {c['repeated60']['correct']}/60 | {c['added60']['correct']}/60 | {a['completion_tokens']/60:.2f} → {b['completion_tokens']/120:.2f} | {a['seconds']/60:.3f} → {b['seconds']/120:.3f} | {b['normal']}/120 |")
lines += ['','## Paired comparison against bounded-delimiter','',
'| Configuration | Generated saved | Time saved | Paired losses | Paired wins |',
'|---|---:|---:|---:|---:|']
for comparison in new['comparisons']:
    if Path(comparison['reference']).name != 'bounded-delimiter':
        continue
    # Preserve the complete exploratory interval/test output in statistics.json.
    lines.append(f"| {Path(comparison['candidate']).name} | {comparison['completion_reduction']:.2%} | {comparison['time_reduction']:.2%} | {len(comparison['paired_losses'])} | {len(comparison['paired_wins'])} |")
lines += ['','## Interpretation','',
'Interval128 matches bounded-delimiter at 115/120 with no paired losses or wins,',
'using 80,386 rather than 83,706 generated tokens (3.97% fewer). Its measured',
'1538.912 task seconds are effectively identical to bounded at 1538.833 seconds.',
'This is a token reduction without an observed total-latency improvement.',
'Exploratory paired 95% bootstrap intervals are 0.25–8.56% for token saving',
'and -4.29–4.50% for time saving. Reused development data and selection prevent',
'confirmatory interpretation; the latency interval includes zero.',
'Against the original baseline, interval128 saves 16.65% generated tokens and',
'16.00% measured task time, with one gained answer and no paired losses.',
'The 50% generation target remains unmet; population quality tolerance is unproven.', '',
'Dense margin12 loses two bounded-correct mathematical answers; interval64 loses',
'one. Their earlier 60-task quality result did not transfer to the additional tasks.',
'For intermediate_algebra/362, dense/64 use 7966 tokens and are wrong, while',
'interval128 uses 3642 and is correct. A premature reasoning transition can',
'spill work into a much longer visible answer; shorter reasoning alone is insufficient.', '',
'Live continuation scores 108/120 despite 120 normal completions. Relative to',
'bounded it has eight paired losses and one win, fixing HumanEval/132 while',
'introducing other errors. Eliminating cap failures is not quality preservation.', '',
'Both bounded and interval128 use 37,673 first-attempt tokens in 120 calls.',
'Those HTTP windows take 715.124 and 749.561 seconds respectively. Their 21',
'retry windows take 823.574 and 789.237 seconds. The slower shared first phase',
'offsets the faster retry phase in this sequential sample. This decomposition',
'does not identify a cause or establish a counterfactual runtime improvement.', '',
'Length-capped tasks remain in scores and costs. Full declared-task coverage',
'and raw-cost replay are checked separately from the stricter normally-completed',
'run audit, which rejects arms containing capped responses. All strict-audit',
'outcomes are retained in `final-audits.json`; no capped task is discarded.', '',
'The separate [synthetic suite](synthetic-reasoning-60.md) provides 60 authored',
'in-sample probes for further stopping/cap-recovery development. It is not',
'included in these original-benchmark scores.', '',
'## Protocol and limits','',
'The same image, container, model, CUDA0, MTP-2 and 32,000-token slot were used.',
'Every arm ran its own 15 excluded family/difficulty warmups; controllers also',
'retained the existing excluded priming request. Runs were sequential, with no',
'concurrent benchmark inference. Medium thinking, seed 4711, temperature zero,',
'prefix caching, controller budget 128 and completion cap 8192 were retained.',
'The shared request deadline is 240 seconds per task. The doubled suite has a',
'2380-second client deadline and 2390-second outer timeout; the old 60-task',
'wrapper is unchanged. All capped or wrong answers remain charged and scored.', '',
'An infrastructure restart killed the initial queue supervisor during baseline',
'warmups. The owned worker continued; a persistent supervisor reattached without',
'restarting or dropping any measured task.', '',
'These are nested, reused development data and exploratory multiple comparisons.',
'120 tasks cannot establish a population quality tolerance of 0.5 percentage points.',
'Sequential timing does not isolate order, thermal or host load effects.',
'Prompt/cache usage, all raw generated costs, per-task and per-attempt timings,',
'native stop/checkpoint counters, paired bootstrap intervals, exact McNemar tests',
'and GPU telemetry remain in the checksum-bound metadata. Nonstreaming TTFT is unknown.', '',
'Full statistics: `data/research/strategic-20261113-120/statistics.json`.',
'Nested comparison: `data/research/strategic-20261113-120/comparison-60-120.json`.',
'Raw evidence: `results/strategic-20261113-120/` (local, ignored).','']
(ROOT / 'docs/research/reasoning-expanded-20261113.md').write_text('\n'.join(lines))
print(json.dumps(result,indent=2))
