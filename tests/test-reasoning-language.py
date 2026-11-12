#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import copy
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import reasoning_language as language


def response(answer='True', finish='stop', tokens=10):
    return {'choices': [{'finish_reason': finish, 'message': {
        'role': 'assistant', 'reasoning_content': 'A valid derivation.', 'content': answer}}],
        'usage': {'prompt_tokens': 3, 'completion_tokens': tokens, 'total_tokens': tokens + 3}}


class LanguageTests(unittest.TestCase):
    def setUp(self):
        self.request = {'model': 'bonsai2-27b', 'messages': [{'role': 'user',
            'content': 'Evaluate: True or False'}], 'reasoning_effort': 'medium',
            'max_tokens': 8192, 'temperature': 0, 'seed': 4711, 'cache_prompt': False}

    def test_preserves_public_boolean_witness_and_original(self):
        original = copy.deepcopy(self.request)
        first, task, eligible = language.plan(self.request, 'chinese-bounded', 128)
        self.assertTrue(eligible)
        self.assertEqual(task['answer'], 'True')
        self.assertEqual(first['max_tokens'], 512)
        self.assertEqual(first['reasoning_budget_tokens'], 128)
        self.assertEqual(first['reasoning_budget_message'], '')
        self.assertEqual(first['messages'][0]['role'], 'system')
        self.assertEqual(first['messages'][1:], self.request['messages'])
        self.assertEqual(self.request, original)

    def test_rejected_witness_replays_original_and_charges_both(self):
        calls = []
        def call(request):
            calls.append(copy.deepcopy(request))
            return response('False' if len(calls) == 1 else 'True', tokens=10 * len(calls))
        result = language.run(self.request, 'chinese-bounded', call, 128)
        self.assertEqual(calls[1], self.request)
        self.assertEqual(result['usage']['total_tokens'], 36)
        self.assertEqual(result['bonsai_controller']['selected_attempt'], 1)
        self.assertEqual(language.replay(self.request, 'chinese-bounded', result, 128), result)
        tampered = copy.deepcopy(result)
        tampered['bonsai_controller']['attempts'][0]['request']['max_tokens'] = 1024
        with self.assertRaises(ValueError):
            language.replay(self.request, 'chinese-bounded', tampered, 128)

    def test_known_cap_replays_but_unknown_usage_aborts(self):
        replies = iter([response('', 'length'), response()])
        result = language.run(self.request, 'chinese-bounded', lambda _: next(replies), 128)
        self.assertEqual(len(result['bonsai_controller']['attempts']), 2)
        calls = []
        def unknown(request):
            calls.append(request)
            raw = response('', 'length')
            raw['usage']['total_tokens'] = None
            return raw
        with self.assertRaises(ValueError):
            language.run(self.request, 'chinese-bounded', unknown, 128)
        self.assertEqual(len(calls), 1)

    def test_public_date_bypass_is_unchanged(self):
        self.request['messages'][0]['content'] = 'Choose: 03/14/2031 or 03/15/2031.'
        first, _, eligible = language.plan(self.request, 'chinese-bounded', 128)
        self.assertFalse(eligible)
        self.assertEqual(first, self.request)


if __name__ == '__main__':
    unittest.main()
