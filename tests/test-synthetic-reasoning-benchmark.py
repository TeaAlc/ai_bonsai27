#!/usr/bin/env -S python3 -B
"""Synthetic inference accounting and evidence checks without model requests."""
import sys
sys.dont_write_bytecode = True
import copy
import json
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import synthetic_reasoning_benchmark as bench


def response(tokens=11, finish='stop', cached=None):
    result = {'choices': [{'finish_reason': finish, 'message': {'content': 'answer', 'reasoning_content': 'reason'}}],
              'usage': {'prompt_tokens': 7, 'completion_tokens': tokens, 'total_tokens': 7 + tokens}}
    if cached is not None:
        result['usage']['prompt_tokens_details'] = {'cached_tokens': cached}
    return result


class SyntheticInferenceTests(unittest.TestCase):
    def test_public_plan_has_all_tasks_and_six_excluded_warmups(self):
        fixture = json.loads(bench.FIXTURE.read_text())
        plan = bench.make_plan(fixture)
        self.assertEqual(len(plan), 66)
        self.assertEqual(sum(row['warmup'] for row in plan), 6)
        for row in plan:
            self.assertEqual(set(row['request']), {'model', 'messages', 'reasoning_effort',
                                                  'temperature', 'seed', 'cache_prompt', 'max_tokens'})
            self.assertEqual(len(row['request']['messages']), 1)
            self.assertEqual(set(row['request']['messages'][0]), {'role', 'content'})
        self.assertEqual([row['case_id'] for row in plan[6:]], [row['id'] for row in fixture['cases']])

    def test_every_returned_cap_and_retry_is_charged_once(self):
        first, second = response(512, 'length', 3), response(800, cached=5)
        self.assertEqual(bench.costs([first, second]), {'prompt_tokens': 14,
            'completion_tokens': 1312, 'total_tokens': 1326, 'cached_tokens': 8})
        second['usage']['total_tokens'] += 1
        with self.assertRaises(ValueError):
            bench.costs([first, second])

    def test_missing_cost_or_cache_is_not_zero(self):
        self.assertIsNone(bench.costs([response()])['cached_tokens'])
        bad = response()
        del bad['usage']['completion_tokens']
        with self.assertRaises(ValueError):
            bench.costs([response(), bad])

    def test_characters_are_not_invented_reasoning_tokens(self):
        raw = response()
        self.assertIsNone(bench.channel_diagnostics([raw])['reasoning_tokens'])
        raw['usage']['completion_tokens_details'] = {'reasoning_tokens': 4}
        self.assertEqual(bench.channel_diagnostics([raw])['reasoning_tokens'], 4)
        self.assertIsNone(bench.channel_diagnostics([raw, response()])['reasoning_tokens'])

    def test_normal_completion_never_becomes_a_quality_grade(self):
        row = {'warmup': False, 'normal_finish': True, 'terminal_finish_reason': 'stop',
               'any_cap': True, 'completion_tokens': 15, 'seconds': 2}
        result = bench.totals([row, dict(row, warmup=True, completion_tokens=100)])
        self.assertEqual(result['generated_tokens'], 15)
        self.assertEqual(result['normal_finishes'], 1)
        self.assertEqual(result['any_cap_tasks'], 1)
        self.assertIsNone(result['quality'])
        self.assertIsNone(bench.totals([dict(row, completion_tokens=None)])['generated_tokens'])

    def test_runtime_keeps_mtp_two_and_cuda_zero(self):
        argv = [value for pair in bench.RUNTIME_FLAGS.items() for value in pair] + ['--no-mmproj-offload']
        bench.assert_runtime({'argv': argv})
        changed = copy.deepcopy(argv)
        changed[changed.index('--spec-draft-n-max') + 1] = '4'
        with self.assertRaises(ValueError):
            bench.assert_runtime({'argv': changed})

    def test_missing_or_changed_evidence_fails(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / 'report.json').write_text('{}')
            bench.atomic_json(directory / 'evidence-index.json', {'status': 'completed', 'files': {
                'report.json': bench.digest(directory / 'report.json')}})
            with self.assertRaisesRegex(ValueError, 'Missing mandatory'):
                bench.audit(directory)
            (directory / 'report.json').write_text('{"altered":true}')
            with self.assertRaisesRegex(ValueError, 'Changed or escaped'):
                bench.audit(directory)


if __name__ == '__main__':
    unittest.main()
