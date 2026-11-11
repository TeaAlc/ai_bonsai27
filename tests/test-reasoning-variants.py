#!/usr/bin/env -S python3 -B
"""Ablations preserve scoring, generation controls and complete cost accounting."""
import sys
sys.dont_write_bytecode = True
import copy
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import strategic_reasoning as base
import reasoning_variants as variants


def request(text='Explain a mathematical result.'):
    return {'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content': text}],
            'reasoning_effort': 'medium', 'max_tokens': 8192, 'temperature': 0,
            'seed': 4711, 'cache_prompt': False}


def response(text='The result is five.'):
    return {'choices': [{'finish_reason': 'stop', 'message': {
        'content': text, 'reasoning_content': 'A short derivation.'}}],
        'usage': {'prompt_tokens': 10, 'completion_tokens': 20, 'total_tokens': 30}}


class VariantTests(unittest.TestCase):
    def test_only_delimiter_message_changes(self):
        body = request()
        saved = copy.deepcopy(body)
        before, task, eligible = base.plan(body, 'routed-short', 128)
        after, atask, aeligible = variants.plan(body, 'routed-delimiter', 128)
        self.assertEqual(after.pop('reasoning_budget_message'), '')
        before.pop('reasoning_budget_message')
        self.assertEqual(after, before)
        self.assertEqual((task, eligible), (atask, aeligible))
        self.assertEqual(body, saved)

    def test_uniform_has_no_calendar_bypass(self):
        body = request('Choose a date: (A) 01/01/2000 (B) 01/02/2000')
        routed, _, eligible = variants.plan(body, 'routed-delimiter', 128)
        self.assertFalse(eligible)
        self.assertEqual(routed, body)
        uniform, _, eligible = variants.plan(body, 'uniform-delimiter', 128)
        self.assertTrue(eligible)
        self.assertEqual(uniform['reasoning_budget_tokens'], 128)
        self.assertEqual(uniform['reasoning_budget_message'], '')

    def test_wire_empty_and_fallback_ledger_replay(self):
        body = request()
        calls = []
        def call(sent):
            calls.append(copy.deepcopy(sent))
            return response('I am unsure.') if len(calls) == 1 else response()
        result = variants.run(body, 'routed-delimiter', call, 128)
        self.assertEqual(calls[0]['reasoning_budget_message'], '')
        self.assertEqual(calls[1], body)
        self.assertEqual(result['usage']['total_tokens'], 60)
        self.assertEqual(result['bonsai_controller']['selected_attempt'], 1)
        self.assertEqual(variants.replay(body, 'routed-delimiter', result, 128), result)
        result['bonsai_controller']['attempts'][0]['request'].pop('reasoning_budget_message')
        with self.assertRaises(ValueError):
            variants.replay(body, 'routed-delimiter', result, 128)

    def test_original_policies_are_exact_delegates(self):
        for policy in base.CONTROLLERS:
            body = request('Evaluate: True')
            self.assertEqual(variants.run(body, policy, lambda sent: response('True'), 128),
                             base.run(body, policy, lambda sent: response('True'), 128))


if __name__ == '__main__':
    unittest.main()
