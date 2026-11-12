#!/usr/bin/env -S python3 -B
"""Independent synthetic calibration for constant end-token bias, not a benchmark."""
import sys
sys.dont_write_bytecode = True
import argparse
import datetime
import json
import re
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from benchmark_evidence import atomic_json, capture, finalize, digest
from reasoning_benchmark import post, slots, known_usage
from coding_runner import run_generated

# Newly authored, deterministic problems; no benchmark inputs or paraphrases.
CASES = [
    dict(id='arithmetic', prompt='Compute 47*36-289. Put only the integer on the last line.', answer='1403'),
    dict(id='allocation', prompt='A printer processes 83 sheets per minute for 17 minutes, then discards 126 defective sheets. How many sheets remain? Put only the integer on the last line.', answer='1285'),
    dict(id='combinations', prompt='How many three-element subsets of {1,2,3,4,5,6,7,8,9,10,11,12} have a sum divisible by 4? Put only the integer on the last line.', answer='55'),
    dict(id='modular', prompt='Find the least nonnegative residue of 7^123 modulo 101. Put only the integer on the last line.', answer='27'),
    dict(id='logic', prompt='Exactly one of the following statements is true: A says B is true; B says C is false; C says A and B are both false. Which statement is true? Put only A, B, or C on the last line.', answer='C'),
    dict(id='schedule', prompt='Jobs X,Y,Z take 7,11,5 minutes. X and Y start together on separate machines; Z must wait for both to finish. What is the earliest completion time of Z? Put only the integer on the last line.', answer='16'),
    dict(id='code-runs', prompt='Write Python function runs(s) returning a list of (character, count) pairs for consecutive equal characters. Empty string gives []. Return the complete implementation in one Python code block.', tests="assert runs('') == []\nassert runs('aaabbbaa') == [('a',3),('b',3),('a',2)]\nassert runs('xyx') == [('x',1),('y',1),('x',1)]"),
    dict(id='code-gaps', prompt='Write Python function missing(values, low, high) returning all integers in the inclusive interval [low,high] absent from values, ascending. Ignore duplicates and values outside the interval. Return the complete implementation in one Python code block.', tests="assert missing([2,2,9],1,4) == [1,3,4]\nassert missing([],3,2) == []\nassert missing([0,1,2],0,2) == []"),
]
BIASES = (0, 2, 5, 8)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--base-url', default='http://127.0.0.1:8090')
    parser.add_argument('--container', default='bonsai-reasoning-controls-dev')
    args = parser.parse_args()
    directory = args.output
    directory.mkdir(parents=True, exist_ok=False)
    atomic_json(directory / 'plan.json', dict(cases=CASES, biases=BIASES,
        protocol='Two excluded arithmetic warmups per bias, then alternating bias order per case; medium, greedy, max8192. Constant global logit bias is an approximation, not the paper-specific phase-aware transformation.',
        selection='Only arms with all normal answers and no loss on baseline-correct cases; minimum 20% measured total-token reduction. Lowest total cost wins; further independent gate required before benchmark.',
        deadline_seconds=1180))
    (directory / 'source.py').write_text(Path(__file__).read_text())
    atomic_json(directory / 'source-identity.json', {'sha256': digest(Path(__file__))})
    capture(directory, args.container, args.base_url, directory.name, 1)
    started = time.monotonic()
    rows = []
    status = 'failed'
    try:
        if any(item.get('is_processing', True) for item in slots(args.base_url)):
            raise RuntimeError('Server is busy')
        plan = [(dict(id='warmup', prompt='Compute 19+23. Put only the integer on the last line.', answer='42'), bias, True) for bias in BIASES for _ in range(2)]
        plan += [(case, bias, False) for i, case in enumerate(CASES) for bias in (BIASES if i % 2 == 0 else BIASES[::-1])]
        for i, (case, bias, warmup) in enumerate(plan):
            remaining = 1180 - (time.monotonic() - started)
            if remaining < 30:
                raise TimeoutError('Pilot deadline reached')
            artifact = directory / f'{i:02d}'
            artifact.mkdir()
            request = dict(model='bonsai2-27b', messages=[dict(role='user', content=case['prompt'])], reasoning_effort='medium', max_tokens=8192, temperature=0, seed=4711, cache_prompt=False)
            if bias:
                request['logit_bias'] = [[248069, bias]]
            atomic_json(artifact / 'request.json', request)
            before = time.monotonic()
            response = post(args.base_url, '/v1/chat/completions', request, min(210, remaining - 15))
            elapsed = time.monotonic() - before
            atomic_json(artifact / 'response.json', response)
            if not known_usage(response):
                raise ValueError('Unknown returned usage')
            choice = response['choices'][0]
            answer = choice['message'].get('content') or ''
            if 'tests' in case:
                blocks = re.findall(r'```(?:python)?\s*\n(.*?)```', answer, re.S)
                passed = run_generated(blocks[0] if len(blocks) == 1 else '', case['tests'], artifact / 'generated.py', timeout=10)['passed']
            else:
                lines = answer.strip().splitlines()
                passed = bool(lines) and lines[-1].strip() == case['answer']
            row = dict(id=case['id'], bias=bias, warmup=warmup, passed=passed,
                       normal=choice['finish_reason'] == 'stop' and bool(answer.strip()),
                       usage=response['usage'], seconds=elapsed)
            rows.append(row)
            atomic_json(directory / 'report.json', dict(rows=rows, status='running'))
            print(json.dumps(row), flush=True)
        status = 'completed'
    finally:
        idle = not any(item.get('is_processing', True) for item in slots(args.base_url))
        atomic_json(directory / 'report.json', dict(rows=rows, status=status, idle=idle,
            elapsed_seconds=time.monotonic() - started, recorded_at=datetime.datetime.now(datetime.timezone.utc).isoformat()))
        log = subprocess.run(['podman', 'logs', args.container], capture_output=True, timeout=20)
        (directory / 'server.log').write_bytes(log.stdout + log.stderr)
        finalize(directory, status, 0 if status == 'completed' else 1)


if __name__ == '__main__':
    main()
