#!/usr/bin/env -S python3 -B
"""Compare identified running MTP/ordinary distributions at identical prefixes."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
from pathlib import Path


def read_run(root):
    index_path = root / 'evidence-index.json'
    index = json.loads(index_path.read_text())
    for name, expected in index['files'].items():
        path = root / name
        if not path.resolve().is_relative_to(root.resolve()):
            raise ValueError('Evidence path escapes run directory')
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError('Evidence checksum mismatch: ' + name)
    identity = json.loads((root / 'identity.json').read_text())
    paths = []
    for directory in sorted(root.glob('[0-9][0-9][0-9]')):
        request = json.loads((directory / 'request.json').read_text())
        body = request['body']
        if (request['path'] == '/completion' and body.get('n_predict') == 48
                and not body.get('post_sampling_probs')):
            paths.append((body, json.loads((directory / 'response.json').read_text())))
    if len(paths) != 3:
        raise ValueError('Expected exactly the three predeclared generation paths')
    return identity, paths, hashlib.sha256(index_path.read_bytes()).hexdigest()


def compare(mtp, ordinary):
    left_identity, left, left_index = read_run(mtp)
    right_identity, right, right_index = read_run(ordinary)
    for key in ('image_id', 'models', 'executable'):
        if left_identity[key] != right_identity[key]:
            raise ValueError('Control identity differs: ' + key)
    left_argv, right_argv = left_identity['argv'], right_identity['argv']
    if (left_argv.count('--spec-type') != 1 or right_argv.count('--spec-type') != 1
            or left_argv[left_argv.index('--spec-type') + 1] != 'draft-mtp'
            or right_argv[right_argv.index('--spec-type') + 1] != 'none'):
        raise ValueError('Expected explicit MTP and ordinary control modes')
    normalized = list(right_argv)
    normalized[normalized.index('--spec-type') + 1] = 'draft-mtp'
    if normalized != left_argv:
        raise ValueError('Server arguments differ beyond the controlled speculative type')
    results = []
    for (request, observed), (control_request, control) in zip(left, right):
        if request != control_request:
            raise ValueError('Generation request mismatch')
        if observed['tokens'] != control['tokens']:
            raise ValueError('Generated paths diverge; full-path comparison is unavailable')
        tokens = observed['tokens']
        probabilities = observed['completion_probabilities']
        if (len(tokens) != len(probabilities) or tokens != [row['id'] for row in probabilities]
                or any(len(row['top_logprobs']) != 20 for row in probabilities)):
            raise ValueError('Incomplete or misaligned probability coverage')
        if probabilities != control['completion_probabilities']:
            raise ValueError('Running target distributions differ')
        if not observed.get('timings', {}).get('draft_n_accepted', 0):
            raise ValueError('No accepted draft token in the MTP arm')
        if control.get('timings', {}).get('draft_n', 0):
            raise ValueError('Ordinary arm unexpectedly used speculation')
        results.append({'temperature': request['temperature'], 'forced_token': 'logit_bias' in request,
                        'tokens': len(tokens), 'identical_token_ids': True,
                        'identical_probability_records': True,
                        'accepted_draft_tokens': observed['timings']['draft_n_accepted']})
    return {'status': 'passed', 'kind': 'Exact running-distribution control; no quality or timing claim',
            'mtp_evidence_index_sha256': left_index, 'ordinary_evidence_index_sha256': right_index,
            'image_id': left_identity['image_id'], 'paths': results,
            'compared_tokens': sum(row['tokens'] for row in results),
            'limitation': 'Three fixed paths only. Prefix-reference failures remain failures; replay and streaming are not established.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mtp', type=Path, required=True)
    parser.add_argument('--ordinary', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = compare(args.mtp, args.ordinary)
    result['comparison_source_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
