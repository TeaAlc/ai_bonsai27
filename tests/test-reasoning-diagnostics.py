#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import copy
import json
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from reasoning_diagnostics import analyze_run, attempt_features, sha, text_features, usage_counts


class DiagnosticTests(unittest.TestCase):
    def test_usage_requires_nonnegative_reconciled_actual_counts(self):
        raw = {'usage': {'prompt_tokens': 2, 'completion_tokens': 5, 'total_tokens': 7}}
        self.assertEqual(usage_counts(raw)['total_tokens'], 7)
        for values in ((2, 5, 8), (-2, 5, 3), (True, 5, 6), (2, None, 7)):
            invalid = {'usage': dict(zip(raw['usage'], values))}
            with self.assertRaises(ValueError):
                usage_counts(invalid)

    def test_repetition_is_descriptive_and_has_minimum_length(self):
        paragraph = 'A repeated paragraph of sufficient length for observation.'
        features = text_features(paragraph + '\n\n' + paragraph + '\n\nx\n\nx')
        self.assertEqual(features['duplicate_paragraph_occurrences'], 1)
        self.assertEqual(features['duplicate_paragraph_characters'], len(paragraph))
        self.assertEqual(text_features('```python\nx = 1')['unbalanced_code_fence_markers'], True)
        block = '```python\n' + 'example_variable = 1\n' * 3 + '```'
        self.assertEqual(text_features(block + '\n\n' + block)['duplicate_code_block_occurrences'], 1)
        self.assertEqual(text_features('work</think>answer')['literal_think_end_tags'], 1)

    def test_transition_observation_does_not_invent_native_events(self):
        request = {'max_tokens': 8192, 'reasoning_budget_tokens': 128,
                   'reasoning_budget_message': '\nAnswer now.\n'}
        response = {'usage': {'prompt_tokens': 2, 'completion_tokens': 5, 'total_tokens': 7},
                    'choices': [{'finish_reason': 'length', 'message': {
                        'reasoning_content': 'Partial work\nAnswer now.\n', 'content': 'More work'}}]}
        original = copy.deepcopy((request, response))
        diagnostic = attempt_features(request, response)
        self.assertTrue(diagnostic['length_capped'])
        self.assertTrue(diagnostic['nonempty_transition_text_matches_reasoning_suffix'])
        self.assertIsNone(diagnostic['natural_or_forced_reasoning_end'])
        self.assertIsNone(diagnostic['injected_token_count'])
        self.assertEqual((request, response), original)

    def test_analysis_verifies_index_and_preserves_unknown_attempt_cost(self):
        temporary_root = Path('/tmp/bonsai27')
        temporary_root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=temporary_root) as temporary:
            root = Path(temporary)
            attempt = root / '00-baseline/attempt-00'
            attempt.mkdir(parents=True)
            report = {'status': 'incomplete', 'expected_requests': 75, 'rows': [{
                'case_id': 'example', 'policy': 'baseline', 'warmup': False,
                'normal_completion': False, 'passed': False, 'seconds': 1,
                'artifact': '00-baseline', 'total_tokens': None}]}
            (root / 'report.json').write_text(json.dumps(report))
            (root / 'identity.json').write_text(json.dumps({'image_id': 'sha256:test'}))
            (attempt / 'request.json').write_text(json.dumps({'max_tokens': 8192}))

            def save_index():
                paths = [path for path in root.rglob('*.json') if path.name != 'evidence-index.json']
                (root / 'evidence-index.json').write_text(json.dumps({
                    'files': {str(path.relative_to(root)): sha(path) for path in paths}}))

            save_index()
            result = analyze_run(root)
            self.assertEqual(result['measured_tasks'], 1)
            self.assertFalse(result['all_retained_measured_costs_known'])
            self.assertIsNone(result['retained_measured_total_tokens'])
            (attempt / 'request.json').write_text('{}')
            with self.assertRaisesRegex(ValueError, 'Changed or escaped'):
                analyze_run(root)
            save_index()
            (attempt / 'response.json').write_text(json.dumps({
                'usage': {'prompt_tokens': 2, 'completion_tokens': 3, 'total_tokens': 5},
                'choices': [{'finish_reason': 'length', 'message': {}}]}))
            with self.assertRaisesRegex(ValueError, 'Unindexed'):
                analyze_run(root)
            save_index()
            self.assertEqual(analyze_run(root)['retained_measured_total_tokens'], 5)
            orphan = root / '01-baseline/attempt-00/request.json'
            orphan.parent.mkdir(parents=True)
            orphan.write_text('{}')
            save_index()
            result = analyze_run(root)
            self.assertEqual(len(result['unassigned_attempt_requests']), 1)
            self.assertFalse(result['all_retained_measured_costs_known'])
            self.assertIsNone(result['retained_measured_total_tokens'])


if __name__ == '__main__':
    unittest.main()
