#!/usr/bin/env -S python3 -B
"""Real isolated tool execution gate; no LLM, benchmark inputs or GPU work."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from python_compute import execute

CASES = [
    ('integer', 'print(37*91-88)', '3279\n', True),
    ('fraction', 'from fractions import Fraction\nprint(Fraction(17,24)+Fraction(2,15)-Fraction(5,18))', '203/360\n', True),
    ('loop', 'print(sum(n*n for n in range(1,18)))', '1785\n', True),
    ('modular', 'print(pow(37,1234,1019))', '956\n', True),
    ('unicode', 'print("Zürich 𠮷 𝄞")', 'Zürich 𠮷 𝄞\n', True),
    ('syntax-error', 'if:', None, False),
    ('timeout', 'while True: pass', None, False),
    ('output-overflow', 'print("x"*20000)', None, False),
    ('network-disabled', 'import socket\nsocket.create_connection(("1.1.1.1",443),timeout=0.2)', None, False),
    ('root-read-only', 'open("/outside.txt","w").write("test")', None, False),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    records = []
    for name, code, expected, ok in CASES:
        result = execute(dict(code=code), args.output / name)
        passed = result['ok'] == ok and (expected is None or result['output'] == expected)
        if name == 'timeout':
            passed = passed and 'two seconds' in result.get('error', '')
        if name == 'output-overflow':
            passed = passed and '4096' in result.get('error', '')
        records.append(dict(name=name, passed=passed, result=result))
        print(json.dumps(records[-1], ensure_ascii=False), flush=True)
    report = dict(passed=all(row['passed'] for row in records), cases=records,
                  sources={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in (Path(__file__), ROOT/'tools/python_compute.py')})
    (args.output / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
