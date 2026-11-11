#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import copy
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import reasoning_benchmark as bench
from reasoning_policy import apply_policy

TEMP_ROOT = Path(os.environ.get('TMPDIR', '/tmp/bonsai27'))
TEMP_ROOT.mkdir(parents=True, exist_ok=True)


class ReasoningTests(unittest.TestCase):
    def test_policy_preserves_original_and_cap(self):
        request = {'messages': [{'role': 'system', 'content': 'Return JSON.'},
                                {'role': 'user', 'content': 'Solve this.'}], 'max_tokens': 4096, 'reasoning_effort': 'medium'}
        original = copy.deepcopy(request)
        output = apply_policy(request, 'compact-budget', 256)
        self.assertEqual(request, original)
        self.assertTrue(output['messages'][0]['content'].startswith('Return JSON.\n\n'))
        self.assertEqual(output['max_tokens'], 4096)
        self.assertEqual(output['reasoning_effort'], 'medium')
        self.assertEqual(output['reasoning_budget_tokens'], 256)
        self.assertEqual(apply_policy(request, 'baseline'), request)
        self.assertEqual(apply_policy(request, 'budget', 64)['messages'], request['messages'])
        for value in (0, True, 4097, '512'):
            with self.assertRaises(ValueError):
                apply_policy(request, 'compact-budget', value)

    def test_grading_is_strict(self):
        case = {'family': 'gsm8k', 'answer': '1200'}
        self.assertTrue(bench.grade(case, 'Work\n1,200', Path('/tmp'))['passed'])
        self.assertFalse(bench.grade(case, '1200 or 1300', Path('/tmp'))['passed'])
        self.assertFalse(bench.grade(case, 'We thought 1200\n1300', Path('/tmp'))['passed'])
        self.assertTrue(bench.grade({'family': 'gsm8k', 'answer': '50', 'prompt': 'What percentage?'}, '50%', Path('/tmp'))['passed'])
        self.assertFalse(bench.grade({'family': 'gsm8k', 'answer': '50', 'prompt': 'How many?'}, '50%', Path('/tmp'))['passed'])
        self.assertFalse(bench.grade({'family': 'gsm8k', 'answer': '50', 'prompt': '50% of 100 objects: how many objects?'}, '50%', Path('/tmp'))['passed'])
        self.assertTrue(bench.grade({'family': 'bbh', 'answer': '(B)'}, 'Analysis\nB', Path('/tmp'))['passed'])

    def test_summary_uses_sums_unknowns_and_paired_losses(self):
        rows = []
        for i, left, right in ((0, 100, 20), (1, 10, 10)):
            for policy, tokens in (('baseline', left), ('compact', right)):
                rows.append({'case_id': str(i), 'policy': policy, 'warmup': False,
                             'passed': not (i == 1 and policy == 'compact'), 'seconds': tokens / 10,
                             'prompt_tokens': 10, 'completion_tokens': tokens, 'total_tokens': tokens + 10,
                             'cached_tokens': None, 'reasoning_tokens': tokens - 2,
                             'reasoning_tokens_source': 'server_retokenization_estimate'})
        summary = bench.summarize(rows, 2)
        self.assertAlmostEqual(summary['comparison']['completion_tokens_reduction'], 1 - 30 / 110)
        self.assertEqual(summary['comparison']['regressions'], 1)
        self.assertFalse(summary['comparison']['screen_gate_passed'])
        self.assertIsNone(summary['totals']['baseline']['cached_tokens'])
        self.assertIsNone(bench.summarize(rows[:-1], 2)['comparison']['completion_tokens_reduction'])
        for row in rows:
            row['passed'] = True
        self.assertTrue(bench.summarize(rows, 2)['comparison']['screen_gate_passed'])
        self.assertFalse(bench.summarize(rows, 2, 'incomplete')['comparison']['screen_gate_passed'])
        rows[-1]['normal_completion'] = False
        self.assertFalse(bench.summarize(rows, 2)['comparison']['screen_gate_passed'])

    def test_builder_rejects_changed_source_before_parsing(self):
        spec = importlib.util.spec_from_file_location('fixture_builder', bench.ROOT / 'tests/build-reasoning-cases.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        with tempfile.TemporaryDirectory(prefix='reasoning-', dir=TEMP_ROOT) as temporary:
            root = Path(temporary)
            (root / 'gsm-test.jsonl').write_text('unexpected content')
            with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                builder.build(root)

    def test_audit_reconciles_plan_contract_and_grading(self):
        with tempfile.TemporaryDirectory(prefix='reasoning-', dir=TEMP_ROOT) as temporary:
            root = Path(temporary)
            argv = [value for pair in bench.RUNTIME_FLAGS.items() for value in pair] + ['--no-mmproj-offload']
            bench.atomic_json(root / 'identity.json', {'argv': argv, 'container_id': 'test', 'image_id': 'sha256:image',
                                                      'container': {'Id': 'test', 'Image': 'image'}})
            (root / 'server.log').write_text('test server')
            bench.atomic_json(root / 'gpu-telemetry.json', [])
            case = {'id': 'example', 'family': 'gsm8k', 'prompt': 'What is 1+1?', 'answer': '2', 'split': 'dev'}
            bench.atomic_json(root / 'fixtures.json', {'cases': [case]})
            bench.atomic_json(root / 'sources.json', {'tests/reasoning-data/cases.json': bench.digest(root / 'fixtures.json')})
            snapshot = root / 'source-snapshot/tests/reasoning-data/cases.json'
            snapshot.parent.mkdir(parents=True)
            snapshot.write_bytes((root / 'fixtures.json').read_bytes())
            for name in ('initial-slots.json', 'final-slots.json'):
                bench.atomic_json(root / name, [{'is_processing': False}])
            bench.atomic_json(root / 'grader-image.json', {'image_id': 'test-grader'})
            rows = []
            for policy in ('baseline', 'compact'):
                artifact = root / policy
                request = apply_policy({'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content': case['prompt']}],
                                        'reasoning_effort': 'medium', 'max_tokens': 4096, 'temperature': 0,
                                        'seed': 4711, 'cache_prompt': False}, policy)
                bench.atomic_json(artifact / 'request.json', request)
                usage = {'prompt_tokens': 10, 'completion_tokens': 10, 'total_tokens': 20}
                bench.atomic_json(artifact / 'response.json', {'usage': usage, 'choices': [{'finish_reason': 'stop',
                    'message': {'content': '2', 'reasoning_content': '1+1=2'}}]})
                bench.atomic_json(artifact / 'grade.json', {'passed': True})
                rows.append({'case_id': case['id'], 'family': 'gsm8k', 'policy': policy, 'warmup': False,
                             'artifact': policy, 'seconds': 1, 'passed': True, 'normal_completion': True,
                             'cached_tokens': None, 'reasoning_tokens': None, 'reasoning_tokens_source': 'unavailable', **usage})
            report = {'status': 'completed', 'candidate': 'compact', 'budget': 512, 'split': 'dev',
                      'grader_version': bench.GRADER_VERSION, 'server_idle_after_run': True,
                      'expected_requests': 2, 'cases_per_policy': 1, 'rows': rows, 'summary': bench.summarize(rows, 1)}
            bench.atomic_json(root / 'report.json', report)
            plan = [{key: row[key] for key in ('case_id', 'policy', 'warmup')} for row in rows]
            bench.atomic_json(root / 'plan.json', plan)
            bench.save_index(root, 'completed')
            self.assertEqual(bench.audit(root)['status'], 'passed')
            plan[1] = plan[0]
            bench.atomic_json(root / 'plan.json', plan)
            bench.save_index(root, 'completed')
            with self.assertRaisesRegex(ValueError, 'plan'):
                bench.audit(root)
            plan[1] = {key: rows[1][key] for key in ('case_id', 'policy', 'warmup')}
            bench.atomic_json(root / 'plan.json', plan)
            request['reasoning_effort'] = 'low'
            bench.atomic_json(root / 'compact/request.json', request)
            bench.save_index(root, 'completed')
            with self.assertRaisesRegex(ValueError, 'policy mismatch'):
                bench.audit(root)

    def test_split_integrity(self):
        fixture = json.loads((bench.ROOT / 'tests/reasoning-data/cases.json').read_text())
        ids = [row['id'] for row in fixture['cases']]
        self.assertEqual(len(ids), len(set(ids)))
        for split, size in (('warmup', 4), ('dev', 20), ('holdout', 20)):
            self.assertEqual(sum(row['split'] == split for row in fixture['cases']), size)
        self.assertTrue(all(len(source['sha256']) == 64 for source in fixture['sources'].values()))

    def test_audit_rejects_modified_artifact(self):
        with tempfile.TemporaryDirectory(prefix='reasoning-', dir=TEMP_ROOT) as temporary:
            root = Path(temporary)
            (root / 'report.json').write_text('{}')
            bench.save_index(root, 'completed')
            (root / 'report.json').write_text('{"tampered":true}')
            with self.assertRaisesRegex(ValueError, 'Changed'):
                bench.audit(root)


if __name__ == '__main__':
    unittest.main()
