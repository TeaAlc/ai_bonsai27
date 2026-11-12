#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import copy
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import reasoning_room as room
import reasoning_profiles as profiles


class RoomTests(unittest.TestCase):
    def setUp(self):
        self.request = {'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content':
            'Complete this Python function.\n\ndef f(x):\n    "Return x."'}],
            'reasoning_effort': 'medium', 'max_tokens': 8192,
            'temperature': 0, 'seed': 4711, 'cache_prompt': False}

    def test_only_completion_cap_changes(self):
        original = copy.deepcopy(self.request)
        n3, task, eligible = profiles.plan(self.request, 'bounded-delimiter', 128)
        actual, actual_task, actual_eligible = room.plan(self.request, 'bounded-room1024', 128)
        self.assertTrue(eligible)
        self.assertEqual(actual['max_tokens'], 1024)
        n3['max_tokens'] = 1024
        self.assertEqual(actual, n3)
        self.assertEqual((actual_task, actual_eligible), (task, eligible))
        self.assertEqual(original, self.request)

    def test_cap_replay_exact_original_and_all_costs(self):
        calls = []
        def call(request):
            calls.append(request)
            tokens = request['max_tokens']
            return {'choices': [{'finish_reason': 'length', 'message': {'content': '', 'reasoning_content': 'Still working'}}],
                    'usage': {'prompt_tokens': 3, 'completion_tokens': tokens, 'total_tokens': 3+tokens}}
        result = room.run(self.request, 'bounded-room1024', call, 128)
        self.assertEqual([r['max_tokens'] for r in calls], [1024, 8192])
        self.assertEqual(calls[1], self.request)
        self.assertEqual(result['usage']['total_tokens'], 1024+8192+6)
        room.replay(self.request, 'bounded-room1024', result, 128)
        changed = copy.deepcopy(result)
        changed['bonsai_controller']['attempts'][0]['request']['max_tokens'] = 512
        with self.assertRaises(ValueError):
            room.replay(self.request, 'bounded-room1024', changed, 128)
        calls.clear()
        def unknown(request):
            raw = call(request)
            raw['usage']['total_tokens'] = None
            return raw
        with self.assertRaises(ValueError):
            room.run(self.request, 'bounded-room1024', unknown, 128)
        self.assertEqual(len(calls), 1)

if __name__ == '__main__':
    unittest.main()
