#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import json
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from reasoning_judge import synthetic_cases, request, parse, PANEL, panel_request, panel_parse


class JudgeTests(unittest.TestCase):
    def test_independent_labels_and_pairs(self):
        cases = synthetic_cases()
        self.assertEqual(len(cases), 66)
        self.assertEqual(sum(case['contains_error'] for case in cases), 30)
        self.assertEqual(len({case['pair'] for case in cases if case['pair']}), 30)
        for case in cases:
            v = case['verification']
            if case['kind'] == 'arithmetic':
                actual = v['a'] + v['b'] != v['stated_sum']
            elif case['kind'] == 'logic':
                p, q = v['p'], v['q']
                truth = {'and': all((p, q)), 'or': any((p, q)), 'xor': sum((p, q)) == 1,
                         'implies': not (p and not q), 'not_and': not all((p, q))}[v['operation']]
                actual = truth != v['stated_truth']
            elif case['kind'] == 'constraint':
                actual = not (v['lower'] <= v['chosen'] <= v['upper'] and v['chosen'] % 2 == 0)
            else:
                actual = False
            self.assertEqual(actual, case['contains_error'])
        logic = [case for case in cases if case['kind'] == 'logic' and not case['contains_error']]
        self.assertEqual(len({case['task'] for case in logic}), 10)
        self.assertEqual(len({case['verification']['operation'] for case in logic}), 5)

    def test_labels_and_metadata_never_enter_prompt(self):
        case = synthetic_cases()[0]
        sent = request(case)
        data = json.loads(sent['messages'][-1]['content'])
        self.assertEqual(set(data), {'task', 'prefix'})
        changed = {**case, 'contains_error': not case['contains_error'],
                   'id': 'OTHER', 'pair': 'OTHER', 'verification': {'gold': 'SECRET'}}
        self.assertEqual(request(changed), sent)
        self.assertFalse(sent['chat_template_kwargs']['enable_thinking'])

    def test_strict_output_no_retries_or_coercion(self):
        def raw(text, finish='stop', reasoning=''):
            return {'choices': [{'finish_reason': finish, 'message': {
                'content': text, 'reasoning_content': reasoning}}]}
        self.assertEqual(parse(raw(' 1\n'))['score'], 1)
        for response in (raw('yes'), raw('10'), raw('0 because'), raw('1', 'length'), raw('1', reasoning='thinking')):
            self.assertFalse(parse(response)['valid'])

    def test_panel_coding_and_fixed_examples(self):
        case = synthetic_cases(7491303)[0]
        for variant in PANEL:
            body = panel_request(case, variant)
            self.assertEqual(body['messages'][-1], request(case)['messages'][-1])
            self.assertEqual({k:v for k,v in body.items() if k != 'messages'},
                             {k:v for k,v in request(case).items() if k != 'messages'})
        self.assertEqual(len(panel_request(case, 'fewshot')['messages']), 10)
        for digit in (0, 1):
            raw = {'choices': [{'finish_reason': 'stop', 'message': {'content': str(digit)}}]}
            self.assertEqual(panel_parse(raw, 'short')['score'], digit)
            self.assertEqual(panel_parse(raw, 'reversed')['score'], 1-digit)
        old = {(c['task'], c['prefix']) for c in synthetic_cases()}
        # Logical templates can recur; newly sampled numeric inputs are fresh.
        numeric = [c for c in synthetic_cases(7491303) if c['kind'] != 'logic']
        self.assertTrue(all((c['task'], c['prefix']) not in old for c in numeric))


if __name__ == '__main__':
    unittest.main()
