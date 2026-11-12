#!/usr/bin/env -S python3 -B
"""Summarize all-attempt costs and passive reasoning/answer mechanisms."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
from pathlib import Path
from reasoning_diagnostics import analyze_run, sha


def attempt_cost(attempts):
    if any(attempt['usage'] is None for attempt in attempts):
        return None
    return {key: sum(attempt['usage'][key] for attempt in attempts)
            for key in ('prompt_tokens', 'completion_tokens', 'total_tokens')}


def summarize(directory):
    diagnostic = analyze_run(directory)
    rows = [row for row in diagnostic['rows'] if not row['warmup']]
    first = [row['attempts'][0] for row in rows]
    fallback = [attempt for row in rows for attempt in row['attempts'][1:]]
    return {
        'kind': 'Retrospective mechanism diagnostics; no decisions or changed grades',
        'run': str(directory),
        'source_index_sha256': diagnostic['evidence_index_sha256'],
        'analysis_sha256': sha(Path(__file__)),
        'measured': len(rows),
        'first_call_usage': attempt_cost(first),
        'fallback_usage': attempt_cost(fallback),
        'fallback_calls': len(fallback),
        'first_calls_capped': sum(attempt.get('finish_reason') == 'length' for attempt in first),
        'first_reasoning_characters': sum(
            attempt.get('reasoning', {}).get('characters', 0) for attempt in first),
        'first_answer_characters': sum(
            attempt.get('visible_answer', {}).get('characters', 0) for attempt in first),
        'first_reasoning_complete_code_blocks': sum(
            attempt.get('reasoning', {}).get('complete_code_blocks', 0) for attempt in first),
        'unknown_attempt_usage': sum(attempt['usage'] is None
                                     for row in rows for attempt in row['attempts']),
        'unassigned_attempts': diagnostic['unassigned_attempt_requests'],
        'limitations': [
            'Character lengths are not tokens. Syntax is not correctness. Lower mechanism '
            'counts are not success without total cost and unchanged quality.',
            'First/fallback cost sums cover retained assigned measured attempts only; '
            'unknown or unassigned requests prevent complete comparison.'],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(args.run.resolve()):
        parser.error('Keep derived output outside immutable raw evidence')
    result = summarize(args.run)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
