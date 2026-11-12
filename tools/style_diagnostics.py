#!/usr/bin/env -S python3 -B
"""Post-run tokenizer diagnostics; preserve actual API usage and frozen grades."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from reasoning_benchmark import post
from reasoning_synthetic import idle_state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('--base-url', default='http://127.0.0.1:8090')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    report = json.loads((args.run / 'report.json').read_text())
    if report['status'] == 'running':
        raise RuntimeError('Do not interfere with measured inference')
    _, idle = idle_state(args.base_url)
    if not idle:
        raise RuntimeError('Idle server required for post-run diagnostics')
    plan = json.loads((args.run / 'plan.json').read_text())
    rows = []
    for i, item in enumerate(plan['order']):
        if item['warmup']:
            continue
        path = args.run / f'{i:02d}' / 'response.json'
        if not path.exists():
            continue
        response = json.loads(path.read_text())
        message = response['choices'][0]['message']
        fields = {}
        for name in ('reasoning_content', 'content'):
            request = dict(content=message.get(name) or '', add_special=False, parse_special=False)
            raw = post(args.base_url, '/tokenize', request, 10)
            fields[name] = dict(request=request, response=raw, estimated_tokens=len(raw['tokens']))
        rows.append(dict(id=item['id'], arm=item['arm'], actual_usage=response['usage'], fields=fields))
    totals = {}
    for arm, _ in plan['arms']:
        group = [row for row in rows if row['arm'] == arm]
        totals[arm] = dict(cases=len(group),
            actual_prompt_tokens=sum(row['actual_usage']['prompt_tokens'] for row in group),
            actual_completion_tokens=sum(row['actual_usage']['completion_tokens'] for row in group),
            estimated_reasoning_tokens=sum(row['fields']['reasoning_content']['estimated_tokens'] for row in group),
            estimated_answer_tokens=sum(row['fields']['content']['estimated_tokens'] for row in group))
    result = dict(totals=totals, rows=rows,
        interpretation='Post-run retokenization estimates, not API reasoning counters. Do not add to actual completion usage. Separate-string tokenization may differ at channel boundaries. No grades or raw measured artifacts changed.')
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps(totals, indent=2))


if __name__ == '__main__':
    main()
