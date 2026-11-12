#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import unittest
import tempfile
import json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from reasoning_statistics import paired, distribution, gpu_summary, matched_outer_requests, attempt_summary


class StatisticsTests(unittest.TestCase):
    def rows(self):
        return {str(i): ({'case_id': str(i), 'difficulty': ('easy', 'medium', 'hard')[i % 3],
                         'completion_tokens': 100, 'seconds': 2, 'passed': True}, None)
                for i in range(60)}

    def test_identity_and_constant_saving(self):
        original = self.rows()
        identical = paired(original, original, 100)
        self.assertEqual(identical['completion_reduction'], 0)
        self.assertEqual(identical['bootstrap']['intervals']['completion_reduction'], [0, 0])
        smaller = {key: ({**row, 'completion_tokens': 90, 'seconds': 1}, request)
                   for key, (row, request) in original.items()}
        result = paired(original, smaller, 100)
        self.assertAlmostEqual(result['completion_reduction'], .1)
        self.assertEqual(result['time_reduction'], .5)
        self.assertEqual(result['exact_mcnemar_two_sided_p'], 1)

    def test_losses_and_exact_discordant_test(self):
        original = self.rows()
        changed = self.rows()
        for key in ('0', '1', '2', '3', '4', '5'):
            changed[key][0]['passed'] = False
        result = paired(original, changed, 100)
        self.assertEqual(len(result['paired_losses']), 6)
        self.assertEqual(result['accuracy_difference_percentage_points'], -10)
        self.assertEqual(result['exact_mcnemar_two_sided_p'], .03125)
        self.assertIsNone(result['zero_paired_loss_one_sided_95pct_iid_upper'])

    def test_unmatched_ids_rejected(self):
        changed = self.rows()
        del changed['0']
        with self.assertRaises(ValueError):
            paired(self.rows(), changed, 100)

    def test_request_contract_rejects_changed_cache_or_messages(self):
        left = {'task': ({}, {'cache_prompt': True, 'messages': [{'content': 'original'}]})}
        self.assertTrue(matched_outer_requests(left, left)['exact_original_outer_requests'])
        for request in ({'cache_prompt': False, 'messages': [{'content': 'original'}]},
                        {'cache_prompt': True, 'messages': [{'content': 'changed'}]}):
            with self.assertRaises(ValueError):
                matched_outer_requests(left, {'task': ({}, request)})

    def test_counter_ratios_are_weighted_and_unknown_is_null(self):
        calls = [{'completion_tokens': 10, 'prompt_tokens': 100, 'cached_tokens': 90,
                  'server_timings': {'predicted_n': 10, 'predicted_ms': 100,
                                     'draft_n': 8, 'draft_n_accepted': 4}},
                 {'completion_tokens': 20, 'prompt_tokens': 200, 'cached_tokens': 20,
                  'server_timings': {'predicted_n': 20, 'predicted_ms': 100,
                                     'draft_n': 12, 'draft_n_accepted': 10}}]
        result = attempt_summary(calls)
        self.assertAlmostEqual(result['weighted_prompt_cache_hit_fraction'], 110 / 300)
        self.assertEqual(result['token_weighted_server_decode_tokens_per_second'], 150)
        self.assertEqual(result['draft_acceptance_fraction'], .7)
        calls[0]['cached_tokens'] = None
        self.assertIsNone(attempt_summary(calls)['cached_tokens'])
        self.assertIsNone(attempt_summary([])['weighted_prompt_cache_hit_fraction'])

    def test_distribution(self):
        self.assertIsNone(distribution([]))
        result = distribution([1, 2, 3, 4])
        self.assertEqual(result['sum'], 10)
        self.assertEqual(result['median'], 2.5)
        self.assertAlmostEqual(result['p95_interpolated'], 3.85)

    def test_gpu_energy_counts_measured_windows_once(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            samples = [{'at': f'2026-11-12T18:00:{second:02d}+00:00',
                        'returncode': 0, 'csv': 'uuid,1000,90,60,100'}
                       for second in (0, 2, 4, 6, 8)]
            (root / 'gpu-telemetry.json').write_text(json.dumps(samples))
            attempts = [{'http_timing': {'started_at': '2026-11-12T18:00:01+00:00',
                                         'returned_at': '2026-11-12T18:00:05+00:00'}}]
            result = gpu_summary(root, attempts)
            self.assertEqual(result['power_coverage_fraction'], 1)
            self.assertEqual(result['covered_http_gpu_energy_joules_estimate'], 400)
            with self.assertRaises(ValueError):
                gpu_summary(root, attempts + attempts)


if __name__ == '__main__':
    unittest.main()
