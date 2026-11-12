#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import copy
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from python_terminal import integer_contract, terminal_value, run


def request(text='Compute 6*7. Return only the integer.'):
    return dict(model='bonsai2-27b', messages=[dict(role='user', content=text)],
                reasoning_effort='medium', max_tokens=8192)


def response(tool=True):
    message = dict(role='assistant', reasoning_content='Use computation.', content='' if tool else '42')
    if tool:
        message['tool_calls'] = [dict(id='c', type='function', function=dict(
            name='python', arguments='{"code":"print(6*7)"}'))]
    return dict(choices=[dict(finish_reason='tool_calls' if tool else 'stop', message=message)],
                usage=dict(prompt_tokens=30, completion_tokens=20, total_tokens=50))


class TerminalTests(unittest.TestCase):
    def test_public_contract_fails_closed(self):
        self.assertTrue(integer_contract(request()))
        for body in ('Explain 6*7.', 'Prove the result.', 'Compute 6*7 and 2*3.',
                     'For example: 6*7.', 'Do not compute 6*7.', 'Print two numbers.',
                     'The text "Return only the integer." is quoted.'):
            self.assertFalse(integer_contract(request(body+' Return only the integer.')), body)
        self.assertFalse(integer_contract(request('Compute 6*7. Return only the integer. Then explain.')))
        r=request();r['messages'].insert(0,dict(role='system',content='Explain all results.'))
        self.assertFalse(integer_contract(r))

    def test_complete_stdout_only(self):
        for value in ('0', '-7\n', '42'):
            self.assertEqual(terminal_value(dict(ok=True,exit_code=0,stderr='',stdout=value)),value.rstrip('\n'))
        for value in ('-0', '+1', '01', '1\n2\n', 'result: 1', ' 1', '1\n\n', '1.0'):
            self.assertIsNone(terminal_value(dict(ok=True,exit_code=0,stderr='',stdout=value)))
        self.assertIsNone(terminal_value(dict(ok=True,exit_code=0,stderr='',stdout='1',error='Truncated')))
        for result in (dict(ok=False,exit_code=0,stderr='',stdout='1',error='Timeout'),
                       dict(ok=False,exit_code=1,stderr='',stdout='1'),
                       dict(ok=True,exit_code=0,stderr='1',stdout='')):
            self.assertIsNone(terminal_value(result))

    def test_terminal_is_controller_origin_with_only_actual_usage(self):
        calls=[]
        raw=response()
        def call(req):calls.append(copy.deepcopy(req));return raw
        final=run(request(),call,lambda args:dict(ok=True,exit_code=0,stderr='',stdout='42\n'))
        self.assertEqual(len(calls),1)
        self.assertEqual(final['usage']['total_tokens'],50)
        self.assertEqual(final['choices'][0]['finish_reason'],'controller_stop')
        self.assertEqual(final['choices'][0]['message']['content'],'42')
        self.assertEqual(final['bonsai_controller']['answer_origin'],'interpreter_stdout')
        self.assertIsNone(final['bonsai_controller']['selected_attempt'])
        self.assertEqual(final['bonsai_controller']['attempts'][0]['response'],raw)
        self.assertEqual(raw['choices'][0]['finish_reason'],'tool_calls')

    def test_error_replays_original_and_charges_both_calls(self):
        seen=[];original=request()
        def call(req):seen.append(copy.deepcopy(req));return response(len(seen)==1)
        final=run(original,call,lambda args:dict(ok=False,exit_code=1,output='',error='Failure'))
        self.assertEqual(len(seen),2)
        self.assertEqual(seen[1]['messages'],original['messages'])
        self.assertEqual(seen[1]['max_tokens'],8172)
        self.assertNotIn('tools',seen[1])
        self.assertEqual(final['usage']['total_tokens'],100)

    def test_cap_replays_and_charges_actual_budget(self):
        seen=[]
        def call(req):
            seen.append(copy.deepcopy(req))
            r=response(False)
            if len(seen)==1:
                r['choices'][0].update(finish_reason='length')
                r['usage'].update(completion_tokens=512,total_tokens=542)
            return r
        final=run(request(),call,lambda args:self.fail('Unexpected execution'))
        self.assertEqual(seen[1]['messages'],request()['messages'])
        self.assertEqual(seen[1]['max_tokens'],7680)
        self.assertEqual(final['usage']['total_tokens'],592)

    def test_unsupported_contract_preserves_second_model_call(self):
        seen=[]
        def call(req):seen.append(copy.deepcopy(req));return response(len(seen)==1)
        run(request('Explain 6*7. Return only the integer.'),call,
            lambda args:dict(ok=True,exit_code=0,stderr='',stdout='42\n'))
        self.assertEqual(len(seen),2)
        self.assertEqual(seen[1]['messages'][-1]['role'],'tool')


if __name__=='__main__':unittest.main()
