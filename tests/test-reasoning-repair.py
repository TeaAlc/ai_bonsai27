#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import json
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from reasoning_repair import cases, judge_request, critique_request, critique_parse, continuation_request, grade


class RepairTests(unittest.TestCase):
    def test_fixed_balanced_fresh_cases(self):
        values = cases()
        self.assertEqual(len(values), 15)
        self.assertEqual(sum(c['contains_error'] for c in values), 6)
        self.assertEqual(sum(c['kind']=='tentative' for c in values), 3)
        for case in values:
            changed = {**case, 'expected':'SECRET', 'verification':{}, 'contains_error':None, 'id':'SECRET'}
            self.assertEqual(judge_request(case), judge_request(changed))
            self.assertEqual(critique_request(case), critique_request(changed))
            for arm in ('unchanged', 'generic', 'specific'):
                self.assertEqual(continuation_request(case, arm, 'Check sum.'),
                                 continuation_request(changed, arm, 'Check sum.'))

    def test_prefix_is_preserved_and_only_unverified_note_appended(self):
        case = cases()[0]
        for arm, note in (('unchanged',None), ('generic',None), ('specific','Recompute the stated sum.')):
            body = continuation_request(case, arm, note)
            prefix = json.loads(body['messages'][-1]['content'])['partial_reasoning']
            self.assertTrue(prefix.startswith(case['prefix']))
            if arm == 'specific':
                self.assertIn('may be mistaken', prefix)
                self.assertTrue(prefix.endswith(note))
        self.assertEqual(continuation_request(case,'specific'), continuation_request(case,'unchanged'))

    def test_critique_limits_and_independent_answer_contract(self):
        def raw(text, finish='stop', reasoning='Brief work'):
            return {'choices':[{'finish_reason':finish,'message':{'content':text,'reasoning_content':reasoning}}]}
        self.assertIsNone(critique_parse(raw('NONE',reasoning=''))['note'])
        self.assertFalse(critique_parse(raw('word '*16,reasoning=''))['valid'])
        self.assertFalse(critique_parse(raw('Error',finish='length',reasoning=''))['valid'])
        self.assertFalse(critique_parse(raw('Wrong </think> delimiter.',reasoning=''))['valid'])
        for case in cases():
            if case['kind']=='constraint':
                x=case['verification']['lower']
                answer=f'{x},{x*x}'
            else:
                answer=str(case['expected'])
            self.assertTrue(grade(case,raw(answer))['passed'])
            self.assertFalse(grade(case,raw(answer,finish='length'))['passed'])
            self.assertFalse(grade(case,raw('invalid'))['passed'])


if __name__ == '__main__':
    unittest.main()
