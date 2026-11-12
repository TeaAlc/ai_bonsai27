#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import json
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from compare_reasoning_runs import compare, load_screen
from reasoning_diagnostics import sha


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        temporary_root = Path('/tmp/bonsai27')
        temporary_root.mkdir(parents=True, exist_ok=True)
        self.temporary = tempfile.TemporaryDirectory(dir=temporary_root)
        self.root = Path(self.temporary.name)
        self.addCleanup(self.temporary.cleanup)

    def write(self, root, name, value):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))

    def index(self, root):
        paths = [path for path in root.rglob('*') if path.is_file() and path.name != 'evidence-index.json']
        self.write(root, 'evidence-index.json', {'files': {
            str(path.relative_to(root)): sha(path) for path in paths}})

    def screen(self, name, policy='baseline', cap=8192):
        root = self.root / name
        root.mkdir()
        case = {'id': 'example', 'family': 'bbh', 'split': 'dev', 'difficulty': 'easy', 'prompt': 'Explain a process.'}
        self.write(root, 'fixtures.json', {'cases': [case]})
        snapshot = root / 'source-snapshot/tests'
        snapshot.mkdir(parents=True)
        (snapshot / 'reasoning_benchmark.py').write_text(
            'GRADER_VERSION = 2\ndef grade(): pass\ndef final_line(): pass\n')
        (snapshot / 'coding_runner.py').write_text('# Fixed synthetic grader\n')
        fixtures = root / 'source-snapshot/fixtures.json'
        fixtures.write_bytes((root / 'fixtures.json').read_bytes())
        sources = {'fixtures.json': sha(root / 'fixtures.json')}
        if policy != 'baseline':
            controller = Path(__file__).resolve().parents[1] / 'tools/strategic_reasoning.py'
            target = root / 'source-snapshot/tools/strategic_reasoning.py'
            target.parent.mkdir()
            target.write_bytes(controller.read_bytes())
            sources['tools/strategic_reasoning.py'] = sha(controller)
        self.write(root, 'sources.json', sources)
        identity = {key: value for key, value in (
            ('image_id', 'image'), ('container_id', 'container'), ('argv', []),
            ('executable', {}), ('models', []))}
        self.write(root, 'identity.json', identity)
        request = {'model': 'bonsai2-27b', 'messages': [{'role': 'user', 'content': 'Explain a process.'}],
                   'reasoning_effort': 'medium', 'max_tokens': cap,
                   'temperature': 0, 'seed': 4711, 'cache_prompt': False}
        usage = {'prompt_tokens': 2, 'completion_tokens': cap if policy != 'baseline' else 5,
                 'total_tokens': cap + 2 if policy != 'baseline' else 7}
        raw = {'usage': usage, 'choices': [{'finish_reason': 'length' if policy != 'baseline' else 'stop',
                'message': {'reasoning_content': 'Work', 'content': '' if policy != 'baseline' else 'Answer'}}]}
        row = {'case_id': 'example', 'family': 'bbh', 'difficulty': 'easy', 'policy': policy,
               'warmup': False, 'artifact': '00-' + policy, 'seconds': 1,
               'normal_completion': policy == 'baseline', 'passed': policy == 'baseline', **usage}
        artifact = row['artifact']
        self.write(root, artifact + '/request.json', request)
        attempt_request = dict(request)
        if policy != 'baseline':
            attempt_request.update(reasoning_budget_tokens=128, reasoning_budget_message='\nAnswer as requested.\n')
            row.update(error='ValueError: Incomplete attempt; do not start overlapping fallback',
                       failure_cost_source='all_returned_raw_attempt_usage')
            self.write(root, artifact + '/error.json', row)
        else:
            self.write(root, artifact + '/response.json', raw)
            self.write(root, artifact + '/grade.json', {'passed': True})
        self.write(root, artifact + '/attempt-00/request.json', attempt_request)
        self.write(root, artifact + '/attempt-00/response.json', raw)
        self.write(root, 'plan.json', [{key: row[key] for key in ('case_id', 'policy', 'warmup')}])
        self.write(root, 'report.json', {'rows': [row], 'status': 'incomplete', 'single_policy': policy,
            'split': 'dev', 'max_tokens': cap, 'budget': 128, 'expected_requests': 1,
            'fixture_source': 'fixtures.json', 'server_idle_after_run': True})
        self.index(root)
        return root

    def test_returned_cap_has_replayed_failure_and_known_ledger(self):
        root = self.screen('candidate', 'routed-short')
        _, _, rows, full = load_screen(root)
        self.assertEqual(rows['example'][0]['total_tokens'], 8194)
        self.assertFalse(full)
        result = compare(self.screen('baseline'), root)
        self.assertEqual(result['paired_losses'], ['example'])
        self.assertIsNone(result['whole_suite_token_reduction'])

    def test_unknown_outer_cost_cannot_be_repaired_by_comparer(self):
        root = self.screen('candidate', 'routed-short')
        report = json.loads((root / 'report.json').read_text())
        report['rows'][0]['total_tokens'] = None
        self.write(root, 'report.json', report)
        self.write(root, '00-routed-short/error.json', report['rows'][0])
        self.index(root)
        with self.assertRaisesRegex(ValueError, 'outer cost'):
            load_screen(root)

    def test_missing_attempt_response_and_unassigned_requests_rejected(self):
        root = self.screen('candidate', 'routed-short')
        (root / '00-routed-short/attempt-00/response.json').unlink()
        self.index(root)
        with self.assertRaises(ValueError):
            load_screen(root)
        other = self.screen('baseline')
        self.write(other, '01-baseline/attempt-00/request.json', {})
        self.index(other)
        with self.assertRaisesRegex(ValueError, 'Unassigned'):
            load_screen(other)

    def test_modified_original_prompt_is_rejected(self):
        root = self.screen('baseline')
        path = root / '00-baseline/request.json'
        request = json.loads(path.read_text())
        request['messages'][0]['content'] = 'Changed task'
        self.write(root, '00-baseline/request.json', request)
        self.write(root, '00-baseline/attempt-00/request.json', request)
        self.index(root)
        with self.assertRaisesRegex(ValueError, 'frozen task contract'):
            load_screen(root)

    def test_mismatched_caps_cannot_be_compared(self):
        with self.assertRaisesRegex(ValueError, 'different completion caps'):
            compare(self.screen('baseline'), self.screen('candidate', cap=4096))


if __name__ == '__main__':
    unittest.main()
