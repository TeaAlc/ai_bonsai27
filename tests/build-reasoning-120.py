#!/usr/bin/env -S python3 -B
"""Expand the pinned original selection to 40 tasks in each difficulty tier."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from reasoning_suite import expanded_suite

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path,
                        default=Path(__file__).with_name('reasoning-data') / 'stratified120.json')
    args = parser.parse_args()
    args.output.write_text(json.dumps(expanded_suite(), indent=2, ensure_ascii=False) + '\n')
