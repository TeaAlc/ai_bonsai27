#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('confidence_analysis', Path(__file__).with_name('summarize-reasoning-confidence.py'))
analysis = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analysis)


class AnalysisTests(unittest.TestCase):
    def test_recorded_grader_changes_are_detected(self):
        with tempfile.TemporaryDirectory(dir='/tmp', prefix='confidence-grader-') as temporary:
            root = Path(temporary)
            folder = root / 'source-snapshot/tests'
            folder.mkdir(parents=True)
            (folder / 'coding_runner.py').write_text('fixed runner')
            source = folder / 'reasoning_benchmark.py'
            original = 'GRADER_VERSION=2\ndef final_line(x): return x\ndef grade(x): return True\n'
            source.write_text(original)
            before = analysis.grader_fingerprint(root)
            source.write_text(original + '\n# unrelated recording change\n')
            self.assertEqual(before, analysis.grader_fingerprint(root))
            source.write_text(original.replace('return True', 'return False'))
            self.assertNotEqual(before, analysis.grader_fingerprint(root))
            source.write_text('GRADER_VERSION=2\n')
            with self.assertRaisesRegex(ValueError, 'Missing recorded grader'):
                analysis.grader_fingerprint(root)

    def test_fixed_direction_and_ties(self):
        self.assertEqual(analysis.auc([(3, True), (2, True), (1, False)]), 1)
        self.assertEqual(analysis.auc([(0, True), (2, False)]), 0)
        self.assertEqual(analysis.auc([(2, True), (2, False)]), 0.5)
        self.assertEqual(analysis.auc([(1, True), (2, True), (2, False), (3, False)]), 0.125)

    def test_single_class_is_undefined(self):
        for pairs in ([], [(1, True)], [(1, False), (2, False)]):
            self.assertIsNone(analysis.auc(pairs))

    def test_changed_and_escaped_evidence_rejected(self):
        with tempfile.TemporaryDirectory(dir='/tmp', prefix='confidence-analysis-') as temporary:
            root = Path(temporary)
            (root / 'report.json').write_text('{}')
            (root / 'evidence-index.json').write_text(json.dumps({'files': {'report.json': 'wrong'}}))
            with self.assertRaisesRegex(ValueError, 'Changed or escaped'):
                analysis.load_run(root)
            (root / 'evidence-index.json').write_text(json.dumps({'files': {'../escaped': 'wrong'}}))
            with self.assertRaisesRegex(ValueError, 'Changed or escaped'):
                analysis.load_run(root)


if __name__ == '__main__':
    unittest.main()
