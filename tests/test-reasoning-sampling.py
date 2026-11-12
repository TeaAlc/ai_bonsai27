#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import copy
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import reasoning_sampling as sampling


class MarkerTests(unittest.TestCase):
    def setUp(self):
        self.request = {'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content': 'Compute seven.'}],
                        'reasoning_effort': 'medium', 'max_tokens': 8192,
                        'temperature': 0, 'seed': 4711, 'cache_prompt': False}

    def test_single_call_cap_is_preserved_and_fully_charged(self):
        original = copy.deepcopy(self.request)
        calls = []
        def call(body):
            calls.append(body)
            return {'choices': [{'finish_reason': 'length', 'message': {
                'reasoning_content': 'Still thinking.', 'content': ''}}],
                'usage': {'prompt_tokens': 7, 'completion_tokens': 8192, 'total_tokens': 8199}}
        result = sampling.run(self.request, 'marker-penalty', call, 128)
        self.assertEqual(self.request, original)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0], dict(original, logit_bias=[[token, -.5] for token in sampling.TOKEN_IDS]))
        self.assertEqual(result['usage']['total_tokens'], 8199)
        self.assertEqual(result['choices'][0]['finish_reason'], 'length')
        sampling.replay(self.request, 'marker-penalty', result, 128)
        damaged = copy.deepcopy(result)
        damaged['bonsai_controller']['attempts'][0]['request']['logit_bias'][0][1] = .5
        with self.assertRaises(ValueError):
            sampling.replay(self.request, 'marker-penalty', damaged, 128)

    def test_unknown_usage_stops_without_retry(self):
        calls = []
        def call(body):
            calls.append(body)
            return {'choices': [{'finish_reason': 'stop'}], 'usage': {}}
        with self.assertRaises(ValueError):
            sampling.run(self.request, 'marker-penalty', call)
        self.assertEqual(len(calls), 1)

    def test_other_model_or_outer_bias_is_rejected(self):
        for altered in (dict(self.request, model='other'), dict(self.request, logit_bias=[])):
            with self.assertRaises(ValueError):
                sampling.plan(altered, 'marker-penalty', 128)


if __name__ == '__main__':
    unittest.main()
