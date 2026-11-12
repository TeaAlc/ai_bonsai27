#!/usr/bin/env -S python3 -B
"""Missing actual controller branch warmups must prevent measured requests."""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from reasoning_synthetic import text_warmups, text_warmup_coverage


class CoverageTests(unittest.TestCase):
    def rows(self):
        rows = []
        for arm in ('baseline', 'text-compute'):
            for case in text_warmups():
                for _ in range(2):
                    identity = case['id']
                    rows.append(dict(id=identity, arm=arm, warmup=True, passed=True, normal=True,
                        completion_origin='interpreter_stdout' if identity == 'warm-text-number' else 'model',
                        execution_count=int(identity in ('warm-text-number', 'warm-text-fraction')),
                        successful_executions=int(identity in ('warm-text-number', 'warm-text-fraction')),
                        result_continuation=identity == 'warm-text-fraction',
                        attempt_count=2 if identity == 'warm-text-fraction' else 1,
                        protocol_bypass=identity == 'warm-text-marker'))
        return rows

    def test_complete_actual_shapes(self):
        self.assertTrue(text_warmup_coverage(self.rows())['passed'])

    def test_requested_execution_is_not_actual_execution(self):
        rows = self.rows()
        for row in rows:
            if row['arm'] == 'text-compute' and row['id'] == 'warm-text-fraction':
                row.update(execution_count=0, attempt_count=1)
        self.assertFalse(text_warmup_coverage(rows)['passed'])

    def test_error_replay_is_not_result_continuation(self):
        rows = self.rows()
        for row in rows:
            if row['arm'] == 'text-compute' and row['id'] == 'warm-text-fraction':
                row.update(successful_executions=0, result_continuation=False)
        self.assertFalse(text_warmup_coverage(rows)['passed'])

    def test_direct_shapes_cannot_be_warmed_by_replay(self):
        rows = self.rows()
        for row in rows:
            if row['arm'] == 'text-compute' and row['id'] == 'warm-code':
                row.update(attempt_count=2)
        self.assertFalse(text_warmup_coverage(rows)['passed'])

    def test_missing_duplicate_or_bad_warmup(self):
        rows = self.rows()
        self.assertFalse(text_warmup_coverage(rows[:-1])['passed'])
        rows[0]['passed'] = False
        self.assertFalse(text_warmup_coverage(rows)['passed'])

if __name__ == '__main__':
    unittest.main()
