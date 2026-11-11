#!/usr/bin/env -S python3 -B
"""Identified MTP/logprob diagnostic, not an optimization acceptance benchmark."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
import shutil
import subprocess
import time
from pathlib import Path
import reasoning_benchmark as bench
from reasoning_confidence import inspect_confidence
from strategic_reasoning import normal_response


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--container', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    initial = bench.slots(args.base_url)
    if not initial or any(slot.get('is_processing', True) for slot in initial):
        raise ValueError('Server must be idle before diagnostic')
    bench.atomic_json(root / 'initial-slots.json', initial)
    bench.capture(root, args.container, args.base_url, root.name, 1)
    paths = [Path(__file__), bench.ROOT / 'tools/reasoning_confidence.py',
             bench.ROOT / 'tests/reasoning_benchmark.py', bench.ROOT / 'tests/api_http.py']
    paths.extend([bench.ROOT / 'tools/strategic_reasoning.py', bench.ROOT / 'tools/reasoning_policy.py',
                  bench.ROOT / 'tests/benchmark_evidence.py', bench.ROOT / 'tests/coding_runner.py'])
    sources = {str(path.relative_to(bench.ROOT)): bench.digest(path) for path in paths}
    bench.atomic_json(root / 'sources.json', sources)
    for path in paths:
        target = root / 'source-snapshot' / path.relative_to(bench.ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    rows = []
    # Both configurations receive an excluded warmup before either is measured.
    for warmup in (True, False, False):
        for enabled in (False, True):
            body = {'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content':
                    'What is 17 * 19? Put only the result on the last line.'}],
                    'reasoning_effort': 'medium', 'max_tokens': 4096,
                    'temperature': 0, 'seed': 4711, 'cache_prompt': False}
            if enabled:
                body.update(logprobs=True, top_logprobs=20)
            artifact = root / f'{len(rows):02d}'
            bench.atomic_json(artifact / 'request.json', body)
            before = time.monotonic()
            raw = bench.post(args.base_url, '/v1/chat/completions', body, 60)
            seconds = time.monotonic() - before
            bench.atomic_json(artifact / 'response.json', raw)
            # Validate without executing generated code or using benchmark labels.
            if not normal_response(raw) or bench.final_line(raw['choices'][0]['message']['content']) != '323':
                raise ValueError('Diagnostic answer incomplete or incorrect')
            rows.append({'warmup': warmup, 'logprobs_enabled': enabled, 'seconds': seconds,
                         'usage': raw['usage'], 'coverage': inspect_confidence(raw), 'artifact': artifact.name})
            bench.atomic_json(root / 'report.json', {'status': 'running', 'rows': rows})
    final = bench.slots(args.base_url)
    bench.atomic_json(root / 'final-slots.json', final)
    if not final or any(slot.get('is_processing', True) for slot in final):
        raise ValueError('Server must be idle after diagnostic')
    if any(bench.digest(bench.ROOT / name) != expected for name, expected in sources.items()):
        raise ValueError('Source changed during diagnostic')
    logs = subprocess.run(['podman', 'logs', '--timestamps', args.container], capture_output=True, timeout=3, check=True)
    (root / 'server.log').write_bytes(logs.stdout + logs.stderr)
    report = {'status': 'completed', 'kind': 'MTP confidence coverage diagnostic; no calibrated quality claim', 'rows': rows}
    bench.atomic_json(root / 'report.json', report)
    bench.save_index(root, 'completed')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
