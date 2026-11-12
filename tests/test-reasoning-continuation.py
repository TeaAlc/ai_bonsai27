#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import copy
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from reasoning_continuation import content_request


class ContinuationTests(unittest.TestCase):
    def setUp(self):
        self.request = {'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content': 'Compute.'}],
                        'reasoning_effort': 'medium', 'max_tokens': 8192,
                        'temperature': 0, 'cache_prompt': False}
        self.response = {'choices': [{'finish_reason': 'length', 'message': {
            'reasoning_content': 'Work through it.', 'content': 'Zürich 𠮷 🦊'}}],
            'usage': {'prompt_tokens': 100, 'completion_tokens': 512, 'total_tokens': 612}}

    def test_prefix_is_exact_and_global_generation_allowance_preserved(self):
        before = copy.deepcopy((self.request, self.response))
        body = content_request(self.request, self.response)
        self.assertEqual(body['max_tokens'], 7680)
        self.assertEqual(body['messages'][-1], dict(self.response['choices'][0]['message'], role='assistant'))
        self.assertEqual(body['continue_final_message'], 'content')
        self.assertIs(body['add_generation_prompt'], False)
        self.assertEqual((self.request, self.response), before)
        self.assertNotIn('reasoning_budget_tokens', body)

    def test_unfinished_phase_and_exhausted_allowance_are_rejected(self):
        for field, value in (('content', ''), ('reasoning_content', ''), ('content', '</think>answer')):
            bad = copy.deepcopy(self.response)
            bad['choices'][0]['message'][field] = value
            with self.assertRaises(ValueError):
                content_request(self.request, bad)
        self.response['choices'][0]['finish_reason'] = 'stop'
        with self.assertRaises(ValueError):
            content_request(self.request, self.response)
        self.response['choices'][0]['finish_reason'] = 'length'
        self.request['max_tokens'] = 512
        with self.assertRaises(ValueError):
            content_request(self.request, self.response)

    def test_unknown_cost_and_unsupported_outer_contract_never_continue(self):
        bad = copy.deepcopy(self.response)
        bad['usage']['total_tokens'] += 1
        with self.assertRaises(ValueError):
            content_request(self.request, bad)
        for key, value in (('stream', True), ('n', 2), ('reasoning_effort', 'low'),
                           ('tools', []), ('reasoning_budget_tokens', 128)):
            request = dict(self.request, **{key: value})
            with self.assertRaises(ValueError):
                content_request(request, self.response)


if __name__ == '__main__':
    unittest.main()
