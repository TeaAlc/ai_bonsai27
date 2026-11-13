"""Prepare complete candidate review, reusing only exact frozen prose grades."""
import sys
sys.dont_write_bytecode = True
import argparse
import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tests'))
from synthetic_reasoning_suite import blinded_packet
from synthetic_reasoning_benchmark import audit


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    fixture_path = ROOT / 'tests/reasoning-data/synthetic60.json'
    fixture = json.loads(fixture_path.read_text())
    source_folders = [ROOT / 'results/synthetic-reasoning-20261113/offline-review',
                      ROOT / 'results/ada-reasoning-sm89-20261113/offline-review']
    known, sources = {}, {}
    for folder in source_folders:
        freeze_path = folder / 'consensus-freeze.json'
        consensus_path = folder / 'consensus-before-unblinding.json'
        packet_path = folder / 'packet.json'
        freeze = json.loads(freeze_path.read_text())
        if checksum(consensus_path) != freeze['consensus_sha256']:
            raise ValueError('Changed previously frozen consensus')
        packet = {row['review_id']: row for row in json.loads(packet_path.read_text())}
        for grade in json.loads(consensus_path.read_text()):
            item = packet[grade['review_id']]
            signature = (item['task_sha256'], item['answer_sha256'])
            if signature != (grade['task_sha256'], grade['answer_sha256']):
                raise ValueError('Changed frozen review identity')
            if hashlib.sha256(item['answer'].encode()).hexdigest() != signature[1]:
                raise ValueError('Changed previously reviewed answer')
            if signature in known:
                old = known[signature]['grade']
                if any(old[key] != grade[key] for key in
                       ('criterion_scores', 'critical_errors', 'solved')):
                    raise ValueError('Conflicting frozen grades; do not choose favorable one')
            known[signature] = {'grade': grade, 'consensus': str(consensus_path.relative_to(ROOT)),
                                'consensus_sha256': checksum(consensus_path)}
        for path in (freeze_path, consensus_path, packet_path):
            sources[str(path.relative_to(ROOT))] = checksum(path)
    folder = args.candidate.resolve()
    audit_result = audit(folder)
    report_path = folder / 'report.json'
    report = json.loads(report_path.read_text())
    measured = [row for row in report['rows'] if not row['warmup']]
    cases = {case['id'] for case in fixture['cases']}
    if (report['status'] != 'completed' or not report.get('server_idle_after_run') or
            len(measured) != 60 or {row['case_id'] for row in measured} != cases):
        raise ValueError('Requires complete60 and retained idle evidence; no partial grading')
    if report['policy'] != 'bounded-punctuation-grace':
        raise ValueError('Wrong candidate policy')
    if checksum(folder / 'fixtures.json') != checksum(fixture_path):
        # Snapshot JSON serialization may differ; compare the full parsed object.
        if json.loads((folder / 'fixtures.json').read_text()) != fixture:
            raise ValueError('Changed fixture')
    answers = []
    for row in measured:
        response = json.loads((folder / row['artifact'] / 'response.json').read_text())
        answer = response['choices'][0]['message'].get('content') or ''
        answers.append({'response_id': report['policy'] + ':' + row['case_id'],
                        'case_id': row['case_id'], 'answer': answer})
    packet, key = blinded_packet(fixture, answers)
    new, reused = [], []
    for item in packet:
        signature = (item['task_sha256'], item['answer_sha256'])
        if signature not in known:
            new.append(item)
            continue
        previous = known[signature]
        grade = copy.deepcopy(previous['grade'])
        grade['review_id'] = item['review_id']
        reused.append({'grade': grade, 'source_consensus': previous['consensus'],
                       'source_sha256': previous['consensus_sha256']})
    sources[str(report_path.relative_to(ROOT))] = checksum(report_path)
    sources[str((folder / 'evidence-index.json').relative_to(ROOT))] = checksum(folder / 'evidence-index.json')
    sources[str(fixture_path.relative_to(ROOT))] = checksum(fixture_path)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    (output / 'answers.jsonl').write_text(''.join(json.dumps(row, ensure_ascii=False) + '\n' for row in answers))
    for name, value in [('packet.json', new), ('all-prose-packet.json', packet),
                        ('private-key.json', key), ('frozen-reused-grades.json', reused),
                        ('sources.json', sources)]:
        write(output / name, value)
    for offset in range(0, len(new), 8):
        write(output / f'batch-{offset // 8 + 1:02d}.json', new[offset:offset + 8])
    summary = {'all_answers': 60, 'software_pending': 20, 'prose_answers': len(packet),
               'execution_audit': audit_result,
               'new_prose_review_units': len(new), 'exact_frozen_prose_reuses': len(reused),
               'quality': None, 'notice': 'No new grade assigned. Reviewers have prior operational context; not fully blind. No private source mapping used for new prose grades.'}
    write(output / 'preparation.json', summary)
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
