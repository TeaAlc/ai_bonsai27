#!/usr/bin/env -S python3 -B
"""Passive trace diagnostics. Features are observations, never stop decisions."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path


def usage_counts(response):
    usage = response.get('usage', {})
    keys = ('prompt_tokens', 'completion_tokens', 'total_tokens')
    if any(type(usage.get(key)) is not int or usage[key] < 0 for key in keys):
        raise ValueError('Missing or invalid actual usage')
    if usage['prompt_tokens'] + usage['completion_tokens'] != usage['total_tokens']:
        raise ValueError('Actual usage does not reconcile')
    return {key: usage[key] for key in keys}


def text_features(text):
    """Count literal repetition without interpreting correctness or intent."""
    paragraphs = [re.sub(r'\s+', ' ', part).strip() for part in re.split(r'\n\s*\n', text)]
    paragraphs = [part for part in paragraphs if len(part) >= 40]
    counts = Counter(paragraphs)
    repeated = sum(count - 1 for count in counts.values())
    code_blocks = re.findall(r'```[^\n]*\n(.*?)```', text, re.S)
    code_counts = Counter(block.strip() for block in code_blocks if len(block.strip()) >= 40)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    last = lines[-1] if lines else None
    return {'characters': len(text), 'nonempty_lines': len(lines),
            'paragraphs_at_least_40_characters': len(paragraphs),
            'duplicate_paragraph_occurrences': repeated,
            'duplicate_paragraph_characters': sum(len(part) * (count - 1) for part, count in counts.items()),
            'code_fence_markers': text.count('```'),
            'literal_think_start_tags': text.count('<think>'),
            'literal_think_end_tags': text.count('</think>'),
            'complete_code_blocks': len(code_blocks),
            'duplicate_code_block_occurrences': sum(count - 1 for count in code_counts.values()),
            'unbalanced_code_fence_markers': bool(text.count('```') % 2),
            'last_nonempty_line_occurrences': lines.count(last) if last else 0,
            'last_line_characters': len(last) if last else 0}


def attempt_features(request, response):
    counts = usage_counts(response)
    choices = response.get('choices', [])
    if len(choices) != 1:
        raise ValueError('Expected exactly one completion')
    choice = choices[0]
    message = choice.get('message', {})
    reasoning = message.get('reasoning_content') or ''
    answer = message.get('content') or ''
    transition = request.get('reasoning_budget_message')
    timings = response.get('timings') or {}
    draft = timings.get('draft_n')
    accepted = timings.get('draft_n_accepted')
    return {'usage': counts, 'max_tokens': request.get('max_tokens'),
            'requested_reasoning_budget': request.get('reasoning_budget_tokens'),
            'finish_reason': choice.get('finish_reason'),
            'length_capped': choice.get('finish_reason') == 'length',
            'transition_message_configured': transition is not None,
            'transition_message_characters': len(transition) if isinstance(transition, str) else None,
            'nonempty_transition_text_matches_reasoning_suffix':
                reasoning.endswith(transition) if isinstance(transition, str) and transition else None,
            'natural_or_forced_reasoning_end': None,
            'actual_transition_token_position': None,
            'injected_token_count': None,
            'time_to_transition_seconds': None,
            'time_to_first_visible_token_seconds': None,
            'reasoning': text_features(reasoning), 'visible_answer': text_features(answer),
            'visible_character_fraction': len(answer) / (len(answer) + len(reasoning)) if answer or reasoning else None,
            'prompt_cache_tokens': response.get('usage', {}).get('prompt_tokens_details', {}).get('cached_tokens'),
            'server_timings': timings or None,
            'draft_acceptance_fraction': accepted / draft if type(draft) is int and draft > 0 and type(accepted) is int else None}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def analyze_run(directory):
    directory = directory.resolve()
    index = json.loads((directory / 'evidence-index.json').read_text())
    for name, expected in index['files'].items():
        path = (directory / name).resolve()
        if not path.is_relative_to(directory) or sha(path) != expected:
            raise ValueError('Changed or escaped evidence: ' + name)

    def read(path):
        if str(path.relative_to(directory)) not in index['files']:
            raise ValueError('Unindexed diagnostic input')
        return json.loads(path.read_text())

    report = read(directory / 'report.json')
    identity = read(directory / 'identity.json')
    rows = []
    assigned_requests = set()
    for row in report['rows']:
        artifact = directory / row['artifact']
        outer_response_path = artifact / 'response.json'
        controller = read(outer_response_path).get('bonsai_controller', {}) if outer_response_path.exists() else {}
        attempts = []
        for request_path in sorted(artifact.glob('attempt-*/request.json')):
            assigned_requests.add(request_path.resolve())
            request = read(request_path)
            response_path = request_path.with_name('response.json')
            if response_path.exists():
                attempts.append(attempt_features(request, read(response_path)))
            else:
                attempts.append({'usage': None, 'error': 'Issued request has no returned response'})
        if not attempts:
            raise ValueError('No saved attempt requests')
        known = all(attempt['usage'] is not None for attempt in attempts)
        total = {key: sum(attempt['usage'][key] for attempt in attempts)
                 for key in ('prompt_tokens', 'completion_tokens', 'total_tokens')} if known else None
        if total is not None:
            for key, value in total.items():
                if row.get(key) is not None and row[key] != value:
                    raise ValueError('Saved row and attempt cost differ')
        rows.append({'case_id': row['case_id'], 'policy': row['policy'],
                     'warmup': row['warmup'], 'difficulty': row.get('difficulty'),
                     'normal_completion': row['normal_completion'], 'passed': row['passed'],
                     'controller_version': controller.get('version'),
                     'controller_events': controller.get('events'),
                     'selected_attempt': controller.get('selected_attempt'),
                     'seconds': row['seconds'], 'attempt_count': len(attempts),
                     'all_returned_attempt_usage': total, 'attempts': attempts})
    unassigned = []
    for attempt_directory in sorted(directory.glob('*/attempt-*')):
        if not attempt_directory.is_dir():
            continue
        request_path = attempt_directory / 'request.json'
        if not request_path.exists():
            raise ValueError('Attempt directory has no saved request')
        if request_path.resolve() not in assigned_requests:
            read(request_path)
            response_path = request_path.with_name('response.json')
            counts = usage_counts(read(response_path)) if response_path.exists() else None
            unassigned.append({'request': str(request_path.relative_to(directory)),
                               'usage': counts, 'warmup_or_measured': None})
    measured = [row for row in rows if not row['warmup']]
    complete_cost = not unassigned and all(row['all_returned_attempt_usage'] is not None for row in measured)
    return {'schema_version': 1, 'kind': 'Passive retrospective diagnostics; no generated text is changed',
            'limitations': ['Text repetition and suffix matches do not establish reasoning leakage, correctness or safe stopping.',
                           'Native forcing positions, injected token IDs/counts and phase times are unavailable and remain null.',
                           'Character lengths are not token counts; no extra tokenization or probability requests are sent.',
                           'Recorded grades are reported, not independently re-executed.'],
            'source_sha256': sha(Path(__file__)), 'run': str(directory),
            'evidence_index_sha256': sha(directory / 'evidence-index.json'),
            'image_id': identity['image_id'], 'run_status': report['status'],
            'expected_outer_requests': report['expected_requests'], 'retained_outer_requests': len(rows),
            'measured_tasks': len(measured),
            'unassigned_attempt_requests': unassigned,
            'all_retained_measured_costs_known': complete_cost,
            'retained_measured_total_tokens': sum(row['all_returned_attempt_usage']['total_tokens'] for row in measured) if complete_cost else None,
            'rows': rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(args.run.resolve()):
        parser.error('Keep derived diagnostics outside the immutable raw run')
    result = analyze_run(args.run)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({key: value for key, value in result.items() if key != 'rows'}))


if __name__ == '__main__':
    main()
