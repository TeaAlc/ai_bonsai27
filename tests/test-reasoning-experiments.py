#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'tools'))
import reasoning_experiments as experiment
import reasoning_variants as previous
from reasoning_policy import apply_policy


def request(text='Evaluate: True and not False'):
    return {'model':'bonsai2-27b', 'messages':[{'role':'user','content':text}],
            'reasoning_effort':'medium','max_tokens':8192,'temperature':0,'seed':4711,'cache_prompt':False}


def response(text='True'):
    return {'choices':[{'finish_reason':'stop','message':{'reasoning_content':'Check.', 'content':text}}],
            'usage':{'prompt_tokens':10,'completion_tokens':5,'total_tokens':15}}


class ExperimentTests(unittest.TestCase):
    def test_exactly_one_changed_factor_and_preserved_date_bypass(self):
        for value in (request(), request('Dates: 01/01/2026 and 01/02/2026.')):
            old,task,eligible = previous.plan(value,'routed-delimiter',128)
            new,new_task,new_eligible = experiment.plan(value,'compact-delimiter',128)
            self.assertEqual((task,eligible),(new_task,new_eligible))
            self.assertEqual(new, apply_policy(old,'compact') if eligible else old)
            self.assertEqual(value['messages'][0]['role'],'user')

    def test_real_attempts_are_recorded_and_replay_is_exact(self):
        calls = []
        def call(body):
            calls.append(body)
            return response('False' if len(calls)==1 else 'True')
        value = request()
        result = experiment.run(value,'compact-delimiter',call,128)
        self.assertEqual(len(calls),2)
        self.assertEqual(calls[-1],value)
        self.assertEqual([a['request'] for a in result['bonsai_controller']['attempts']],calls)
        self.assertEqual(result['usage']['total_tokens'],30)
        self.assertEqual(experiment.replay(value,'compact-delimiter',result,128),result)

    def test_old_variants_delegate_without_changing_transcript(self):
        value=request()
        self.assertEqual(experiment.run(value,'routed-delimiter',lambda _:response(),128),
                         previous.run(value,'routed-delimiter',lambda _:response(),128))


if __name__=='__main__':
    unittest.main()
