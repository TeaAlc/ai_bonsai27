"""Exercise full runner accounting with synthetic transport responses, no model calls."""
import sys
sys.dont_write_bytecode = True
import argparse
import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE = Path(__file__).with_name('run-final-concision-component.py')
spec = importlib.util.spec_from_file_location('final_concision_component', MODULE)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class ComponentAccounting(unittest.TestCase):
    def execute(self, response, completed):
        with tempfile.TemporaryDirectory(dir='/tmp/bonsai27') as temporary:
            output = Path(temporary) / 'arm'
            args = argparse.Namespace(output=output, policy='baseline', deadline_seconds=1200,
                                      request_timeout=240, container='fake', base_url='http://fake')
            def capture(directory, *unused):
                argv = [part for pair in runner.RUNTIME_FLAGS.items() for part in pair] + ['--no-mmproj-offload']
                runner.atomic_json(directory / 'identity.json', {'argv': argv})
            with patch.object(runner, 'capture', capture), patch.object(runner, 'slots', return_value=[{'is_processing': False}]), patch.object(runner, 'telemetry'), patch.object(runner, 'post', return_value=response), patch.object(runner.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, b'fake log', b'')):
                if completed:
                    runner.run(args)
                else:
                    with self.assertRaises(RuntimeError):
                        runner.run(args)
            report = json.loads((output / 'report.json').read_text())
            self.assertEqual(report['status'], 'completed' if completed else 'incomplete')
            self.assertTrue((output / '00/attempt-00/response.json').exists())
            self.assertEqual(len(report['rows']), 22 if completed else 1)
            return report

    def test_malformed_choice_keeps_known_generated_usage(self):
        report = self.execute({'usage': {'prompt_tokens': 2, 'completion_tokens': 3, 'total_tokens': 5}}, False)
        self.assertEqual(report['rows'][0]['completion_tokens'], 3)
        self.assertEqual(report['rows'][0]['normal_finish'], False)

    def test_missing_usage_keeps_unknown_attempt(self):
        report = self.execute({'choices': [{'finish_reason': 'stop', 'message': {'content': 'x', 'reasoning_content': 'y'}}]}, False)
        self.assertIsNone(report['rows'][0]['completion_tokens'])

    def test_nonobject_response_keeps_unknown_attempt(self):
        report = self.execute([], False)
        self.assertIsNone(report['rows'][0]['completion_tokens'])

    def test_complete_cohort_audits_and_excludes_warmups(self):
        report = self.execute({'usage': {'prompt_tokens': 2, 'completion_tokens': 3, 'total_tokens': 5}, 'choices': [{'finish_reason': 'stop', 'message': {'content': 'x', 'reasoning_content': 'y'}}]}, True)
        self.assertEqual(report['summary']['generated_tokens'], 16 * 3)
        self.assertEqual(report['summary']['measured_tasks'], 16)


if __name__ == '__main__':
    unittest.main()
