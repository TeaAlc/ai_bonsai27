#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import copy
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import reasoning_profiles as profiles


def response(answer='7', finish='stop', completion=10):
    return {'choices': [{'finish_reason': finish, 'message': {
        'content': answer, 'reasoning_content': 'Compute carefully.'}}],
        'usage': {'prompt_tokens': 3, 'completion_tokens': completion,
                  'total_tokens': 3 + completion}}


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.request = {'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content': 'Compute seven.'}],
                        'reasoning_effort': 'medium', 'max_tokens': 8192,
                        'temperature': 0, 'seed': 4711, 'cache_prompt': False}

    def test_sampler_arms_are_single_attempts_and_preserve_returned_caps(self):
        for policy in ('official-sampling', 'dry-greedy'):
            calls = []
            def call(sent):
                calls.append(sent)
                return response('', 'length', 8192)
            result = profiles.run(self.request, policy, call, 128)
            self.assertEqual(len(calls), 1)
            self.assertEqual(result['usage']['total_tokens'], 8195)
            self.assertEqual(result['choices'][0]['finish_reason'], 'length')
            self.assertNotIn('reasoning_budget_tokens', calls[0])
            profiles.replay(self.request, policy, result, 128)

    def test_bounded_cap_falls_back_once_and_charges_both_even_if_fallback_caps(self):
        calls = []
        def call(sent):
            calls.append(sent)
            return response('', 'length', sent['max_tokens'])
        result = profiles.run(self.request, 'bounded-delimiter', call, 128)
        self.assertEqual([c['max_tokens'] for c in calls], [512, 8192])
        self.assertEqual(calls[1], self.request)
        self.assertEqual(result['usage']['total_tokens'], 512 + 8192 + 6)
        profiles.replay(self.request, 'bounded-delimiter', result, 128)

    def test_transport_failure_or_unknown_usage_never_retries(self):
        for failure in ('timeout', 'usage'):
            calls = []
            def call(sent):
                calls.append(sent)
                if failure == 'timeout':
                    raise TimeoutError('transport unknown')
                raw = response('', 'length')
                raw['usage']['completion_tokens'] = None
                return raw
            with self.assertRaises((ValueError, TimeoutError)):
                profiles.run(self.request, 'bounded-delimiter', call, 128)
            self.assertEqual(len(calls), 1)

    def test_format_guard_retries_without_reextracting_or_regrading(self):
        request = copy.deepcopy(self.request)
        request['messages'][0]['content'] = 'Return the complete implementation in one Python code block.'
        for policy, count in (('bounded-delimiter', 1), ('bounded-format', 2)):
            calls = []
            def call(sent):
                calls.append(sent)
                return response('```python\nx=1\n```\n```python\nx=2\n```')
            result = profiles.run(request, policy, call, 128)
            self.assertEqual(len(calls), count)
            self.assertEqual(result['usage']['total_tokens'], 13 * count)
            if count == 2:
                self.assertEqual(calls[-1], request)
            profiles.replay(request, policy, result, 128)

    def test_profile_is_frozen_and_outer_request_unchanged(self):
        original = copy.deepcopy(self.request)
        sent, _, _ = profiles.plan(self.request, 'official-sampling', 128)
        self.assertEqual({k: sent[k] for k in profiles.OFFICIAL}, profiles.OFFICIAL)
        self.assertEqual(self.request, original)
        dry, _, _ = profiles.plan(self.request, 'dry-greedy', 128)
        self.assertEqual({k: dry[k] for k in profiles.DRY}, profiles.DRY)


if __name__ == '__main__':
    unittest.main()
