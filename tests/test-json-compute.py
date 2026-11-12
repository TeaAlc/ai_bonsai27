#!/usr/bin/env -S python3 -B
"""Check private-envelope decoding, exact public payloads and fully charged fallback."""
import sys
sys.dont_write_bytecode = True
import copy
import json
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from json_compute import parse_envelope, run


def request(prompt='Compute 6*7. Return only the integer.'):
    return dict(model='bonsai2-27b', messages=[dict(role='user', content=prompt)],
                reasoning_effort='medium', max_tokens=8192)


def response(content, finish='stop'):
    return dict(choices=[dict(finish_reason=finish, message=dict(role='assistant',
        content=content, reasoning_content='Check the request.'))],
        usage=dict(prompt_tokens=30, completion_tokens=20, total_tokens=50))


class JsonComputeTests(unittest.TestCase):
    def test_whole_schema_and_strict_unicode(self):
        for bad in ('{}', '[]', 'null', '{"action":"other","payload":"x"}',
                    '{"action":"answer","payload":"x","extra":0}',
                    '{"action":"answer","payload":"x","payload":"y"}',
                    '{"action":"answer","payload":"\\ud800"}',
                    '{"action":"python","payload":"\\ud800"}'):
            self.assertIsNone(parse_envelope(bad), bad)

    def test_answer_payload_is_exact_and_raw_is_preserved(self):
        for payload in ('```python\ndef f():\n    return "𠮷\\n"\n```',
                        'Zürich 𠮷 \\ "x"', '{"action":"python","payload":"literal"}'):
            raw=response(json.dumps(dict(action='answer', payload=payload)))
            seen=[]
            def call(req):seen.append(copy.deepcopy(req));return raw
            final=run(request('Return an exact literal.'),call,
                      lambda args:self.fail('Answer payload must never execute'))
            self.assertEqual(final['choices'][0]['message']['content'],payload)
            self.assertEqual(final['choices'][0]['finish_reason'],'controller_stop')
            self.assertEqual(final['bonsai_controller']['answer_origin'],'model_payload')
            self.assertEqual(final['bonsai_controller']['attempts'][0]['response'],raw)
            self.assertEqual(final['usage']['total_tokens'],50)
            self.assertEqual(seen[0]['max_tokens'],512)
            self.assertEqual(seen[0]['reasoning_budget_tokens'],128)
            self.assertNotIn('tools',seen[0])

    def test_integer_execution_keeps_actual_provenance(self):
        raw=response(json.dumps(dict(action='python',payload='print(6*7)')))
        seen=[]
        def execute(args):seen.append(args);return dict(ok=True,exit_code=0,stdout='42\n',stderr='')
        final=run(request(),lambda req:raw,execute)
        self.assertEqual(seen,[dict(code='print(6*7)')])
        self.assertEqual(final['choices'][0]['message']['content'],'42')
        self.assertIsNone(final['bonsai_controller']['selected_attempt'])
        self.assertEqual(final['bonsai_controller']['answer_origin'],'interpreter_stdout')

    def test_capped_malformed_and_tool_metadata_never_execute(self):
        program=json.dumps(dict(action='python',payload='print(42)'))
        tool=response(program);tool['choices'][0]['message']['tool_calls']=[dict(id='bad')]
        for raw in (response(program,'length'),response('{'),tool):
            seen=[]
            def call(req):seen.append(copy.deepcopy(req));return raw if len(seen)==1 else response('42')
            final=run(request(),call,lambda args:self.fail('Invalid envelope cannot execute'))
            self.assertEqual(seen[1]['messages'],request()['messages'])
            self.assertEqual(seen[1]['max_tokens'],8172)
            self.assertNotIn('response_format',seen[1])
            self.assertEqual(final['usage']['total_tokens'],100)

    def test_unsupported_output_continues_once_and_errors_replay(self):
        raw=response(json.dumps(dict(action='python',payload='print("1/2")')))
        for ok in (False,True):
            seen=[];original=request('Return only the fraction.')
            def call(req):seen.append(copy.deepcopy(req));return raw if len(seen)==1 else response('1/2')
            final=run(original,call,lambda args:dict(ok=ok,exit_code=0 if ok else 1,
                      stdout='1/2\n',stderr='',output='1/2\n'))
            self.assertEqual(len(seen),2)
            self.assertEqual(final['usage']['total_tokens'],100)
            self.assertEqual(seen[1]['max_tokens'],8172)
            self.assertNotIn('response_format',seen[1])
            if ok:self.assertIn('Execution result (JSON data',seen[1]['messages'][-1]['content'])
            else:self.assertEqual(seen[1]['messages'],original['messages'])


if __name__=='__main__':unittest.main()
