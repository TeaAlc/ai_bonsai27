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
    def test_failed_attempt_usage_must_reconcile(self):
        self.assertTrue(bench.known_usage({'usage': {'prompt_tokens': 2, 'completion_tokens': 3, 'total_tokens': 5}}))
        for usage in ({}, {'prompt_tokens': -1, 'completion_tokens': 3, 'total_tokens': 2},
                      {'prompt_tokens': True, 'completion_tokens': 3, 'total_tokens': 4},
                      {'prompt_tokens': 2, 'completion_tokens': 3, 'total_tokens': 6}):
            self.assertFalse(bench.known_usage({'usage': usage}))

    def test_single_configuration_keeps_all_cases_and_warmups(self):
        fixture = json.loads((bench.ROOT / 'tests/reasoning-data/stratified60.json').read_text())
        cases = [x for x in fixture['cases'] if x['split'] == 'dev']
        warmups = [x for x in fixture['cases'] if x['split'] == 'warmup']
        plan = bench.build_plan(cases, warmups, 'baseline', True)
        self.assertEqual(len(plan), 75)
        self.assertEqual(sum(not warmup for _, _, warmup in plan), 60)
        self.assertTrue(all(policy == 'baseline' for _, policy, _ in plan))
        self.assertTrue(all(warmup for _, _, warmup in plan[:15]))
        self.assertEqual(len(bench.build_plan(cases, warmups, 'compact')), 150)

    def test_stratified_sixty_tasks_and_frozen_provenance(self):
        fixture = json.loads((bench.ROOT / 'tests/reasoning-data/stratified60.json').read_text())
        legacy_ids = {row['id'] for name in ('cases', 'strategic-fresh') for row in
                      json.loads((bench.ROOT / f'tests/reasoning-data/{name}.json').read_text())['cases']}
        self.assertFalse(legacy_ids.intersection(row['id'] for row in fixture['cases']))
        for split in ('dev', 'holdout'):
            bench.validate_fixtures(fixture, split)
        changed = copy.deepcopy(fixture)
        case = next(row for row in changed['cases'] if row['split'] == 'dev' and row['family'] == 'humaneval')
        case['family'] = 'gsm8k'
        with self.assertRaisesRegex(ValueError, 'six coding'):
            bench.validate_fixtures(changed, 'dev')
        changed = copy.deepcopy(fixture)
        changed['excluded_ids'].append(changed['cases'][0]['id'])
        with self.assertRaisesRegex(ValueError, 'historical ID'):
            bench.validate_fixtures(changed, 'dev')

    def test_math_integer_contract(self):
        case = {'family': 'math500', 'answer': '7'}
        for answer in ('7', '+7', '007', 'Calculation\n7'):
            self.assertTrue(bench.grade(case, answer, Path('/tmp'))['passed'])
        for answer in ('7.0', '7/1', '\\boxed{7}', '7 or 8', '7,000', 'seven', '7\n8', '**7**', 'Answer: 7', '7' * 5000):
            self.assertFalse(bench.grade(case, answer, Path('/tmp'))['passed'])

    def test_difficulty_breakdowns_use_full_expected_denominator(self):
        rows = []
        for difficulty in ('easy', 'medium', 'hard'):
            for policy in ('baseline', 'routed-short'):
                rows.append({'case_id': difficulty, 'difficulty': difficulty, 'policy': policy,
                    'warmup': False, 'passed': True, 'seconds': 1, 'prompt_tokens': 10,
                    'completion_tokens': 10, 'total_tokens': 20, 'cached_tokens': None,
                    'reasoning_tokens': None, 'reasoning_tokens_source': 'unavailable'})
        summary = bench.summarize(rows, 60, 'incomplete')
        for tier in summary['by_difficulty'].values():
            self.assertEqual(tier['totals']['baseline']['score_percent'], 5)
            self.assertIsNone(tier['comparison']['total_tokens_reduction'])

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
        caveman = apply_policy(request, 'caveman')
        self.assertEqual(request, original)
        self.assertEqual(caveman['messages'][1:], request['messages'][1:])
        self.assertTrue(caveman['messages'][0]['content'].startswith('Return JSON.\n\n'))
        self.assertEqual({key: value for key, value in caveman.items() if key != 'messages'},
                         {key: value for key, value in request.items() if key != 'messages'})
        chinese = apply_policy(request, 'chinese')
        self.assertEqual(request, original)
        self.assertEqual(chinese['messages'][1:], request['messages'][1:])
        self.assertTrue(chinese['messages'][0]['content'].startswith('Return JSON.\n\nUse Chinese'))
        self.assertEqual({key: value for key, value in chinese.items() if key != 'messages'},
                         {key: value for key, value in request.items() if key != 'messages'})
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
            # Recorded cache=True is a valid explicit contract; neither a
            # mismatched request nor a non-Boolean report may pass.
            report['cache_prompt'] = True
            bench.atomic_json(root / 'report.json', report)
            for policy in ('baseline', 'compact'):
                path = root / policy / 'request.json'
                cached_request = json.loads(path.read_text())
                cached_request['cache_prompt'] = True
                bench.atomic_json(path, cached_request)
            bench.save_index(root, 'completed')
            self.assertEqual(bench.audit(root)['status'], 'passed')
            for invalid in (False, 1):
                report['cache_prompt'] = invalid
                bench.atomic_json(root / 'report.json', report)
                bench.save_index(root, 'completed')
                with self.assertRaises(ValueError):
                    bench.audit(root)
            report.pop('cache_prompt')
            bench.atomic_json(root / 'report.json', report)
            for policy in ('baseline', 'compact'):
                path = root / policy / 'request.json'
                cached_request = json.loads(path.read_text())
                cached_request['cache_prompt'] = False
                bench.atomic_json(path, cached_request)
            bench.save_index(root, 'completed')
            # Passive observation is independently recomputed, including an
            # explicit unavailable result when backend coverage is missing.
            original_report = copy.deepcopy(report)
            original_sources = json.loads((root / 'sources.json').read_text())
            observed_request = json.loads((root / 'baseline/request.json').read_text())
            observed_request.update(logprobs=True, top_logprobs=20)
            bench.atomic_json(root / 'baseline/request.json', observed_request)
            observer = bench.ROOT / 'tools/reasoning_confidence.py'
            snap = root / 'source-snapshot/tools/reasoning_confidence.py'
            snap.parent.mkdir(parents=True, exist_ok=True)
            snap.write_bytes(observer.read_bytes())
            bench.atomic_json(root / 'sources.json', {**original_sources, 'tools/reasoning_confidence.py': bench.digest(observer)})
            report.update(candidate='baseline', single_policy='baseline', observe_confidence=True,
                          expected_requests=1, rows=rows[:1], summary=bench.summarize(rows[:1], 1))
            bench.atomic_json(root / 'report.json', report)
            bench.atomic_json(root / 'plan.json', plan[:1])
            observation = bench.inspect_windows(json.loads((root / 'baseline/response.json').read_text()))
            bench.atomic_json(root / 'baseline/confidence.json', observation)
            bench.save_index(root, 'completed')
            self.assertEqual(bench.audit(root)['status'], 'passed')
            observation['quality_probability'] = 1
            bench.atomic_json(root / 'baseline/confidence.json', observation)
            bench.save_index(root, 'completed')
            with self.assertRaisesRegex(ValueError, 'confidence observation'):
                bench.audit(root)
            report = original_report
            report['rows'] = rows
            observed_request.pop('logprobs')
            observed_request.pop('top_logprobs')
            bench.atomic_json(root / 'baseline/request.json', observed_request)
            bench.atomic_json(root / 'sources.json', original_sources)
            bench.atomic_json(root / 'report.json', report)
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

            # Controller acceptance must bind the actual attempts, not only a
            # self-consistent aggregate fabricated after the measurement.
            request = json.loads((root / 'baseline/request.json').read_text())
            bench.atomic_json(artifact / 'request.json', request)
            raw = json.loads((artifact / 'response.json').read_text())
            combined = bench.run_controller(request, 'verified-adaptive', lambda sent: raw, 32)
            bench.atomic_json(artifact / 'response.json', combined)
            attempt = artifact / 'attempt-00'
            bench.atomic_json(attempt / 'request.json', request)
            bench.atomic_json(attempt / 'response.json', raw)
            report.update(candidate='verified-adaptive', budget=32)
            rows[1]['policy'] = 'verified-adaptive'
            report['summary'] = bench.summarize(rows, 1)
            bench.atomic_json(root / 'report.json', report)
            bench.atomic_json(root / 'plan.json', [{key: row[key] for key in ('case_id', 'policy', 'warmup')} for row in rows])
            controller_source = bench.ROOT / 'tools/strategic_reasoning.py'
            snap = root / 'source-snapshot/tools/strategic_reasoning.py'
            snap.parent.mkdir(parents=True, exist_ok=True)
            snap.write_bytes(controller_source.read_bytes())
            bench.atomic_json(root / 'sources.json', {
                'tests/reasoning-data/cases.json': bench.digest(root / 'fixtures.json'),
                'tools/strategic_reasoning.py': bench.digest(controller_source)})
            bench.save_index(root, 'completed')
            self.assertEqual(bench.audit(root)['status'], 'passed')
            changed = copy.deepcopy(raw)
            changed['usage']['completion_tokens'] += 1
            bench.atomic_json(attempt / 'response.json', changed)
            bench.save_index(root, 'completed')
            with self.assertRaisesRegex(ValueError, 'raw attempt mismatch'):
                bench.audit(root)

    def test_split_integrity(self):
        fixture = json.loads((bench.ROOT / 'tests/reasoning-data/cases.json').read_text())
        ids = [row['id'] for row in fixture['cases']]
        self.assertEqual(len(ids), len(set(ids)))
        for split, size in (('warmup', 4), ('dev', 20), ('holdout', 20)):
            self.assertEqual(sum(row['split'] == split for row in fixture['cases']), size)
        self.assertTrue(all(len(source['sha256']) == 64 for source in fixture['sources'].values()))
        fresh = json.loads((bench.ROOT / 'tests/reasoning-data/strategic-fresh.json').read_text())
        fresh_ids = [row['id'] for row in fresh['cases']]
        self.assertEqual(len(fresh_ids), len(set(fresh_ids)))
        self.assertFalse(set(fresh_ids) & set(ids))
        self.assertEqual(set(fresh['excluded_ids']), set(ids))
        self.assertEqual(sum(row['split'] == 'holdout' for row in fresh['cases']), 20)
        self.assertEqual(sum(row['split'] == 'warmup' for row in fresh['cases']), 4)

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
