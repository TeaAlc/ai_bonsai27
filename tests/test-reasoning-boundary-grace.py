import sys
sys.dont_write_bytecode = True
import copy
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import reasoning_boundary_grace as candidate


class BoundaryGraceTests(unittest.TestCase):
    def setUp(self):
        self.request = dict(model='bonsai2-27b', messages=[dict(role='user',
            content='Implement def identity(x): returning x.')], reasoning_effort='medium',
            max_tokens=8192, temperature=0, seed=4711, cache_prompt=True)

    def response(self, finish='stop', content='def identity(x): return x', tokens=30):
        return dict(choices=[dict(finish_reason=finish, message=dict(content=content,
            reasoning_content='The implementation returns its argument.'))],
            usage=dict(prompt_tokens=11, completion_tokens=tokens, total_tokens=11+tokens),
            reasoning_control_stats=dict(accepted_reasoning_tokens_including_prefill=8,
                boundary_positions=1, accepted_marker_tokens=0), timings=dict(predicted_ms=123))

    def execute(self, responses):
        calls = []
        def call(body):
            calls.append(copy.deepcopy(body))
            item = responses[len(calls)-1]
            if isinstance(item, Exception): raise item
            return copy.deepcopy(item)
        return calls, call

    def test_exact_first_request_and_natural_short_stop(self):
        original = copy.deepcopy(self.request)
        calls, call = self.execute([self.response(tokens=8)])
        result = candidate.run(self.request, call)
        expected = copy.deepcopy(original)
        expected.update(candidate.SETTINGS, max_tokens=512)
        self.assertEqual(calls, [expected])
        self.assertEqual(self.request, original)
        self.assertEqual(result['usage']['completion_tokens'], 8)
        self.assertNotIn('timings', result)

    def test_two_caps_charge_all_and_never_third_attempt(self):
        calls, call = self.execute([self.response('length', tokens=512),
                                    self.response('length', tokens=8192)])
        result = candidate.run(self.request, call)
        self.assertEqual(calls[1], self.request)
        self.assertEqual(len(calls), 2)
        self.assertEqual(result['usage']['completion_tokens'], 8704)
        self.assertEqual(result['usage']['prompt_tokens'], 22)
        self.assertEqual(result['choices'][0]['finish_reason'], 'length')
        self.assertIsNone(result['usage']['completion_tokens_details']['reasoning_tokens'])
        candidate.replay(self.request, result)

    def test_unsafe_returns_never_start_retry(self):
        bad = [RuntimeError('Transport disconnected')]
        for value in (None, True, -1):
            row = self.response('length')
            row['usage']['completion_tokens'] = value
            bad.append(row)
        for mutate in ('usage', 'diagnostics', 'finish', 'sum'):
            row = self.response('length')
            if mutate == 'usage': row.pop('usage')
            if mutate == 'diagnostics': row.pop('reasoning_control_stats')
            if mutate == 'finish': row['choices'][0]['finish_reason'] = 'error'
            if mutate == 'sum': row['usage']['total_tokens'] += 1
            bad.append(row)
        for stats in ({}, {'enabled':True}, dict(accepted_reasoning_tokens_including_prefill=1,
                boundary_positions=2, accepted_marker_tokens=0)):
            row=self.response('length')
            row['reasoning_control_stats']=stats
            bad.append(row)
        for row in bad:
            with self.subTest(row=row):
                calls, call = self.execute([row])
                with self.assertRaises((ValueError, RuntimeError)):
                    candidate.run(self.request, call)
                self.assertEqual(len(calls), 1)

    def test_public_risk_replays_unmodified_outer_request(self):
        calls, call = self.execute([self.response(content='```python\ndef identity(x): return x'),
                                    self.response(tokens=140)])
        result = candidate.run(self.request, call)
        self.assertEqual(calls[1], self.request)
        self.assertEqual(result['usage']['completion_tokens'], 170)
        self.assertEqual(result['choices'][0]['message']['content'], 'def identity(x): return x')

    def test_public_calendar_bypass_needs_no_native_diagnostics(self):
        self.request['messages'][0]['content']='How many days between 01/02/2024 and 03/04/2024?'
        row=self.response()
        del row['reasoning_control_stats']
        calls,call=self.execute([row])
        candidate.run(self.request,call)
        self.assertEqual(calls,[self.request])

    def test_settings_do_not_alias_saved_events(self):
        calls,call=self.execute([self.response()])
        result=candidate.run(self.request,call)
        saved=copy.deepcopy(result)
        original=candidate.SETTINGS['reasoning_end_margin']
        try:
            candidate.SETTINGS['reasoning_end_margin']=17.0
            self.assertEqual(result,saved)
        finally:
            candidate.SETTINGS['reasoning_end_margin']=original

    def test_empty_stop_does_not_silently_add_new_rescue_policy(self):
        calls,call=self.execute([self.response(content='')])
        result=candidate.run(self.request,call)
        self.assertEqual(len(calls),1)
        self.assertEqual(result['choices'][0]['message']['content'],'')
        self.assertFalse(result['bonsai_controller']['events'][1]['normal'])

    def test_replay_rejects_tampering(self):
        calls, call = self.execute([self.response('length', tokens=512), self.response()])
        result = candidate.run(self.request, call)
        for field in ('request', 'usage', 'answer', 'event', 'version', 'extra', 'missing'):
            changed = copy.deepcopy(result)
            control = changed['bonsai_controller']
            if field == 'request': control['attempts'][1]['request']['seed'] += 1
            if field == 'usage': changed['usage']['completion_tokens'] += 1
            if field == 'answer': changed['choices'][0]['message']['content'] = 'False'
            if field == 'event': control['events'][0]['eligible'] = False
            if field == 'version': control['boundary_grace_version'] += 1
            if field == 'extra': control['attempts'].append(copy.deepcopy(control['attempts'][-1]))
            if field == 'missing': control['attempts'].pop()
            with self.subTest(field=field):
                with self.assertRaises((ValueError, StopIteration)):
                    candidate.replay(self.request, changed)


if __name__ == '__main__': unittest.main()
