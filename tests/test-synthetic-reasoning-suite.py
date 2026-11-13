#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import copy
import ast
import json
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from synthetic_reasoning_suite import FIXTURE, validate, requests, blinded_packet


class SyntheticSuiteTests(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads(FIXTURE.read_text())

    def test_balanced_independent_tasks(self):
        cases = validate(self.fixture)
        original = json.loads(FIXTURE.with_name('stratified120.json').read_text())
        self.assertFalse({row['id'] for row in original['cases']} & {row['id'] for row in cases})
        self.assertFalse({row['prompt'] for row in original['cases']} & {row['prompt'] for row in cases})
        for tier in ('easy','hard'):
            self.assertEqual(sum(row['difficulty'] == tier for row in cases), 30)

    def test_private_evaluation_never_reaches_request(self):
        issued = requests(self.fixture, 256)
        self.assertEqual(len(issued), 60)
        for cap in (True, -1, 0, 9000):
            with self.assertRaises(ValueError):requests(self.fixture, cap)
        for case, row in zip(self.fixture['cases'], issued):
            self.assertEqual(row['request']['messages'], [{'role':'user','content':case['prompt']}])
            self.assertEqual(row['request']['max_tokens'], 256)
            self.assertEqual(set(row), {'case_id','request'})
            self.assertNotIn('evaluation', row['request'])
            self.assertNotIn('diagnostic', row['request'])

    def test_warmups_are_separate_and_cover_each_shape(self):
        warmups = requests(self.fixture, warmup=True)
        self.assertEqual(len(warmups), 6)
        self.assertFalse({row['case_id'] for row in warmups} &
                         {row['case_id'] for row in requests(self.fixture)})
        for case, row in zip(self.fixture['excluded_warmups'], warmups):
            self.assertEqual(row['request']['messages'], [{'role':'user','content':case['prompt']}])
        changed = copy.deepcopy(self.fixture)
        changed['excluded_warmups'][0]['prompt'] = changed['cases'][0]['prompt']
        with self.assertRaises(ValueError):validate(changed)

    def test_blind_review_hides_identity_and_starts_unscored(self):
        case = next(row for row in self.fixture['cases'] if row['domain'] == 'proof')
        answers = [{'response_id':'secret-policy-A','case_id':case['id'],'answer':'Sample proof.'},
                   {'response_id':'secret-policy-B','case_id':case['id'],'answer':'Other proof.'}]
        packet, key = blinded_packet(self.fixture, answers)
        self.assertEqual(len(packet), 2)
        self.assertNotIn('secret-policy', json.dumps(packet))
        self.assertTrue(all(row['quality'] is None for row in packet))
        self.assertEqual({row['response_id'] for row in key}, {'secret-policy-A','secret-policy-B'})
        self.assertEqual({row['answer_sha256'] for row in packet}, {row['answer_sha256'] for row in key})
        with self.assertRaises(ValueError):
            blinded_packet(self.fixture, answers + answers)

    def test_reference_programs_cover_exactly_the_software_cases(self):
        references = json.loads(FIXTURE.with_name('synthetic-reference-code.json').read_text())
        self.assertEqual({row['case_id'] for row in references},
                         {row['id'] for row in self.fixture['cases'] if row['domain'] == 'software'})
        self.assertEqual(len(references), 20)
        for row in references:
            ast.parse(row['answer'])

    def test_unbalanced_or_keyword_grading_is_rejected(self):
        changed = copy.deepcopy(self.fixture)
        changed['cases'][0]['difficulty'] = 'hard'
        with self.assertRaises(ValueError):validate(changed)
        changed = copy.deepcopy(self.fixture)
        changed['cases'][0]['evaluation']['kind'] = 'keyword'
        with self.assertRaises(ValueError):validate(changed)


if __name__ == '__main__':
    unittest.main()
