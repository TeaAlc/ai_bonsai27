import sys
sys.dont_write_bytecode = True
import datetime
import hashlib
import json
import random
from pathlib import Path

ROOT = Path('/home/codex/develop/bonsai27')
RAW = ROOT / 'results/synthetic-reasoning-20261113'
OUT = ROOT / 'data/research/synthetic-reasoning-20261113'
POLICIES = ('baseline', 'bounded-delimiter', 'bounded-fallback-margin12-128')
fixture = json.loads((ROOT / 'tests/reasoning-data/synthetic60.json').read_text())
cells = [[row['id'] for row in fixture['cases']
          if row['difficulty'] == difficulty and row['domain'] == domain]
         for difficulty in ('easy', 'hard')
         for domain in ('proof', 'software', 'philosophy')]
expected = {case for cell in cells for case in cell}
reports, indexes = {}, {}
for policy in POLICIES:
    report_path = RAW / policy / 'report.json'
    report = json.loads(report_path.read_text())
    if report['status'] != 'completed':
        raise ValueError('All reference arms must finish before analysis')
    rows = [row for row in report['rows'] if not row['warmup']]
    mapped = {row['case_id']: row for row in rows}
    if len(rows) != 60 or set(mapped) != expected:
        raise ValueError('Incomplete paired coverage')
    if any(type(row['completion_tokens']) is not int for row in rows):
        raise ValueError('Unknown generated-token cost')
    reports[policy] = mapped
    indexes[policy] = hashlib.sha256((RAW / policy / 'evidence-index.json').read_bytes()).hexdigest()


def quantile(values, fraction):
    ordered = sorted(values)
    offset = (len(ordered) - 1) * fraction
    lo = int(offset)
    hi = min(lo + 1, len(ordered) - 1)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (offset - lo)


comparisons = []
for reference, candidate in (('baseline', 'bounded-delimiter'),
                             ('baseline', 'bounded-fallback-margin12-128'),
                             ('bounded-delimiter', 'bounded-fallback-margin12-128')):
    left, right = reports[reference], reports[candidate]
    measurements = {}
    rng = random.Random(4711)
    samples = [[rng.choice(cell) for cell in cells for _ in cell] for _ in range(5000)]
    for key in ('completion_tokens', 'seconds'):
        reference_total = sum(row[key] for row in left.values())
        candidate_total = sum(row[key] for row in right.values())
        ratios = [1 - sum(right[case][key] for case in sample) /
                  sum(left[case][key] for case in sample) for sample in samples]
        measurements[key] = {
            'reference_total': reference_total, 'candidate_total': candidate_total,
            'relative_reduction': 1 - candidate_total / reference_total,
            'descriptive_paired_bootstrap_95_percentile_interval': [
                quantile(ratios, .025), quantile(ratios, .975)],
            'tasks_lower': sum(right[case][key] < left[case][key] for case in expected),
            'tasks_equal': sum(right[case][key] == left[case][key] for case in expected),
            'tasks_higher': sum(right[case][key] > left[case][key] for case in expected)}
    comparisons.append({'reference': reference, 'candidate': candidate, 'metrics': measurements,
                        'paired_quality_losses': None, 'paired_quality_wins': None})
result = {
    'kind': 'synthetic-development-descriptive-paired-statistics',
    'created_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'source_indexes': indexes,
    'bootstrap': {'replicates': 5000, 'seed': 4711,
                  'unit': 'paired task, resampled within each of six fixed difficulty/domain cells',
                  'method': 'percentile interval for ratio of summed costs'},
    'timing_boundary': 'Timer starts after outer request persistence and ends immediately after controller return. Includes all attempted HTTP calls, retry idle checks and per-attempt persistence inside the call. Excludes later aggregate response/report writes, between-task bookkeeping, warmups, startup and offline grading. This is not total suite elapsed time.',
    'limitations': 'Post-hoc descriptive intervals on a designed synthetic development fixture. Sequential order, thermal drift and ancillary work are not resampled; intervals do not establish causality, generalization, or simultaneous coverage across comparisons. No quality acceptance without independent substantive grading and reverse-order confirmation.',
    'quality': None,
    'zero_paired_losses_one_sided_95_upper_bound_if_observed': 1 - .05 ** (1 / 60),
    'zero_loss_bound_notice': 'Hypothetical exact binomial upper bound on additional paired-loss probability for 60 IID tasks, not a measured loss count or a bound on net accuracy change. Synthetic tasks are not an IID deployment sample.',
    'comparisons': comparisons}
(OUT / 'paired-execution-statistics.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps({'comparisons': len(comparisons), 'quality': None,
                  'notice': 'Descriptive complete-cohort costs only; no promotion decision.'}))
