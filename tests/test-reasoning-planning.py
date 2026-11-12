#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import copy
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import reasoning_planning as planning


def response(finish='stop', completion=10):
    return {'choices': [{'finish_reason': finish, 'message': {
        'content': '```python\ndef f(x):\n    return x\n```', 'reasoning_content': 'Use the identity.'}}],
        'usage': {'prompt_tokens': 3, 'completion_tokens': completion, 'total_tokens': 3 + completion}}


class PlanningTests(unittest.TestCase):
    def setUp(self):
        self.request = {'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content':
            'Complete this Python function.\n\ndef f(x):\n    "Return x."'}],
            'reasoning_effort': 'medium', 'max_tokens': 8192,
            'temperature': 0, 'seed': 4711, 'cache_prompt': False}

    def test_public_contract_and_original_preserved(self):
        original = copy.deepcopy(self.request)
        sent, _, _ = planning.plan(self.request, 'algorithm-only', 128)
        self.assertEqual(sent['messages'][0], {'role': 'system', 'content': planning.INSTRUCTION})
        self.assertEqual(sent['messages'][1:], self.request['messages'])
        self.assertNotIn('reasoning_budget_tokens', sent)
        self.assertEqual(self.request, original)
        plain = copy.deepcopy(self.request)
        plain['messages'][0]['content'] = 'Explain addition.'
        self.assertEqual(planning.plan(plain, 'algorithm-only', 128)[0], plain)

    def test_bounded_cap_original_replay_all_costs_and_tamper(self):
        calls = []
        def call(sent):
            calls.append(sent)
            return response('length', sent['max_tokens'])
        result = planning.run(self.request, 'bounded-algorithm', call, 128)
        self.assertEqual([c['max_tokens'] for c in calls], [512, 8192])
        self.assertEqual(calls[1], self.request)
        self.assertEqual(result['usage']['total_tokens'], 512 + 8192 + 6)
        planning.replay(self.request, 'bounded-algorithm', result, 128)
        changed = copy.deepcopy(result)
        changed['bonsai_controller']['attempts'][0]['request']['messages'][0]['content'] += '!'
        with self.assertRaises(ValueError):
            planning.replay(self.request, 'bounded-algorithm', changed, 128)

    def test_single_call_and_unknown_usage_stop(self):
        for policy in planning.PLANNING:
            calls = []
            def call(sent):
                calls.append(sent)
                raw = response('length')
                raw['usage']['total_tokens'] = None
                return raw
            with self.assertRaises(ValueError):
                planning.run(self.request, policy, call, 128)
            self.assertEqual(len(calls), 1)
        calls = []
        result = planning.run(self.request, 'algorithm-only', lambda sent: calls.append(sent) or response('length',8192),128)
        self.assertEqual(len(calls),1)
        self.assertEqual(result['usage']['total_tokens'],8195)
        planning.replay(self.request,'algorithm-only',result,128)

if __name__ == '__main__':
    unittest.main()
