#!/usr/bin/env -S python3 -B
"""Separate generated cost, native MTP counters and observed client windows."""
import sys
sys.dont_write_bytecode = True
import json
from pathlib import Path

ROOT = Path('/home/codex/develop/bonsai27')
sys.path.insert(0, str(ROOT / 'tests'))
from benchmark_evidence import digest

RAW = ROOT / 'results/synthetic-reasoning-20261113'
OUT = ROOT / 'data/research/synthetic-reasoning-20261113'
POLICIES = ('baseline', 'bounded-delimiter', 'bounded-fallback-margin12-128')

def known_sum(values):
    return sum(values) if all(type(value) in (int, float) for value in values) else None

def aggregate(rows):
    values = {key: known_sum([row[key] for row in rows]) for key in (
        'completion_tokens', 'prompt_tokens', 'cached_prompt_tokens', 'client_seconds',
        'server_prompt_ms', 'server_predicted_ms', 'server_predicted_n',
        'draft_n', 'draft_n_accepted')}
    values['calls'] = len(rows)
    values['missing_counters'] = {key: sum(row[key] is None for row in rows) for key in values
                                   if key not in ('calls', 'missing_counters')}
    for target, numerator, denominator, scale in (
            ('draft_acceptance_fraction', 'draft_n_accepted', 'draft_n', 1),
            ('weighted_prompt_cache_hit_fraction', 'cached_prompt_tokens', 'prompt_tokens', 1),
            ('target_tokens_per_server_predicted_second', 'server_predicted_n', 'server_predicted_ms', 1000)):
        a, b = values[numerator], values[denominator]
        values[target] = scale * a / b if a is not None and b is not None and b > 0 else None
    return values

result = dict(kind='descriptive-timing-and-native-counter-decomposition', policies={},
    limits=('Fixed MTP2 throughout. Draft counters describe auxiliary proposer work and are not added to API completion usage: accepted proposals overlap target output. Whole request wall time already includes their execution. Native timing phases are server counters, not an independently synchronized GPU profile. Client windows include response persistence; residuals are descriptive, not a causal overhead estimate. Unknown counters remain null. No correctness or optimization decision.'))
for policy in POLICIES:
    folder = RAW / policy
    report = json.loads((folder / 'report.json').read_text())
    if report['status'] != 'completed':
        raise ValueError('All reference arms must complete before comparative analysis')
    rows, task_rows = [], []
    for task in report['rows']:
        if task['warmup']:
            continue
        attempts = []
        for number, part in enumerate(sorted((folder / task['artifact']).glob('attempt-*'))):
            response = json.loads((part / 'response.json').read_text())
            timing = response.get('timings', {})
            client = json.loads((part / 'client-timing.json').read_text())
            usage = response['usage']
            row = dict(case_id=task['case_id'], attempt=number,
                completion_tokens=usage['completion_tokens'], prompt_tokens=usage['prompt_tokens'],
                cached_prompt_tokens=usage.get('prompt_tokens_details', {}).get('cached_tokens'),
                client_seconds=client['seconds'], server_prompt_ms=timing.get('prompt_ms'),
                server_predicted_ms=timing.get('predicted_ms'), server_predicted_n=timing.get('predicted_n'),
                draft_n=timing.get('draft_n'), draft_n_accepted=timing.get('draft_n_accepted'))
            rows.append(row)
            attempts.append(row)
        client_seconds = known_sum([row['client_seconds'] for row in attempts])
        task_rows.append(dict(case_id=task['case_id'], task_seconds=task['seconds'],
            client_seconds=client_seconds, task_minus_client_seconds=(
                task['seconds'] - client_seconds if client_seconds is not None else None)))
    result['policies'][policy] = dict(source_index_sha256=digest(folder / 'evidence-index.json'),
        all_attempts=aggregate(rows), first_attempts=aggregate([row for row in rows if row['attempt'] == 0]),
        retry_attempts=aggregate([row for row in rows if row['attempt'] > 0]),
        task_wall_seconds=sum(row['task_seconds'] for row in task_rows),
        task_minus_client_seconds=known_sum([row['task_minus_client_seconds'] for row in task_rows]),
        rows=rows, task_rows=task_rows)
(OUT / 'latency-decomposition.json').write_text(json.dumps(result, indent=2) + '\n')
print('Saved complete-cohort timing, cache and MTP diagnostics; MTP configuration unchanged.')
