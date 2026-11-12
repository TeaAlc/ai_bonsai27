#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from exact_calculator import calculate, invoke, CalculationError


def node(op, *args):
    return {'op': op, 'args': list(args)}


class CalculatorTests(unittest.TestCase):
    def test_exact_rational_and_combinatorics(self):
        self.assertEqual(calculate(node('add', node('div', 1, 3), node('div', 1, 6)))['exact'], '1/2')
        self.assertEqual(calculate(node('choose', 30, 4))['exact'], '27405')
        self.assertEqual(calculate(node('mod', node('pow', 13, 57), 97))['exact'], '19')
        self.assertEqual(calculate(node('gcd', -84, 126))['exact'], '42')

    def test_rejects_non_arithmetic_and_invalid_operations(self):
        for tree in (True, 1.5, '1+2', {}, {'op': 'import', 'args': []},
                     {'op': 'add', 'args': [1, 2], 'extra': 3},
                     node('div', 1, 0), node('mod', 7, 0),
                     node('pow', 2, -1), node('choose', 5, 6),
                     node('gcd', node('div', 1, 2), 3)):
            with self.subTest(tree=tree), self.assertRaises(CalculationError):
                calculate(tree)

    def test_resource_bounds_before_large_operations(self):
        for tree in (1 << 4096, node('pow', 2, 10**9), node('pow', 1 << 1000, 1000),
                     node('choose', 10**8, 2)):
            with self.assertRaises(CalculationError):
                calculate(tree)
        deep = 1
        for _ in range(14):
            deep = node('neg', deep)
        with self.assertRaises(CalculationError):
            calculate(deep)
        wide = 1
        for _ in range(7):
            wide = node('add', wide, wide)
        with self.assertRaises(CalculationError):
            calculate(wide)

    def test_tool_errors_are_explicit(self):
        self.assertFalse(invoke({'tree': node('div', 1, 0)})['ok'])
        self.assertFalse(invoke({'tree': 2, 'answer': 3})['ok'])
        self.assertEqual(invoke({'tree': node('sub', 8, 3)})['exact'], '5')


if __name__ == '__main__':
    unittest.main()
