#!/usr/bin/env -S python3 -B
"""Test public-only retrieval and unchanged unsupported requests."""
import sys
sys.dont_write_bytecode = True
import copy
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from reasoning_skills import augment, retrieve


class SkillsTests(unittest.TestCase):
    def test_irrelevant_and_single_trigger_do_not_inject(self):
        self.assertIsNone(retrieve('Translate this friendly greeting.'))
        self.assertIsNone(retrieve('Please return an integer.'))

    def test_retrieval_has_no_access_to_gold(self):
        request = dict(messages=[dict(role='user', content='Find next strictly greater elements to the right.')],
                       max_tokens=8192, reasoning_effort='medium', answer='unread', tests='unread')
        before = copy.deepcopy(request)
        audit = augment(request)
        self.assertEqual(audit['card_id'], 'monotonic-successor')
        self.assertEqual(request['messages'][1], before['messages'][0])
        self.assertEqual(request['max_tokens'], 8192)
        self.assertEqual(request['reasoning_effort'], 'medium')
        self.assertNotIn('unread', request['messages'][0]['content'])

    def test_unsupported_roles_and_parts_are_unchanged(self):
        for messages in ([dict(role='system', content='range sums')],
                         [dict(role='user', content=[dict(type='text', text='range sums')])],
                         [dict(role='user', content='range sums'), dict(role='assistant', content='history')]):
            request = dict(messages=messages)
            before = copy.deepcopy(request)
            self.assertFalse(augment(request)['applied'])
            self.assertEqual(request, before)

    def test_deterministic_ties_and_minimum_overlap(self):
        library = dict(cards=[dict(id='z', triggers='alpha beta', text='z'),
                              dict(id='a', triggers='alpha beta', text='a')])
        self.assertEqual(retrieve('alpha beta', library)['card_id'], 'a')
        self.assertIsNone(retrieve('alpha', library))


if __name__ == '__main__':
    unittest.main()
