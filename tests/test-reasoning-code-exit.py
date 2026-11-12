#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from reasoning_code_exit import detect_code, make_detector, code_contract

class CandidateTests(unittest.TestCase):
    def text(self, code, language='python', close=True):
        return 'Considering a possible implementation. ' * 8 + '```' + language + '\n' + code + ('\n```' if close else '')

    def test_complete_candidate_not_correctness(self):
        result = detect_code(self.text('def add(a,b):\n    return a-b'))
        self.assertEqual(result['semantic_correctness'], 'unknown')
        self.assertEqual(result['function_names'], ['add'])
        self.assertIsNone(detect_code(self.text('def add(a,b):\n    return a+b'), 'answer'))

    def test_incomplete_or_stub(self):
        for code in ['def f(x):\n    pass', 'def f(x):\n    ...',
                     'def f(x):\n    "docstring"', 'def f(x):\n    raise NotImplementedError',
                     'def f(x):\n    return (x +', 'x = 1']:
            self.assertIsNone(detect_code(self.text(code)), code)
        self.assertIsNone(detect_code(self.text('def f(x):\n    return x', close=False)))
        self.assertIsNone(detect_code(self.text('def f(x):\n    return x', language='text')))

    def test_public_contract(self):
        request = {'messages': [{'role': 'user', 'content': 'Complete this Python function.\n\ndef requested(x):\n    "doc"'}]}
        detector = make_detector(request)
        self.assertIsNotNone(detector(self.text('def requested(x):\n    return x')))
        self.assertIsNone(detector(self.text('def helper(x):\n    return x')))
        self.assertIsNone(make_detector({'messages': [{'role': 'user', 'content': 'Explain this theorem.'}]})(self.text('def f(x):\n    return x')))
        self.assertIsNone(code_contract({'messages': [{'role': 'user', 'content': 'Complete this Python function.\ndef a(): pass\ndef b(): pass'}]}))

    def test_no_execution_and_short_prefix(self):
        self.assertIsNotNone(detect_code(self.text('raise RuntimeError("must never execute")\ndef f(x):\n    return x')))
        self.assertIsNone(detect_code('```python\ndef f(x):\n    return x\n```'))

if __name__ == '__main__':
    unittest.main()
