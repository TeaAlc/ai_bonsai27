#!/usr/bin/env -S python3 -B
"""Check rolling statistics and fail-closed reasoning token boundaries."""
import sys
sys.dont_write_bytecode = True
import copy
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from reasoning_confidence import inspect_windows, window_summary


def response(pieces, reasoning):
    return {'usage': {'completion_tokens': len(pieces)}, 'choices': [{
        'message': {'reasoning_content': reasoning}, 'logprobs': {'content': [
            {'bytes': list(piece), 'top_logprobs': [{'id': 1, 'logprob': -1.0}, {'id': 2, 'logprob': -3.0}]}
            for piece in pieces]}}]}


class ConfidenceWindowsTests(unittest.TestCase):
    def test_full_windows_and_bottom_fraction(self):
        result = window_summary([1, 3, 5, 7], (2, 4, 8))
        self.assertEqual(result['2'], {'complete_windows': 3, 'first_window': 2,
            'last_window': 6, 'lowest_window': 2, 'bottom_ten_percent_mean': 2})
        self.assertEqual(result['4']['first_window'], 4)
        self.assertEqual(result['8']['complete_windows'], 0)
        self.assertIsNone(result['8']['lowest_window'])
        for size in (0, -1, True):
            with self.assertRaises(ValueError):
                window_summary([1], (size,))

    def test_raw_utf8_boundary_without_retokenization(self):
        raw = response([b'\xc3', b'\xa9', b'\n', b'</think>', b'Answer', b''], 'é\n')
        result = inspect_windows(raw, 2, (2, 4))
        self.assertEqual(result['reasoning_boundary'], 'exact_raw_byte_prefix_and_token_edge')
        self.assertEqual(result['reasoning_tokens'], 3)
        self.assertEqual(result['reasoning_windows']['2']['complete_windows'], 2)
        self.assertIsNone(result['reasoning_windows']['4']['first_window'])
        self.assertEqual(result['completion_windows']['4']['complete_windows'], 3)
        self.assertIsNone(result['quality_probability'])

    def test_unknown_boundary_never_guesses(self):
        for pieces, reasoning, reason in (
            ([b'A</think>', b'B'], 'A', 'reasoning_ends_inside_token'),
            ([b'', b'A', b'</think>', b'B'], 'A', 'unidentified_empty_token_inside_reasoning'),
            ([b'A', b'</other>', b'B'], 'A', 'raw_bytes_do_not_match_reasoning_and_bonsai_marker'),
            ([b' A', b'</think>', b'B'], 'A', 'raw_bytes_do_not_match_reasoning_and_bonsai_marker')):
            result = inspect_windows(response(pieces, reasoning), 2, (1,))
            self.assertEqual(result['reasoning_boundary'], reason)
            self.assertIsNone(result['reasoning_windows'])
            self.assertIsNotNone(result['completion_windows'])

    def test_missing_coverage_disables_all_windows(self):
        raw = response([b'A', b'</think>', b'B'], 'A')
        before = copy.deepcopy(raw)
        raw['choices'][0]['logprobs']['content'][1]['top_logprobs'] = []
        result = inspect_windows(raw, 2, (1,))
        self.assertIsNone(result['completion_windows'])
        self.assertIsNone(result['reasoning_windows'])
        self.assertFalse(result['coverage']['complete_coverage'])
        self.assertEqual(before['choices'][0]['message'], raw['choices'][0]['message'])

    def test_candidate_ids_and_rank_are_required(self):
        for top, error in (
            ([{'id': 1, 'logprob': -3}, {'id': 2, 'logprob': -1}], 'unordered_top_k'),
            ([{'id': 1, 'logprob': -1}, {'id': 1, 'logprob': -3}], 'duplicate_top_k_candidate'),
            ([{'logprob': -1}, {'id': 2, 'logprob': -3}], 'missing_top_k_candidate_ids')):
            raw = response([b'A'], 'A')
            raw['choices'][0]['logprobs']['content'][0]['top_logprobs'] = top
            result = inspect_windows(raw, 2)
            self.assertEqual(result['coverage']['invalid_entries'], {error: 1})
            self.assertIsNone(result['completion_windows'])


if __name__ == '__main__':
    unittest.main()
