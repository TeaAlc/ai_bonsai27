#!/usr/bin/env -S python3 -B
"""Controller protocol tests; no benchmark labels or model simulations of quality."""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import copy
import unittest
from reasoning_path_judge import run, parse_judge, TOTAL_CAP


def response(text='', reasoning='', count=2, probabilities=False, offset=0):
    row = dict(finish_reason='stop', message=dict(content=text, reasoning_content=reasoning))
    if probabilities:
        top = [dict(id=index, logprob=-2-index-offset) for index in range(20)]
        row['logprobs'] = dict(content=[dict(token='x', top_logprobs=top) for _ in range(count)])
        row['finish_reason'] = 'length'
    return dict(choices=[row], usage=dict(prompt_tokens=17, completion_tokens=count, total_tokens=17+count))


class ControllerTests(unittest.TestCase):
    def exercise(self, yes_at):
        original = dict(model='bonsai2-27b', messages=[dict(role='user', content='A public task.')],
                        reasoning_effort='medium', max_tokens=TOTAL_CAP, temperature=0, seed=4711, cache_prompt=False)
        saved = copy.deepcopy(original)
        calls, judges = [], []

        def call(body, phase, path):
            calls.append((copy.deepcopy(body), phase, path))
            if phase == 'judge':
                judges.append(path)
                return response('Yes' if len(judges) == yes_at else 'No')
            prefix = body['messages'][-1].get('reasoning_content', '')
            if phase == 'finalize':
                self.assertEqual(body['continue_final_message'], 'content')
                return response('an answer', prefix)
            self.assertEqual(body['stop'], ['</think>'])
            return response(reasoning=prefix+'A reasoning segment. ', count=body['max_tokens'],
                            probabilities=True, offset=path)

        result = run(original, call)
        self.assertEqual(original, saved)
        self.assertEqual(result['usage']['total_tokens'], sum(
            attempt['response']['usage']['total_tokens'] for attempt in result['bonsai_controller']['attempts']))
        self.assertLessEqual(result['usage']['completion_tokens'], TOTAL_CAP)
        self.assertEqual(result['usage']['completion_tokens'], sum(
            attempt['response']['usage']['completion_tokens']
            for attempt in result['bonsai_controller']['attempts']))
        for body, phase, _ in calls:
            if phase == 'judge':
                self.assertEqual(body['chat_template_kwargs'], {'enable_thinking': False})
                self.assertEqual(body['max_tokens'], 8)
                self.assertEqual(body['id_slot'], 1)
            else:
                self.assertEqual(body['id_slot'], 0)
        return result['bonsai_controller'], calls

    def test_direct_positions_and_seeds(self):
        for number in (1, 2, 3):
            with self.subTest(number=number):
                info, calls = self.exercise(number)
                self.assertEqual(info['direct_attempt'], number)
                self.assertEqual(info['initial_paths'], number)
                seeds = [body['seed'] for body, phase, _ in calls if phase == 'initial']
                self.assertEqual(len(seeds), len(set(seeds)))

    def test_deepconf_selection_and_continued_yes(self):
        info, calls = self.exercise(4)
        self.assertEqual(info['selected_path'], 3)
        self.assertIsNone(info['direct_attempt'])
        self.assertEqual(info['stop_reason'], 'continued_yes')
        self.assertEqual(info['continuation_chunks'], 1)
        continuations = [(body, path) for body, phase, path in calls if phase == 'continue']
        self.assertEqual(continuations[0][0]['max_tokens'], 256)
        self.assertEqual(continuations[0][1], 3)

    def test_exhaustion_is_explicit_not_a_yes(self):
        info, calls = self.exercise(100)
        self.assertEqual(info['stop_reason'], 'continuation_limit_without_yes')
        self.assertEqual(info['continuation_chunks'], 8)
        self.assertEqual(sum(phase == 'continue' for _, phase, _ in calls), 8)

    def test_invalid_judge_and_missing_confidence(self):
        for text in ('Yes, probably', 'No.', '', 'Yes or No'):
            with self.assertRaises(ValueError):
                parse_judge(response(text))
        request = dict(model='bonsai2-27b', messages=[dict(role='user', content='Task')],
                       reasoning_effort='medium', max_tokens=TOTAL_CAP)
        with self.assertRaisesRegex(ValueError, 'top-20'):
            run(request, lambda *args: response(reasoning='trace'))
        with self.assertRaisesRegex(ValueError, 'exactly Yes or No'):
            parse_judge(response('Yes', reasoning='Unrequested reasoning.'))

    def test_natural_end_without_yes_finalizes_without_another_chunk(self):
        original = dict(model='bonsai2-27b', messages=[dict(role='user', content='A public task.')],
                        reasoning_effort='medium', max_tokens=TOTAL_CAP)
        phases = []

        def call(body, phase, path):
            phases.append(phase)
            if phase == 'judge':
                return response('No')
            prefix = body['messages'][-1].get('reasoning_content', '')
            if phase == 'finalize':
                self.assertEqual(prefix, 'A prefix. Finished reasoning.')
                return response('answer', prefix)
            if phase == 'continue':
                raw = response(reasoning=prefix+'Finished reasoning.', probabilities=True)
                raw['choices'][0]['finish_reason'] = 'stop'
                return raw
            return response(reasoning='A prefix. ', probabilities=True, offset=path)

        info = run(original, call)['bonsai_controller']
        self.assertEqual(info['stop_reason'], 'natural_end_without_yes')
        self.assertEqual(info['continuation_chunks'], 1)
        self.assertEqual(phases.count('continue'), 1)
        self.assertEqual(phases.count('judge'), 4)
        self.assertEqual(phases[-1], 'finalize')


if __name__ == '__main__':
    unittest.main()
