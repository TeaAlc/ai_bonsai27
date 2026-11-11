#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from reasoning_code_examples import extract_examples


def prompt(examples, name='example'):
    return 'Complete this function.\n\ndef ' + name + '(x):\n    """\n' + examples + '\n    """\n'


class PublicExampleTests(unittest.TestCase):
    def test_literals_and_source_binding(self):
        result = extract_examples(prompt('    >>> example([1, -2])\n    [1, 2]'))
        self.assertEqual(result['status'], 'supported')
        self.assertEqual(result['examples'][0]['assertion'], 'assert example([1, -2]) == [1, 2]')
        self.assertEqual(len(result['prompt_sha256']), 64)
        self.assertEqual(result['function_prompt_line'], 3)

    def test_hostile_and_unrelated_expressions_are_never_executed(self):
        for source in ('other(1)', 'example(open("/tmp/side-effect"))',
                       'example.__call__(1)', 'example(*[1])',
                       'example(**{"x": 1})', '__import__("os").system("false")'):
            result = extract_examples(prompt('    >>> ' + source + '\n    1'))
            self.assertEqual(result['status'], 'unsupported')
            self.assertEqual(result['examples'], [])

    def test_unsupported_output_is_not_a_failure_or_pass(self):
        for expected in ('0.1', '<object at 0x00>', 'set()', '[x for x in range(5)]'):
            result = extract_examples(prompt('    >>> example(1)\n    ' + expected))
            self.assertEqual(result['status'], 'unsupported')
        self.assertEqual(extract_examples(prompt('Plain text example(1) = 2'))['status'], 'unsupported')

    def test_bounds_and_mixed_coverage(self):
        examples = ('    >>> example(1)\n    2\n'
                    '    >>> example(1.5)\n    3\n')
        result = extract_examples(prompt(examples))
        self.assertEqual(result['status'], 'supported_subset')
        self.assertEqual(len(result['examples']), 1)
        self.assertEqual(result['unsupported_examples'], 1)
        self.assertEqual(extract_examples('x' * 65537)['status'], 'unsupported')
        self.assertEqual(extract_examples(prompt('    >>> example(1)\n    2\n' * 9))['examples'], [])


if __name__ == '__main__':
    unittest.main()
