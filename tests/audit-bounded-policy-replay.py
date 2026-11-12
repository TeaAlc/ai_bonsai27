#!/usr/bin/env -S python3 -B
"""Replay saved bounded policy decisions without inference or regrading."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from reasoning_controllers import run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_directory', type=Path)
    args = parser.parse_args()
    root = args.run_directory.resolve()
    read = lambda path: json.loads(path.read_text())
    report = read(root/'report.json')
    if report['status'] != 'completed' or report['unknown_cost_artifacts']:
        raise ValueError('Only completed known-cost evidence can be replayed')
    calls = 0
    for row in report['rows']:
        case = root/row['artifact']
        request = read(case/'request.json')
        request.pop('id_slot', None)
        pending = iter(sorted(case.glob('attempt-*/request.json')))
        def call(body):
            nonlocal calls
            body.setdefault('id_slot', 0)
            path = next(pending)
            if body != read(path):
                raise ValueError(f'Policy request differs: {path}')
            calls += 1
            return read(path.with_name('response.json'))
        rebuilt = run(request, 'bounded-delimiter', call, 128)
        if next(pending, None) is not None or rebuilt != read(case/'response.json'):
            raise ValueError(f'Policy aggregate or call count differs: {case}')
    print(json.dumps(dict(run=str(root.relative_to(ROOT)), rows=len(report['rows']),
        measured_cases=report['totals']['cases'], issued_calls_replayed=calls,
        exact_requests_and_aggregate=True, inference_calls=0, grades_changed=False,
        evidence_index_sha256=hashlib.sha256((root/'evidence-index.json').read_bytes()).hexdigest()), indent=2))


if __name__ == '__main__':
    main()
