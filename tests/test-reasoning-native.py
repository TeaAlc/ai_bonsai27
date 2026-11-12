#!/usr/bin/env -S python3 -B
"""Check native policy scope, accounting and replay without model generation."""
import sys
sys.dont_write_bytecode = True
import copy
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import reasoning_native as native


class NativePolicyTests(unittest.TestCase):
    def setUp(self):
        self.request = {'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content': 'Compute seven.'}],
                        'reasoning_effort': 'medium', 'max_tokens': 8192,
                        'temperature': 0, 'seed': 4711, 'cache_prompt': False}
        self.response = {'choices': [{'finish_reason': 'length', 'message': {
            'reasoning_content': 'Still thinking.', 'content': ''}}],
            'usage': {'prompt_tokens': 7, 'completion_tokens': 8192, 'total_tokens': 8199},
            'reasoning_control_stats': {'accepted_reasoning_tokens_including_prefill': 8193,
                'boundary_positions': 77, 'accepted_marker_tokens': 3}}

    def test_all_policies_preserve_original_and_charge_one_capped_call(self):
        for policy, settings in native.SETTINGS.items():
            original = copy.deepcopy(self.request)
            calls = []
            def call(body):
                calls.append(body)
                return copy.deepcopy(self.response)
            result = native.run(self.request, policy, call, 128)
            self.assertEqual(self.request, original)
            self.assertEqual(calls, [dict(original, **settings)])
            self.assertEqual(result['usage']['total_tokens'], 8199)
            self.assertEqual(result['choices'][0]['finish_reason'], 'length')
            native.replay(self.request, policy, result, 128)
            damaged = copy.deepcopy(result)
            damaged['bonsai_controller']['attempts'][0]['request']['reasoning_end_margin'] = 20
            with self.assertRaises(ValueError):
                native.replay(self.request, policy, damaged, 128)

    def test_missing_native_support_or_unknown_usage_never_retries(self):
        for key in ('reasoning_control_stats', 'usage'):
            response = copy.deepcopy(self.response)
            del response[key]
            calls = []
            def call(body):
                calls.append(body)
                return response
            with self.assertRaises(ValueError):
                native.run(self.request, 'native-margin', call)
            self.assertEqual(len(calls), 1)

    def test_outer_controls_or_other_model_are_rejected(self):
        for altered in (dict(self.request, model='other'), dict(self.request, logit_bias=[]),
                        dict(self.request, reasoning_end_margin=-1)):
            with self.assertRaises(ValueError):
                native.plan(altered, 'native-margin', 128)


if __name__ == '__main__':
    unittest.main()
