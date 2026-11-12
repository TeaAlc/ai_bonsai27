#!/usr/bin/env -S python3 -B
"""Ranking contracts: audited rows, cost exclusion, cap and configuration identity."""
import sys
sys.dont_write_bytecode = True
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import reasoning_leaderboard as board


class LeaderboardTests(unittest.TestCase):
    def test_audited_rows_override_stale_summary_and_cap_is_recorded(self):
        with tempfile.TemporaryDirectory() as folder:
            baseline = Path(folder) / 'baseline'
            report = {'single_policy': 'baseline', 'status': 'incomplete', 'max_tokens': 4096,
                      'summary': {'totals': {'baseline': {'correct': 999, 'total_tokens': 1}}}}
            measured = {str(i): ({'passed': i < 56, 'normal_completion': i < 59,
                                  'total_tokens': 100, 'seconds': 1}, {}) for i in range(60)}
            with patch.object(board, 'load_screen', return_value=(report, {}, measured, True)), patch.object(board, 'sha', return_value='hash'):
                result = board.build(baseline, [])
            self.assertEqual(result['baseline'], {'cases': 60, 'correct': 56, 'normal': 59,
                                                 'total_tokens': 6000, 'wall_seconds': 60})
            text = board.markdown(result)
            self.assertIn('Baseline /4096 cap', text)
            self.assertNotIn('999', text)

    def test_paired_loss_priority_pareto_and_unknown_cost_exclusion(self):
        with tempfile.TemporaryDirectory() as folder:
            baseline = Path(folder) / 'baseline'
            report = {'single_policy': 'baseline', 'status': 'completed', 'max_tokens': 8192}
            measured = {str(i): ({'passed': i < 56, 'normal_completion': True,
                                  'total_tokens': 100, 'seconds': 1}, {}) for i in range(60)}
            candidates = [Path(folder) / name for name in ('loss-with-wins', 'no-loss', 'unknown', 'repeat')]
            for i, path in enumerate(candidates):
                path.mkdir()
                (path / 'report.json').write_text(json.dumps({'single_policy': 'official-sampling' if i in (1, 3) else path.name,
                    'budget': 128, 'status': 'incomplete',
                    'rows': [{'warmup': True, 'total_tokens': 20, 'seconds': .5}]}))
            def compare(left, right):
                if right.name == 'unknown':
                    raise ValueError('Unknown usage')
                no_loss = right.name in ('no-loss', 'repeat')
                return {'full_sixty_task_coverage': True, 'max_tokens': 8192,
                        'candidate_index_sha256': 'index',
                        'totals_on_retained_pairs': {'candidate': {'correct': 56 if no_loss else 57,
                            'normal': 59, 'total_tokens': 7000 if no_loss else 2000,
                            'request_seconds': 70 if no_loss else 20}},
                        'paired_losses': [] if no_loss else ['lost'],
                        'paired_wins': [] if no_loss else ['win1', 'win2'],
                        'whole_suite_token_reduction': -1/6 if no_loss else 2/3,
                        'whole_suite_time_reduction': -1/6 if no_loss else 2/3}
            with patch.object(board, 'load_screen', return_value=(report, {}, measured, True)), patch.object(board, 'sha', return_value='hash'), patch.object(board, 'compare', side_effect=compare):
                result = board.build(baseline, candidates)
            self.assertEqual([row['policy'] for row in result['ranked']], ['official-sampling', 'loss-with-wins'])
            self.assertFalse(result['ranked'][0]['pareto'])
            self.assertTrue(result['ranked'][1]['pareto'])
            self.assertIsNone(result['ranked'][0]['reasoning_budget'])
            self.assertEqual(result['ranked'][0]['excluded_warmup_tokens'], 20)
            self.assertEqual(len(result['unranked']), 2)
            self.assertIn('Unknown usage', result['unranked'][0]['reason'])
            self.assertIn('Repeated configuration', result['unranked'][1]['reason'])
            self.assertIn('official-sampling /none', board.markdown(result))


if __name__ == '__main__':
    unittest.main()
