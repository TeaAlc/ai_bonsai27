#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import copy
import json
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from reasoning_success_probe import observable_case, request, parse, summarize


class SuccessTests(unittest.TestCase):
    def test_observable_fields_and_unicode_prefix(self):
        body = {'messages': [{'role': 'user', 'content': 'Task'}], 'reasoning_effort': 'medium',
                'max_tokens': 8192, 'temperature': 0, 'seed': 4711,
                'reasoning_budget_tokens': 128, 'reasoning_budget_message': ''}
        case = observable_case(body, 'ä' * 300)
        self.assertEqual(len(case['observed_reasoning_prefix']), 256)
        self.assertEqual(case['configuration']['reasoning_budget_message'], '')
        altered = {**case, 'outcome': False, 'id': 'SECRET', 'reference_answer': 'SECRET'}
        for variant in ('task', 'prefix'):
            self.assertEqual(request(case, variant), request(altered, variant))
            data = json.loads(request(case, variant)['messages'][-1]['content'])
            self.assertEqual('observed_reasoning_prefix' in data, variant == 'prefix')
        baseline = copy.deepcopy(body)
        baseline.pop('reasoning_budget_tokens')
        baseline.pop('reasoning_budget_message')
        self.assertIsNone(observable_case(baseline, '')['configuration']['reasoning_budget_tokens'])

    def test_strict_probability_integer(self):
        def raw(text, finish='stop', reasoning=''):
            return {'choices':[{'finish_reason':finish, 'message':{'content':text, 'reasoning_content':reasoning}}]}
        for score in range(11):
            self.assertEqual(parse(raw(str(score)), 'prefix')['score'], score)
        for value in ('11', '-1', '0.8', '8/10', 'sure', '01'):
            self.assertFalse(parse(raw(value), 'task')['valid'])
        self.assertFalse(parse(raw('8', 'length'), 'task')['valid'])
        self.assertFalse(parse(raw('8', reasoning='Reason'), 'task')['valid'])

    def test_auc_direction_ties_and_retrospective_reference(self):
        def row(score, outcome):
            return {'valid':True, 'score':score, 'outcome':outcome, 'seconds':1,
                    'usage':{'prompt_tokens':10, 'completion_tokens':2, 'total_tokens':12}}
        result = summarize([row(9, True), row(5, True), row(5, False), row(0, False)])
        self.assertEqual(result['auroc_higher_predicts_success'], .875)
        self.assertAlmostEqual(result['brier'], .1275)
        self.assertEqual(result['retrospective_constant_prevalence_brier'], .25)
        self.assertEqual(result['usage']['total_tokens'], 48)
        self.assertIsNone(summarize([row(10, True)])['auroc_higher_predicts_success'])


if __name__ == '__main__':
    unittest.main()
