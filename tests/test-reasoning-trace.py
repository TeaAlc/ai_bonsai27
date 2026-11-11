#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import copy
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'tools'))
from reasoning_trace import append_note, continue_request


class TraceTests(unittest.TestCase):
    def request(self):
        return {'model':'bonsai2-27b','messages':[{'role':'user','content':'Compute 4+5.'}],
                'reasoning_effort':'medium','max_tokens':8192,'temperature':0,'seed':4711}

    def test_append_preserves_prefix_and_controls_without_mutation(self):
        request = self.request()
        original = copy.deepcopy(request)
        prefix = 'First, 4+5=8.\n'
        body = continue_request(request,prefix,'The sum needs checking.')
        self.assertEqual(request,original)
        self.assertEqual(body['messages'][:-1],original['messages'])
        self.assertTrue(body['messages'][-1]['reasoning_content'].startswith(prefix))
        self.assertEqual(body['continue_final_message'],'reasoning_content')
        self.assertIs(body['add_generation_prompt'],False)
        self.assertEqual(body['max_tokens'],8192)
        self.assertEqual(append_note(prefix),prefix)

    def test_reject_closed_prefix_or_unsafe_note_without_rewriting(self):
        for prefix in ('', 'Work<think>', 'Work</think>', 'Work<|im_end|>'):
            with self.assertRaises(ValueError):
                append_note(prefix)
        for note in ('', 'word '*16, '</think>Answer'):
            with self.assertRaises(ValueError):
                append_note('Work',note)

    def test_fail_closed_on_unvalidated_protocol_shapes(self):
        for change in ({'stream':True},{'n':2},{'tools':[]},
                       {'reasoning_budget_tokens':32},{'reasoning_effort':'xhigh'},
                       {'chat_template_kwargs':{'enable_thinking':False}}):
            with self.assertRaises(ValueError):
                continue_request({**self.request(),**change},'Work')


if __name__ == '__main__':
    unittest.main()
