#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import copy
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from python_assist import run


def response(finish='stop', content='42', completion=10):
    return {'choices': [{'finish_reason': finish, 'message': {
        'role': 'assistant', 'content': content, 'reasoning_content': 'derive'}}],
        'usage': {'prompt_tokens': 20, 'completion_tokens': completion,
                  'total_tokens': 20 + completion}}


class PythonAssistTests(unittest.TestCase):
    def setUp(self):
        self.request = dict(model='bonsai2-27b', messages=[dict(role='user', content='Compute 6*7')],
                            reasoning_effort='medium', max_tokens=8192, temperature=0)

    def test_direct_answer_unchanged_and_no_execution(self):
        seen = []
        def call(request):
            seen.append(copy.deepcopy(request))
            return response()
        result = run(self.request, call, lambda args: self.fail('Unexpected execution'))
        self.assertEqual(result['usage']['total_tokens'], 30)
        self.assertEqual(seen[0]['reasoning_budget_tokens'], 128)
        self.assertEqual(seen[0]['max_tokens'], 512)
        self.assertEqual(len(self.request['messages']), 1)

    def test_one_tool_call_preserves_raw_result_and_charges_all(self):
        first = response('tool_calls', '', 50)
        first['choices'][0]['message']['tool_calls'] = [dict(id='call1', type='function',
            function=dict(name='python', arguments='{"code":"print(6*7)"}'))]
        seen, executed = [], []
        def call(request):
            seen.append(copy.deepcopy(request))
            return first if len(seen) == 1 else response()
        def execute(args):
            executed.append(args)
            return dict(ok=True, output='42\n')
        result = run(self.request, call, execute)
        self.assertEqual(executed, [{'code': 'print(6*7)'}])
        self.assertEqual(result['usage']['total_tokens'], 100)
        self.assertEqual(seen[1]['max_tokens'], 8142)
        self.assertNotIn('tools', seen[1])
        self.assertNotIn('reasoning_budget_tokens', seen[1])
        self.assertIn('42', seen[1]['messages'][-1]['content'])

    def test_cap_replays_original_once_with_remaining_budget(self):
        seen = []
        def call(request):
            seen.append(copy.deepcopy(request))
            return response('length', '', 512) if len(seen) == 1 else response()
        run(self.request, call, lambda args: self.fail('Unexpected execution'))
        self.assertEqual(seen[1]['messages'], self.request['messages'])
        self.assertEqual(seen[1]['max_tokens'], 7680)

    def test_unknown_cost_aborts_before_execution(self):
        bad = response('tool_calls', '')
        bad['usage'].pop('total_tokens')
        with self.assertRaises(ValueError):
            run(self.request, lambda req: bad, lambda args: self.fail('Unexpected execution'))

    def test_tool_error_is_returned_without_third_call(self):
        first = response('tool_calls', '')
        first['choices'][0]['message']['tool_calls'] = [dict(id='c', type='function',
            function=dict(name='python', arguments='{"code":"while True: pass"}'))]
        seen = []
        def call(request):
            seen.append(copy.deepcopy(request))
            return first if len(seen) == 1 else response()
        run(self.request, call, lambda args: dict(ok=False, error='Timeout'))
        self.assertEqual(len(seen), 2)
        self.assertIn('Timeout', seen[1]['messages'][-1]['content'])


if __name__ == '__main__':
    unittest.main()
