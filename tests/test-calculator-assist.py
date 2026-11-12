#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import copy
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'tools'))
from calculator_assist import run


def response(finish='stop', content='42', completion=10):
    return {'choices':[{'finish_reason':finish,'message':{'role':'assistant','content':content,'reasoning_content':'derive'}}],
            'usage':{'prompt_tokens':20,'completion_tokens':completion,'total_tokens':20+completion}}


class CalculatorRoundTests(unittest.TestCase):
    def setUp(self):
        self.request={'model':'bonsai2-27b','messages':[{'role':'user','content':'Compute 6*7'}],
                      'reasoning_effort':'medium','max_tokens':8192,'temperature':0}

    def test_no_tool_charged_once(self):
        seen=[]
        def call(req): seen.append(req); return response()
        result=run(self.request,call)
        self.assertEqual(len(seen),1)
        self.assertEqual(result['usage']['total_tokens'],30)
        self.assertEqual(self.request['messages'][0]['role'],'user')

    def test_tool_round_charges_all_and_preserves_result(self):
        first=response('tool_calls','',25)
        first['choices'][0]['message']['tool_calls']=[{'id':'c1','type':'function','function':{'name':'calculate','arguments':'{"tree":{"op":"mul","args":[6,7]}}'}}]
        seen=[]
        def call(req):
            seen.append(copy.deepcopy(req))
            return first if len(seen)==1 else response()
        result=run(self.request,call)
        self.assertEqual(result['usage']['total_tokens'],75)
        self.assertEqual(seen[1]['max_tokens'],8167)
        self.assertNotIn('tools',seen[1])
        self.assertIn('"exact": "42"',seen[1]['messages'][-1]['content'])
        self.assertEqual(len(result['bonsai_controller']['attempts']),2)

    def test_returned_cap_uses_remaining_budget_on_original(self):
        seen=[]
        def call(req):
            seen.append(copy.deepcopy(req)); return response('length','',2048) if len(seen)==1 else response()
        run(self.request,call)
        self.assertEqual(seen[1]['messages'],self.request['messages'])
        self.assertEqual(seen[1]['max_tokens'],6144)
        self.assertNotIn('tools',seen[1])

    def test_unknown_usage_aborts(self):
        bad=response();bad['usage'].pop('total_tokens')
        with self.assertRaises(ValueError):run(self.request,lambda req:bad)

if __name__=='__main__': unittest.main()
