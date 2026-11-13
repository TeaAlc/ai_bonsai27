"""Validate complete blind reviews against a frozen packet, without source keys."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('packet', type=Path)
parser.add_argument('grades', type=Path)
args = parser.parse_args()
packet = json.loads(args.packet.read_text())
grades = json.loads(args.grades.read_text())
if not isinstance(grades, list) or len(grades) != len(packet):
    raise ValueError('Review must cover every supplied item exactly once')
expected = {row['review_id']: row for row in packet}
seen = set()
for grade in grades:
    name = grade['review_id']
    if name in seen or name not in expected:
        raise ValueError('Duplicate or unexpected review item')
    seen.add(name)
    row = expected[name]
    if grade['answer_sha256'] != row['answer_sha256'] or grade['task_sha256'] != row['task_sha256']:
        raise ValueError('Review refers to different task or answer')
    scores = grade['criterion_scores']
    if (not isinstance(scores, list) or len(scores) != len(row['rubric']['criteria']) or
            any(type(score) is not int or score not in (0, 1, 2) for score in scores)):
        raise ValueError('Missing or invalid substantive criteria')
    errors = grade['critical_errors']
    if not isinstance(errors, list) or any(not isinstance(e, str) or not e.strip() for e in errors):
        raise ValueError('Invalid critical errors')
    if type(grade['solved']) is not bool or not isinstance(grade['notes'], str) or not grade['notes'].strip():
        raise ValueError('Missing substantive judgment or rationale')
if seen != set(expected):
    raise ValueError('Incomplete review coverage')
print(json.dumps({'status': 'validated', 'review_items': len(grades),
                  'packet_sha256': hashlib.sha256(args.packet.read_bytes()).hexdigest(),
                  'grades_sha256': hashlib.sha256(args.grades.read_bytes()).hexdigest(),
                  'notice': 'Schema and checksum validation only; not a substantive quality audit.'}))
