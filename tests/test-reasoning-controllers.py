#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import copy
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import reasoning_controllers as controller


def response(content, finish='stop', completion=10, reasoning='Work.'):
    return {'choices': [{'finish_reason': finish, 'message': {
        'content': content, 'reasoning_content': reasoning}}],
        'usage': {'prompt_tokens': 40, 'completion_tokens': completion,
                  'total_tokens': 40 + completion}}


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.request = {'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content': 'Compute 237*419.'}],
                        'max_tokens': 8192, 'reasoning_effort': 'medium',
                        'temperature': 0, 'seed': 4711, 'cache_prompt': False}

    def test_real_costs_charged_and_exact_returned_content_not_concatenated(self):
        calls = []
        def call(body):
            calls.append(body)
            return response('993', 'length', 512) if len(calls) == 1 else response('99303', reasoning='')
        result = controller.run(self.request, 'bounded-continuation', call, 128)
        self.assertEqual([body['max_tokens'] for body in calls], [512, 7680])
        self.assertEqual(calls[1]['messages'][-1]['content'], '993')
        self.assertEqual(result['usage']['total_tokens'], 602)
        self.assertEqual(result['choices'][0]['message'], {'content': '99303', 'reasoning_content': 'Work.'})
        self.assertTrue(result['bonsai_controller']['retained_first_reasoning'])
        controller.replay(self.request, 'bounded-continuation', result, 128)
        changed = copy.deepcopy(result)
        changed['bonsai_controller']['attempts'][1]['request']['max_tokens'] += 1
        with self.assertRaises(ValueError):
            controller.replay(self.request, 'bounded-continuation', changed, 128)

    def test_ambiguous_cap_uses_original_baseline_and_stops_after_second_cap(self):
        calls = []
        def call(body):
            calls.append(body)
            return response('', 'length', body['max_tokens'])
        result = controller.run(self.request, 'bounded-continuation', call, 128)
        self.assertEqual(calls[1], self.request)
        self.assertEqual(len(calls), 2)
        self.assertEqual(result['usage']['completion_tokens'], 8704)
        self.assertEqual(result['choices'][0]['finish_reason'], 'length')

    def test_transport_unknown_or_bad_prefix_never_triggers_third_request(self):
        for scenario in ('timeout', 'usage', 'prefix'):
            calls = []
            def call(body):
                calls.append(body)
                if len(calls) == 1:
                    return response('993', 'length', 512)
                if scenario == 'timeout':
                    raise TimeoutError('unknown transport')
                returned = response('wrong prefix')
                if scenario == 'usage':
                    returned['usage']['total_tokens'] = None
                return returned
            with self.assertRaises((ValueError, TimeoutError)):
                controller.run(self.request, 'bounded-continuation', call, 128)
            self.assertEqual(len(calls), 2)


if __name__ == '__main__':
    unittest.main()
