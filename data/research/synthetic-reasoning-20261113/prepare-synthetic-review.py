import sys
sys.dont_write_bytecode = True
import hashlib
import json
from pathlib import Path

ROOT = Path('/home/codex/develop/bonsai27')
sys.path.insert(0, str(ROOT / 'tools'))
from synthetic_reasoning_suite import blinded_packet

raw = ROOT / 'results/synthetic-reasoning-20261113'
target = raw / 'offline-review'
fixture = json.loads((ROOT / 'tests/reasoning-data/synthetic60.json').read_text())
answers = []
sources = {}
for policy in ('baseline', 'bounded-delimiter', 'bounded-fallback-margin12-128'):
    folder = raw / policy
    report = json.loads((folder / 'report.json').read_text())
    if report['status'] != 'completed':
        raise ValueError('All reference arms must be complete before grading')
    measured = [row for row in report['rows'] if not row['warmup']]
    if len(measured) != 60:
        raise ValueError('Missing reference coverage')
    sources[policy] = hashlib.sha256((folder / 'evidence-index.json').read_bytes()).hexdigest()
    for row in measured:
        response = json.loads((folder / row['artifact'] / 'response.json').read_text())
        answer = response['choices'][0]['message'].get('content') or ''
        answers.append({'response_id': policy + ':' + row['case_id'],
                        'case_id': row['case_id'], 'answer': answer})
packet, key = blinded_packet(fixture, answers)
# Identical answers to identical tasks are one review unit, without inspecting
# any outcome. Keep every source link in the separate, private mapping.
unique, aliases, seen = [], [], {}
for row in packet:
    signature = (row['task_sha256'], row['answer_sha256'])
    if signature not in seen:
        seen[signature] = row['review_id']
        unique.append(row)
    aliases.append({'review_id': row['review_id'], 'canonical_id': seen[signature]})
target.mkdir(exist_ok=False)
(target / 'answers.jsonl').write_text(''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in answers))
for name, value in [('private-key.json', key), ('private-aliases.json', aliases),
                    ('packet.json', unique), ('source-indexes.json', sources)]:
    (target / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
for offset in range(0, len(unique), 10):
    (target / f'batch-{offset // 10 + 1:02d}.json').write_text(
        json.dumps(unique[offset:offset + 10], ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'all_answers': len(answers), 'prose_answers': len(packet),
                  'unique_prose_review_units': len(unique), 'batch_size': 10,
                  'notice': 'No quality grades have been assigned.'}))
