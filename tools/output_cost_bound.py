#!/usr/bin/env -S python3 -B
"""Grade-free output-only reachability bound from checksum-bound accepted tokens."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def summarize(directory):
    index_path = directory / 'evidence-index.json'
    files = json.loads(index_path.read_text())['files']
    for name, expected in files.items():
        path = (directory / name).resolve()
        if not path.is_relative_to(directory.resolve()) or sha(path) != expected:
            raise ValueError('Evidence checksum mismatch: ' + name)
    if 'report.json' not in files:
        raise ValueError('Unbound report')
    report = json.loads((directory / 'report.json').read_text())
    rows = []
    for row in report['rows']:
        if row['warmup']:
            continue
        relative = row['artifact'] + '/response.json'
        if relative not in files:
            raise ValueError('Unbound response')
        response = json.loads((directory / relative).read_text())
        choice = response['choices'][0]
        entries = choice['logprobs']['content']
        usage = response['usage']
        if (len(entries) != usage['completion_tokens'] or
                usage['prompt_tokens'] + len(entries) != usage['total_tokens']):
            raise ValueError('Incomplete accepted-token coverage')
        ends = [i for i, token in enumerate(entries) if token['id'] == 248069]
        if len(ends) > 1:
            raise ValueError('Multiple reasoning boundaries require a separate analysis')
        end = ends[0] if ends else len(entries)
        reason = b''.join(bytes(item['bytes']) for item in entries[:end])
        if reason != choice['message'].get('reasoning_content', '').encode():
            raise ValueError('Reasoning byte alignment mismatch')
        # Count EVERYTHING after the boundary, including separators and EOS.
        # Deleting all these tokens is deliberately impossible and optimistic.
        after = len(entries) - end - 1 if ends else 0
        visible = choice['message'].get('content') or ''
        if not ends and visible:
            raise ValueError('Visible answer without an aligned boundary')
        rows.append(dict(artifact=row['artifact'], total_tokens=usage['total_tokens'],
                         completion_tokens=len(entries),
                         removable_upper_bound_tokens=after,
                         answer_characters=len(visible),
                         boundary_present=bool(ends)))
    total = sum(row['total_tokens'] for row in rows)
    removable = sum(row['removable_upper_bound_tokens'] for row in rows)
    return dict(kind='Grade-free, impossible-free-deletion output-only upper bound',
                run=str(directory), run_status=report['status'], cases=len(rows),
                actual_total_tokens=total, removable_upper_bound_tokens=removable,
                output_only_upper_bound_fraction=removable / total if total else None,
                source_index_sha256=sha(index_path), analysis_sha256=sha(Path(__file__)),
                rows=rows, quality_acceptance=False,
                limitations=[
                    'This older 4096-cap observer cohort is not the new 8192-cap baseline.',
                    'Capped failures remain charged; all sixty returned requests are included.',
                    'Deletes all answer tokens, including required correct output and EOS, at zero cost.',
                    'Not a measured intervention, attainable saving or quality estimate.',
                    'No grades, answers, case IDs or difficulty labels are consulted.'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    directory = args.run.resolve()
    if args.output.resolve().is_relative_to(directory):
        parser.error('Derived artifacts must stay outside immutable evidence')
    result = summarize(directory)
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps({key: value for key, value in result.items() if key != 'rows'}, indent=2))


if __name__ == '__main__':
    main()
