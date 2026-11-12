#!/usr/bin/env -S python3 -B
"""Freeze a generic notation prompt using actual tokenizer costs, never task labels."""
import sys
sys.dont_write_bytecode = True
import argparse
import datetime
import hashlib
import json
from pathlib import Path

from compact_style import CANDIDATES, instruction

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from reasoning_benchmark import post, slots


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:8090')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    state = slots(args.base_url)
    if not (isinstance(state, list) and state and all(
            item.get('is_processing') is False for item in state)):
        raise RuntimeError('Idle identified server required before tokenizer-only freeze')
    rows, selected = [], []
    for word, short in CANDIDATES:
        contexts = []
        for prefix in ('', ' '):
            costs = []
            for text in (prefix + word, prefix + short):
                request = dict(content=text, add_special=False, parse_special=False)
                response = post(args.base_url, '/tokenize', request, 10)
                contexts.append(dict(request=request, response=response))
                costs.append(len(response['tokens']))
            contexts[-1]['strictly_cheaper'] = costs[1] < costs[0]
        keep = all(contexts[i]['strictly_cheaper'] for i in (1, 3))
        rows.append(dict(word=word, short=short, selected=keep, contexts=contexts))
        if keep:
            selected.append((word, short))
    result = dict(recorded_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  candidates=rows, selected=selected, system_prompt=instruction(selected),
                  compact_style_sha256=hashlib.sha256(
                      (ROOT / 'tools/compact_style.py').read_bytes()).hexdigest(),
                  interpretation='Tokenizer-only filtering of frozen generic words; no evaluation answers inspected.')
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(dict(selected=selected, output=str(args.output)), ensure_ascii=False))


if __name__ == '__main__':
    main()
