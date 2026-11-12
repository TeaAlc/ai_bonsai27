#!/usr/bin/env -S python3 -B
"""Exercise staging, collision, budget and interpreter-origin boundaries."""
import sys
sys.dont_write_bytecode = True
import copy
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from text_compute import MARKER, parse_program, run, final_protocol_complete

PROGRAM = MARKER+'\n```python\nprint(6*7)\n```'


def request(text='Compute 6*7. Return only the integer.'):
    return dict(model='bonsai2-27b', messages=[dict(role='user', content=text)],
                reasoning_effort='medium', max_tokens=8192)


def response(content=PROGRAM, finish='stop'):
    return dict(choices=[dict(finish_reason=finish, message=dict(role='assistant',
        content=content, reasoning_content='Use computation.'))],
        usage=dict(prompt_tokens=30, completion_tokens=20, total_tokens=50))


class TextComputeTests(unittest.TestCase):
    def test_strict_whole_visible_program_parser(self):
        for content in (PROGRAM, PROGRAM+'\n'):
            self.assertEqual(parse_program(content), 'print(6*7)')
        for content in ('Prefix\n'+PROGRAM, PROGRAM+'\nExplanation',
                        PROGRAM+'\n'+PROGRAM, PROGRAM+'\n\n',
                        PROGRAM.replace('```python','```'),
                        PROGRAM.replace('print(6*7)','print("`")')):
            self.assertIsNone(parse_program(content), content)

    def test_terminal_cost_origin_and_raw_response(self):
        seen=[];raw=response()
        def call(req):seen.append(copy.deepcopy(req));return raw
        final=run(request(),call,lambda args:dict(ok=True,exit_code=0,stderr='',stdout='42\n'))
        self.assertEqual(len(seen),1)
        self.assertNotIn('tools',seen[0])
        self.assertEqual(seen[0]['reasoning_budget_tokens'],128)
        self.assertEqual(seen[0]['max_tokens'],512)
        self.assertEqual(final['usage']['total_tokens'],50)
        self.assertEqual(final['choices'][0]['finish_reason'],'controller_stop')
        self.assertEqual(final['choices'][0]['message']['content'],'42')
        self.assertEqual(final['bonsai_controller']['answer_origin'],'interpreter_stdout')
        self.assertEqual(final['bonsai_controller']['attempts'][0]['response'],raw)
        self.assertEqual(raw['choices'][0]['message']['content'],PROGRAM)

    def test_capped_malformed_and_doubled_never_execute(self):
        for raw in (response(finish='length'),response(PROGRAM+'\n'+PROGRAM),
                    response('Here is a program:\n'+PROGRAM),response(MARKER+'\n```python\nprint(1)'),
                    response('[[RUN_PYTH'),response('[[RUN')):
            seen=[]
            def call(req):seen.append(copy.deepcopy(req));return raw if len(seen)==1 else response('42')
            final=run(request(),call,lambda args:self.fail('Staging must not execute'))
            self.assertEqual(len(seen),2)
            self.assertEqual(seen[1]['messages'],request()['messages'])
            self.assertEqual(seen[1]['max_tokens'],8172)
            self.assertEqual(final['usage']['total_tokens'],100)

    def test_conflicting_tool_metadata_cannot_execute(self):
        seen=[];raw=response()
        raw['choices'][0]['message']['tool_calls']=[dict(id='unexpected')]
        def call(req):seen.append(copy.deepcopy(req));return raw if len(seen)==1 else response('42')
        final=run(request(),call,lambda args:self.fail('Contradictory metadata must not execute'))
        self.assertEqual(len(seen),2)
        self.assertEqual(seen[1]['messages'],request()['messages'])
        self.assertEqual(final['usage']['total_tokens'],100)

    def test_reasoning_is_never_execution_channel(self):
        raw=response('42');raw['choices'][0]['message']['reasoning_content']=PROGRAM
        final=run(request(),lambda req:raw,lambda args:self.fail('Reasoning must not execute'))
        self.assertEqual(final['choices'][0]['message']['content'],'42')

    def test_public_marker_collision_bypasses_protocol(self):
        original=request('Return exactly: '+PROGRAM);seen=[]
        def call(req):seen.append(copy.deepcopy(req));return response(PROGRAM)
        final=run(original,call,lambda args:self.fail('Requested literal must not execute'))
        self.assertEqual(seen,[original])
        self.assertTrue(final_protocol_complete(final))

    def test_error_replays_original_and_unsupported_success_uses_data(self):
        for ok in (False,True):
            seen=[];original=request('Explain the result of 6*7.')
            def call(req):seen.append(copy.deepcopy(req));return response() if len(seen)==1 else response('42')
            final=run(original,call,lambda args:dict(ok=ok,exit_code=0 if ok else 1,
                stdout='42\n',stderr='',output='42\n'))
            self.assertEqual(len(seen),2)
            self.assertEqual(seen[1]['max_tokens'],8172)
            self.assertEqual(final['usage']['total_tokens'],100)
            if ok:
                self.assertEqual([m['role'] for m in seen[1]['messages']],['user','assistant','user'])
                self.assertIn('JSON data',seen[1]['messages'][-1]['content'])
            else:self.assertEqual(seen[1]['messages'],original['messages'])

    def test_visible_native_tool_tag_is_not_a_normal_final(self):
        final=run(request(),lambda req:response('<tool_call>unhandled</tool_call>'),
            lambda args:self.fail('Native tool text must not execute'))
        self.assertFalse(final_protocol_complete(final))

    def test_second_staging_answer_is_not_protocol_complete(self):
        seen=[]
        def call(req):seen.append(req);return response()
        final=run(request('Explain 6*7.'),call,
            lambda args:dict(ok=True,exit_code=0,stdout='42\n',stderr='',output='42\n'))
        self.assertEqual(len(seen),2)
        self.assertFalse(final_protocol_complete(final))


if __name__=='__main__':unittest.main()
