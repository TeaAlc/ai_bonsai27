#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from router_feasibility import oracle
from make_router_fixtures import generate
from reasoning_synthetic import make_request, settings
from strategic_reasoning import plan


def row(name, arm, passed, cost, normal=True, warmup=False):
    return dict(id=name, arm=arm, passed=passed, normal=normal, warmup=warmup,
        usage=dict(prompt_tokens=10, completion_tokens=cost-10, total_tokens=cost))


class OracleTests(unittest.TestCase):
    def test_router_budget_is_controller_metadata(self):
        _, option = settings('router-endpoints')[1]
        request = make_request(dict(prompt='Compute 37 + 42.'), option)
        self.assertNotIn('budget', request)
        self.assertNotIn('controller', request)
        first, _, _ = plan(request, option['controller'], option['budget'])
        self.assertEqual(first['reasoning_budget_tokens'],32)
        self.assertEqual(first['max_tokens'],8192)

    def test_cannot_save_by_losing_a_correct_answer(self):
        result = oracle([row('a','baseline',True,100), row('a','cheap32',False,20),
                         row('b','baseline',True,100), row('b','cheap32',True,40)])
        self.assertEqual(result['counterfactual_oracle_tokens'], 140)
        self.assertFalse(result['training_endpoint_bound_feasible'])

    def test_cannot_choose_capped_or_more_expensive_answer(self):
        result = oracle([row('a','baseline',True,100), row('a','cheap32',True,20,False),
                         row('b','baseline',True,100), row('b','cheap32',True,150)])
        self.assertEqual(result['counterfactual_oracle_tokens'], 200)

    def test_missing_unknown_duplicate_costs_fail(self):
        base, cheap = row('a','baseline',True,100), row('a','cheap32',True,20)
        for rows in ([], [base], [base,cheap,cheap]):
            with self.assertRaises(ValueError):
                oracle(rows)
        cheap['usage']['total_tokens'] = None
        with self.assertRaises(ValueError):
            oracle([base,cheap])

    def test_families_do_not_cross_partitions(self):
        cases, families = generate(), {}
        for case in cases:
            families.setdefault(case['template_family'],set()).add(case['partition'])
        self.assertEqual(len(cases),48)
        self.assertEqual(len(families),12)
        self.assertTrue(all(len(partitions)==1 for partitions in families.values()))
        self.assertEqual({group:sum(c['partition']==group for c in cases) for group in
            ('train','calibration','test')},dict(train=24,calibration=12,test=12))


if __name__ == '__main__':
    unittest.main()
