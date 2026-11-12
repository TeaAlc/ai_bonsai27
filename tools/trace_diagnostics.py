#!/usr/bin/env -S python3 -B
"""Grade-free descriptive trace features; not a confidence score or routing policy."""
import sys
sys.dont_write_bytecode = True
import argparse
from collections import Counter
import hashlib
import json
import re
from pathlib import Path

UNCERTAINTY = re.compile(r'\b(?:wait|maybe|perhaps|could|might|what if|on the other hand)\b', re.I)
VERIFICATION = re.compile(r'\b(?:check|verify|verification|double.check|recalculate|reconsider)\b', re.I)


def features(text):
    """Only text enters this function; no task, expected answer or grade."""
    words = re.findall(r'\w+|[^\w\s]', text.casefold(), re.UNICODE)
    grams = Counter(tuple(words[i:i+16]) for i in range(max(0, len(words)-15)))
    paragraphs = [' '.join(p.casefold().split()) for p in re.split(r'\n\s*\n', text) if p.strip()]
    counts = Counter(paragraphs)
    windows = sum(grams.values())
    return dict(characters=len(text), lexical_units=len(words), paragraphs=len(paragraphs),
        repeated_16_unit_windows=sum(count-1 for count in grams.values()),
        repeated_window_fraction=sum(count-1 for count in grams.values())/windows if windows else 0,
        repeated_paragraphs=sum(count-1 for count in counts.values()),
        uncertainty_lexicon_matches=len(UNCERTAINTY.findall(text)),
        verification_lexicon_matches=len(VERIFICATION.findall(text)))


def analyze(directory):
    report_path = directory / 'report.json'
    report = json.loads(report_path.read_text())
    if report['status'] == 'running':
        raise RuntimeError('Only finalized runs may be analyzed')
    order = None
    rows, sources = [], {str(report_path): hashlib.sha256(report_path.read_bytes()).hexdigest()}
    for i, item in enumerate(report['rows']):
        if item['warmup']:
            continue
        artifact = item.get('artifact')
        if artifact is None:
            if order is None:
                order = json.loads((directory / 'plan.json').read_text())['order']
            positions = [j for j, entry in enumerate(order) if not entry['warmup']
                and entry['id'] == item['id'] and entry['arm'] == item['arm']]
            if len(positions) != 1:
                raise ValueError('Ambiguous measured artifact')
            artifact = f'{positions[0]:02d}'
        path = directory / artifact / 'response.json'
        raw = json.loads(path.read_text())
        sources[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
        controller = raw.get('bonsai_controller', {})
        attempts = controller.get('attempts') or [dict(response=raw)]
        traces = []
        for j, attempt in enumerate(attempts):
            response = attempt['response']
            message = response['choices'][0]['message']
            traces.append(dict(attempt=j, actual_usage=response['usage'],
                finish_reason=response['choices'][0]['finish_reason'],
                reasoning=features(message.get('reasoning_content') or ''),
                answer=features(message.get('content') or '')))
        total = sum(trace['actual_usage']['total_tokens'] for trace in traces)
        if total != raw['usage']['total_tokens']:
            raise ValueError('Actual attempt usage does not match aggregate')
        rows.append(dict(artifact=artifact, policy=item.get('policy', item.get('arm')),
            actual_total_tokens=total, attempt_count=len(traces), traces=traces,
            events=[event['action'] for event in controller.get('events', [])]))
    totals = dict(cases=len(rows), actual_total_tokens=sum(row['actual_total_tokens'] for row in rows),
        model_calls=sum(row['attempt_count'] for row in rows),
        reasoning_characters=sum(trace['reasoning']['characters'] for row in rows for trace in row['traces']),
        repeated_reasoning_windows=sum(trace['reasoning']['repeated_16_unit_windows'] for row in rows for trace in row['traces']))
    return dict(run=str(directory), totals=totals, rows=rows, sources=sources)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, action='append', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    result = dict(feature_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        runs=[analyze(directory) for directory in args.run],
        interpretation='Post-run descriptive text features, not model tokenization, confidence, semantic verification or causal evidence. No grades, references or private tests are read; no policy is selected or altered.')
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps([dict(run=run['run'], **run['totals']) for run in result['runs']], indent=2))


if __name__ == '__main__':
    main()
