#!/usr/bin/env -S python3 -B
"""Real isolated stream/terminal gate; no model inference or benchmark data."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from python_compute import execute
from python_terminal import terminal_value

CASES = [
    ('integer', 'print(-7)', True, '-7'),
    ('zero', 'print(0)', True, '0'),
    ('stderr', 'import sys;print(42,file=sys.stderr)', True, None),
    ('mixed', 'import sys;print(42);print("warning",file=sys.stderr)', True, None),
    ('unicode-streams', 'import os\nos.write(1,"€".encode())\nos.write(2,"𠮷".encode())', True, None),
    ('invalid-individual-streams', 'import os\nos.write(1,bytes([195]))\nos.write(2,bytes([169]))', False, None),
    ('error', 'raise RuntimeError("test")', False, None),
    ('timeout', 'while True: pass', False, None),
    ('overflow', 'print("1"*5000)', False, None),
]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    rows=[]
    for name,source,ok,expected in CASES:
        result=execute(dict(code=source),args.output/name,separate_streams=True)
        actual=terminal_value(result)
        passed=result['ok']==ok and actual==expected
        if name=='unicode-streams':
            passed=passed and result['stdout']=='€' and result['stderr']=='𠮷'
        rows.append(dict(name=name,passed=passed,terminal=actual,result=result))
        print(json.dumps(dict(name=name,passed=passed,seconds=result['seconds'])),flush=True)
    report=dict(passed=all(row['passed'] for row in rows),rows=rows,
        sources={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in (Path(__file__),ROOT/'tools/python_compute.py',ROOT/'tools/python_terminal.py')})
    (args.output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    return 0 if report['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
