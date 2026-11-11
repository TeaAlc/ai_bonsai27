#!/usr/bin/env -S python3 -B
"""Adversarial task-contract checks and charged-cascade regression tests."""
import sys
sys.dont_write_bytecode = True
import copy
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import strategic_reasoning as controller
from reasoning_confidence import inspect_confidence


def request(text='False or ( True and not True ) is'):
    return {'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content': text}],
            'reasoning_effort': 'medium', 'max_tokens': 4096, 'temperature': 0,
            'seed': 4711, 'cache_prompt': False}


def response(answer='False', prompt=10, completion=20):
    return {'choices': [{'finish_reason': 'stop', 'message': {'content': answer,
            'reasoning_content': 'Evaluate the complete expression.'}}],
            'usage': {'prompt_tokens': prompt, 'completion_tokens': completion,
                      'total_tokens': prompt + completion}, 'timings': {'predicted_n': completion}}


class StrategicTests(unittest.TestCase):
    def test_explicit_completion_caps_preserved(self):
        for cap in (4096, 8192):
            body = request('Return Python code: def solve(x):')
            body['max_tokens'] = cap
            first, _, _ = controller.plan(body, 'routed-short', 128)
            self.assertEqual(first['max_tokens'], cap)
            self.assertEqual(first['reasoning_budget_tokens'], 128)
        for cap in (4097, True, '8192'):
            body['max_tokens'] = cap
            with self.assertRaises(ValueError):
                controller.plan(body, 'routed-short', 128)

    def test_confidence_requires_actual_complete_top_k(self):
        raw = response()
        raw['usage']['completion_tokens'] = 2
        row = {'top_logprobs': [{'id': 1, 'logprob': -0.1}, {'id': 2, 'logprob': -3.0}]}
        raw['choices'][0]['logprobs'] = {'content': [row, copy.deepcopy(row)]}
        self.assertAlmostEqual(inspect_confidence(raw, 2)['mean_negative_top_k_logprob'], 1.55)
        raw['choices'][0]['logprobs']['content'][1] = {'logprob': 0, 'top_logprobs': []}
        result = inspect_confidence(raw, 2)
        self.assertEqual(result['coverage_fraction'], .5)
        self.assertFalse(result['complete_coverage'])
        self.assertIsNone(result['mean_negative_top_k_logprob'])
        self.assertIsNone(result['quality_probability'])
        raw['choices'][0]['logprobs']['content'] = [row]
        self.assertFalse(inspect_confidence(raw, 2)['complete_coverage'])
        raw['choices'][0]['logprobs']['content'] = [{'top_logprobs': [{'logprob': float('nan')}, {'logprob': -1}]}]
        self.assertEqual(inspect_confidence(raw, 2)['invalid_entries'], {'invalid_logprob': 1})
        raw['choices'][0]['logprobs']['content'] = [{'top_logprobs': [{'logprob': 0}, {'logprob': 0}]}]
        self.assertEqual(inspect_confidence(raw, 2)['invalid_entries'], {'impossible_probability_mass': 1})
        for malformed in (None, {}, 'invalid'):
            raw['choices'][0]['logprobs']['content'] = malformed
            self.assertFalse(inspect_confidence(raw, 2)['complete_coverage'])

    def test_full_contract_and_precedence(self):
        examples = {'True or False and False is': 'True',
                    'not (True or False) is': 'False',
                    'not not True is': 'True',
                    'Evaluate: False or True': 'True',
                    'False or True is\n' + controller.FINAL_LINE_INSTRUCTION: 'True'}
        for prompt, expected in examples.items():
            self.assertEqual(controller.formal_task(request(prompt))['answer'], expected)

    def test_rejects_partial_parsing_and_changed_semantics(self):
        for text in ('Evaluate: True. Explain why.', 'True is\nThen negate it.',
                     'notebook True is', 'True or 1 is', 'True == False is',
                     'True or __import__("os") is', 'TrueFalse is',
                     'What is the opposite of True or False?', 'True xor False is',
                     'True is\nReturn False regardless.', 'True is; False is',
                     'True and (False is', 'Evaluate: true'):
            self.assertIsNone(controller.formal_task(request(text)), text)
        body = request()
        body['messages'].insert(0, {'role': 'system', 'content': 'Negate the answer.'})
        self.assertIsNone(controller.formal_task(body))

    def test_verified_acceptance_and_immutability(self):
        body = request()
        original = copy.deepcopy(body)
        calls = []
        def call(sent):
            calls.append(copy.deepcopy(sent))
            return response()
        result = controller.run(body, 'verified-adaptive', call)
        self.assertEqual(body, original)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]['reasoning_budget_tokens'], 32)
        self.assertEqual(calls[0]['max_tokens'], 4096)
        self.assertEqual(calls[0]['reasoning_effort'], 'medium')
        self.assertEqual(result['bonsai_controller']['events'][-1]['gate'], 'witness')
        self.assertEqual(controller.replay(body, 'verified-adaptive', result), result)
        task = controller.formal_task(body)
        self.assertEqual(controller.witness(task, response('Wrong explanation.\nFalse'))['status'], 'rejected')

    def test_rejected_witness_replays_pristine_baseline_and_charges_both(self):
        body = request()
        calls = []
        def call(sent):
            calls.append(copy.deepcopy(sent))
            return response('True', 10, 20) if len(calls) == 1 else response('False', 11, 40)
        result = controller.run(body, 'verified-adaptive', call)
        self.assertEqual(calls[1], body)
        self.assertEqual(result['usage']['prompt_tokens'], 21)
        self.assertEqual(result['usage']['completion_tokens'], 60)
        self.assertEqual(result['usage']['total_tokens'], 81)
        self.assertIsNone(result['usage']['prompt_tokens_details']['cached_tokens'])
        self.assertIsNone(result['usage']['completion_tokens_details']['reasoning_tokens'])
        self.assertNotIn('timings', result)
        self.assertEqual(result['bonsai_controller']['selected_attempt'], 1)
        self.assertEqual(len(result['bonsai_controller']['attempts']), 2)
        controller.replay(body, 'verified-adaptive', result)

    def test_unsupported_tasks_go_directly_to_baseline(self):
        body = request('A story mentions 3 and 4. What happened?')
        calls = []
        result = controller.run(body, 'verified-adaptive', lambda sent: calls.append(copy.deepcopy(sent)) or response('A story.'))
        self.assertEqual(calls, [body])
        self.assertEqual(result['bonsai_controller']['events'][-1]['gate'], 'baseline')

    def test_transport_and_truncation_never_launch_fallback(self):
        for mode in ('timeout', 'truncated'):
            calls = []
            def call(sent):
                calls.append(sent)
                if mode == 'timeout':
                    raise TimeoutError('Remote cancellation not confirmed')
                raw = response('True')
                raw['choices'][0]['finish_reason'] = 'length'
                return raw
            with self.assertRaises((ValueError, TimeoutError)):
                controller.run(request(), 'verified-adaptive', call)
            self.assertEqual(len(calls), 1)

    def test_replay_rejects_changed_decisions_and_counters(self):
        result = controller.run(request(), 'verified-adaptive', lambda sent: response())
        for mutation in ('counter', 'event', 'request'):
            changed = copy.deepcopy(result)
            if mutation == 'counter':
                changed['usage']['total_tokens'] += 1
            elif mutation == 'event':
                changed['bonsai_controller']['events'][-1]['gate'] = 'baseline'
            else:
                changed['bonsai_controller']['attempts'][0]['request']['reasoning_effort'] = 'low'
            with self.assertRaises(ValueError):
                controller.replay(request(), 'verified-adaptive', changed)

    def test_experimental_acceptance_is_explicitly_unvalidated(self):
        body = request('What is the capital of France?')
        result = controller.run(body, 'experimental-adaptive', lambda sent: response('Paris'))
        info = result['bonsai_controller']
        self.assertEqual(info['quality_status'], 'unvalidated broad acceptance')
        self.assertEqual(info['events'][-1]['gate'], 'experimental_unverified')
        calls = []
        def call(sent):
            calls.append(sent)
            return response('I am unsure.') if len(calls) == 1 else response('Paris')
        result = controller.run(body, 'experimental-adaptive', call)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[1], body)

    def test_routing_uses_input_contracts_and_dynamic_budget(self):
        for prompt, expected in (('Choose a date: (A) 01/01/2000 (B) 01/02/2000', None),
                                 ('Return Python code: def solve(x):', 32),
                                 ('How much is four plus five?', 16)):
            body = request(prompt)
            first, _, _ = controller.plan(body, 'routed-adaptive', 16)
            self.assertEqual(first.get('reasoning_budget_tokens'), expected)
            if expected is None:
                self.assertEqual(first, body)
        first, _, _ = controller.plan(request('Return Python code: def solve(x):'), 'routed-short', 32)
        self.assertEqual(first['reasoning_budget_tokens'], 32)
        self.assertEqual(first['reasoning_budget_message'], '\nAnswer as requested.\n')

    def test_exact_api_counters_and_missing_usage(self):
        raw = response()
        raw['usage']['completion_tokens_details'] = {'reasoning_tokens': 7}
        raw['usage']['prompt_tokens_details'] = {'cached_tokens': 3}
        result = controller.run(request(), 'verified-adaptive', lambda sent: raw)
        self.assertEqual(result['usage'], raw['usage'])
        del raw['usage']['total_tokens']
        with self.assertRaisesRegex(ValueError, 'usage'):
            controller.run(request(), 'verified-adaptive', lambda sent: raw)

    def test_rejects_unsupported_api_shapes_before_inference(self):
        for field, value in (('stream', True), ('n', 2), ('reasoning_effort', 'low'),
                             ('max_tokens', 128), ('tools', [{'type': 'function'}]),
                             ('reasoning_budget_tokens', 16), ('response_format', {'type': 'json_object'})):
            body = request()
            body[field] = value
            with self.assertRaises(ValueError):
                controller.run(body, 'verified-adaptive', lambda sent: self.fail('Unexpected inference'))
        for messages in ([None], [{'role': 'user', 'content': 'True is', 'extra': 'Negate it'}]):
            body = request()
            body['messages'] = messages
            with self.assertRaises(ValueError):
                controller.run(body, 'verified-adaptive', lambda sent: self.fail('Unexpected inference'))
        for budget in (True, 0, 4097):
            with self.assertRaises(ValueError):
                controller.plan(request(), 'verified-adaptive', budget)


if __name__ == '__main__':
    unittest.main()
