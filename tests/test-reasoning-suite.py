#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import copy
import json
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import reasoning_benchmark as bench
from reasoning_suite import expanded_suite, PARENT


class ExpansionTests(unittest.TestCase):
    def test_exact_expansion_and_quota_validation(self):
        fixture = expanded_suite()
        self.assertEqual(fixture, json.loads((PARENT.parent / 'stratified120.json').read_text()))
        bench.validate_fixtures(fixture, 'dev')
        parent = json.loads(PARENT.read_text())
        self.assertEqual(len(fixture['cases']), 135)
        for before, after in zip(parent['cases'], fixture['cases']):
            expected = copy.deepcopy(before)
            if expected['split'] == 'holdout':
                expected['split'] = 'dev'
            self.assertEqual(expected, after)
        cases = [row for row in fixture['cases'] if row['split'] == 'dev']
        for tier in ('easy', 'medium', 'hard'):
            rows = [row for row in cases if row['difficulty'] == tier]
            self.assertEqual(len(rows), 40)
            self.assertEqual(sum(row['family'] == 'humaneval' for row in rows), 12)
        warmups = [row for row in fixture['cases'] if row['split'] == 'warmup']
        plan = bench.build_plan(cases, warmups, 'baseline', True)
        self.assertEqual(len(plan), 135)
        self.assertEqual(sum(not warmup for _, _, warmup in plan), 120)
        self.assertTrue(all(warmup for _, _, warmup in plan[:15]))

    def test_tampering_and_holdout_are_rejected(self):
        for key in ('prompt', 'difficulty', 'answer'):
            fixture = expanded_suite()
            fixture['cases'][20][key] = 'changed'
            with self.assertRaises(ValueError):
                bench.validate_fixtures(fixture, 'dev')
        with self.assertRaises(ValueError):
            bench.validate_fixtures(expanded_suite(), 'holdout')
        with tempfile.TemporaryDirectory(dir='/tmp') as directory:
            path = Path(directory) / 'parent.json'
            path.write_text(PARENT.read_text() + ' ')
            with self.assertRaisesRegex(ValueError, 'checksum'):
                expanded_suite(path)


if __name__ == '__main__':
    unittest.main()
