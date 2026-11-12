#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import copy
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import reasoning_fallback as policy
import reasoning_profiles as profiles


class FallbackTests(unittest.TestCase):
    def setUp(self):
        self.request = {'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content':
            'Complete this Python function.\n\ndef f(x):\n    "Return x."'}],
            'reasoning_effort': 'medium', 'max_tokens': 8192,
            'temperature': 0, 'seed': 4711, 'cache_prompt': False}

    def test_first_attempt_is_exact_reference(self):
        for name in policy.FALLBACK:
            self.assertEqual(policy.plan(self.request, name, 128),
                             profiles.plan(self.request, 'bounded-delimiter', 128))

    def test_all_attempts_charged_and_replay_verified(self):
        original = copy.deepcopy(self.request)
        for name in policy.FALLBACK:
            calls = []
            def call(request):
                calls.append(copy.deepcopy(request))
                capped = len(calls) == 1
                return {'choices': [{'finish_reason': 'length' if capped else 'stop',
                    'message': {'content': '' if capped else '```python\ndef f(x): return x\n```',
                                'reasoning_content': 'Work'}}],
                    'usage': {'prompt_tokens': 3, 'completion_tokens': 512 if capped else 10,
                              'total_tokens': 515 if capped else 13},
                    'reasoning_control_stats': {} }
            result = policy.run(self.request, name, call, 128)
            self.assertEqual(len(calls), 2)
            self.assertEqual(result['usage']['completion_tokens'], 522)
            self.assertEqual(result['usage']['total_tokens'], 528)
            expected = copy.deepcopy(original)
            expected.update(reasoning_end_margin=12.0, reasoning_end_min_tokens=64)
            if name != policy.FALLBACK[0]:
                expected['reasoning_end_check_interval'] = int(name.rsplit('-', 1)[1])
            self.assertEqual(calls[1], expected)
            policy.replay(self.request, name, result, 128)
            changed = copy.deepcopy(result)
            changed['bonsai_controller']['attempts'][1]['request']['reasoning_end_margin'] = 13
            with self.assertRaises(ValueError):
                policy.replay(self.request, name, changed, 128)
        self.assertEqual(self.request, original)

    def test_unknown_cost_prevents_fallback(self):
        calls = []
        def call(request):
            calls.append(request)
            return {'choices': [{'finish_reason': 'length'}], 'usage': {}}
        with self.assertRaises(ValueError):
            policy.run(self.request, policy.FALLBACK[0], call, 128)
        self.assertEqual(len(calls), 1)

    def test_live_checkpoint_is_one_request_with_exact_usage(self):
        first, task, eligible = policy.plan(self.request, policy.LIVE[0], 128)
        self.assertTrue(eligible)
        self.assertEqual(first['max_tokens'], 8192)
        self.assertEqual(first['completion_soft_checkpoint'], 512)
        calls = []
        def call(request):
            calls.append(request)
            return {'choices': [{'finish_reason': 'length', 'message':
                    {'content': '', 'reasoning_content': 'Work'}}],
                    'usage': {'prompt_tokens': 3, 'completion_tokens': 8192, 'total_tokens': 8195},
                    'completion_checkpoint_stats': {'threshold': 512,
                        'reached': True, 'continued': True,
                        'generated_before_or_at_checkpoint': 512,
                        'generated_after_checkpoint': 7680}}
        result = policy.run(self.request, policy.LIVE[0], call, 128)
        self.assertEqual(len(calls), 1)
        self.assertEqual(result['usage']['completion_tokens'], 8192)
        policy.replay(self.request, policy.LIVE[0], result, 128)


if __name__ == '__main__':
    unittest.main()
