"""A fixed sent80-description reconstruction; no geometry or stopping decisions."""
import sys
sys.dont_write_bytecode = True
import collections
import hashlib
import json
import re
from pathlib import Path

ROOT = Path('/home/codex/develop/bonsai27')
RAW = ROOT / 'results/synthetic-reasoning-20261113'
OUT = ROOT / 'data/research/synthetic-reasoning-20261113'
PLAN = OUT / 'globe-segment-shadow-plan.json'
plan = json.loads(PLAN.read_text())
assert plan['segmenter']['minimum_codepoints'] == 80
boundary = re.compile(plan['segmenter']['boundary_regex'])

def ends(text):
    """Emit only accumulated fragments ending at a known sentence/line break."""
    result = []
    last = 0
    for match in boundary.finditer(text):
        if match.end() - last >= 80:
            result.append(match.end())
            last = match.end()
    return result

# Boundary checks do not use model traces or quality outcomes.
assert ends('x' * 79 + '.') == []
assert ends('x' * 79 + '. ') == [80]
assert ends('x' * 79 + '\n') == [80]
assert ends('x' * 100) == []
assert ends(('x' * 39 + '. ') * 2) == [81]
assert ends(('ä' * 79 + '\n') * 10) == [80 * n for n in range(1, 11)]

policies = ('baseline', 'bounded-delimiter', 'bounded-fallback-margin12-128')
rows = []
indexes = {}
for policy in policies:
    folder = RAW / policy
    report = json.loads((folder / 'report.json').read_text())
    measured = [r for r in report['rows'] if not r['warmup']]
    if report['status'] != 'completed' or len(measured) != 60:
        raise ValueError('Wait for all complete reference arms')
    indexes[policy] = hashlib.sha256((folder / 'evidence-index.json').read_bytes()).hexdigest()
    for row in measured:
        for attempt in sorted((folder / row['artifact']).glob('attempt-*')):
            raw = json.loads((attempt / 'response.json').read_text())
            choice = raw['choices'][0]
            text = choice['message'].get('reasoning_content') or ''
            offsets = ends(text)
            remaining = len(text) - offsets[9] if len(offsets) >= 10 else 0
            rows.append({'policy': policy, 'case_id': row['case_id'],
                         'attempt': attempt.name, 'finish_reason': choice['finish_reason'],
                         'reasoning_codepoints': len(text), 'completed_segments': len(offsets),
                         'earliest_possible_trigger_offset': offsets[9] if len(offsets) >= 10 else None,
                         'remaining_codepoints': remaining,
                         'remaining_fraction': remaining / len(text) if text else 0})

def summarize(items):
    total = sum(r['reasoning_codepoints'] for r in items)
    rest = sum(r['remaining_codepoints'] for r in items)
    return {'attempts': len(items), 'attempts_at_least_ten_segments': sum(r['completed_segments'] >= 10 for r in items),
            'reasoning_codepoints': total, 'optimistic_remaining_codepoints': rest,
            'optimistic_remaining_fraction_all_attempts': rest / total if total else None}

result = {'kind': plan['kind'], 'plan': plan,
          'plan_sha256': hashlib.sha256(PLAN.read_bytes()).hexdigest(),
          'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
          'source_indexes': indexes,
          'policies': {p: summarize([r for r in rows if r['policy'] == p]) for p in policies},
          'finish_categories': {p: {f: summarize([r for r in rows if r['policy'] == p and r['finish_reason'] == f]) for f in ('stop', 'length')} for p in policies},
          'rows': rows,
          'quality': None,
          'generated_token_savings': None,
          'notice': plan['limitations']}
(OUT / 'globe-segment-shadow.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result['policies'], indent=2))
