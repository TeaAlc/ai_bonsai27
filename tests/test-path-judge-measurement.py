#!/usr/bin/env -S python3 -B
"""Accounting and cleanup failures; mocked transport is never quality evidence."""
import sys
sys.dont_write_bytecode = True
import contextlib
import importlib.util
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
spec = importlib.util.spec_from_file_location('path_judge_benchmark', ROOT / 'tests/run-path-judge-benchmark.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def response(text='37', reasoning='23 + 14 = 37.', count=5):
    return dict(choices=[dict(finish_reason='stop', message=dict(content=text, reasoning_content=reasoning))],
                usage=dict(prompt_tokens=12, completion_tokens=count, total_tokens=12+count))


class MeasurementTests(unittest.TestCase):
    def exercise(self, final_idle_failure=False, direct_final_failure=False):
        with tempfile.TemporaryDirectory(prefix='bonsai-path-measurement-') as temporary:
            output = Path(temporary) / 'run'
            argv = ['run-path-judge-benchmark.py', '--output', str(output), '--preflight-close-only',
                    '--policy', 'three-path-judge' if direct_final_failure else 'baseline']
            calls = [0]

            def slots(_):
                calls[0] += 1
                if final_idle_failure and calls[0] == 4:
                    raise RuntimeError('fixture final idle failure')
                return [dict(id=0, is_processing=False)]

            def fail_after_direct_yes(original, call):
                call(dict(max_tokens=128), 'initial', 1)
                call(dict(max_tokens=8), 'judge', 1)
                raise ValueError('fixture finalization failure after direct Yes')

            raw = ([response(reasoning='A prefix.', count=128), response('Yes', reasoning='', count=2)]
                   if direct_final_failure else [response()])
            with contextlib.ExitStack() as stack:
                stack.enter_context(patch.object(sys, 'argv', argv))
                stack.enter_context(patch.object(runner.bench, 'slots', side_effect=slots))
                stack.enter_context(patch.object(runner.bench, 'post', side_effect=raw))
                stack.enter_context(patch.object(runner.bench, 'capture'))
                stack.enter_context(patch.object(runner.bench, 'telemetry'))
                logs = stack.enter_context(patch.object(runner.subprocess, 'run',
                    return_value=subprocess.CompletedProcess([], 0, stdout=b'fixture server log', stderr=b'')))
                if direct_final_failure:
                    stack.enter_context(patch.object(runner, 'run', side_effect=fail_after_direct_yes))
                stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
                code = runner.main()
            report = json.loads((output / 'report.json').read_text())
            self.assertTrue(report['sources_unchanged'])
            self.assertTrue((output / 'segment-00/server.log').exists())
            self.assertEqual(logs.call_count, 1)
            self.assertEqual(report['unknown_cost_artifacts'], [])
            return code, report

    def test_actual_generation_separate_from_prompt_plus_completion(self):
        code, report = self.exercise()
        self.assertEqual(code, 0)
        self.assertEqual(report['all_known_generated_including_warmups_and_partial'], 5)
        self.assertEqual(report['all_known_prompt_including_warmups_and_partial'], 12)
        self.assertEqual(report['all_issued_tokens_including_warmups'], 17)
        self.assertEqual(report['totals']['correct'], 1)

    def test_idle_failure_preserves_logs_sources_and_known_costs(self):
        code, report = self.exercise(final_idle_failure=True)
        self.assertEqual(code, 1)
        self.assertEqual(report['status'], 'incomplete')
        self.assertIn('fixture final idle failure', report['finalization_error'])
        self.assertEqual(report['all_known_generated_including_warmups_and_partial'], 5)

    def test_returned_direct_yes_counted_when_finalization_fails(self):
        code, report = self.exercise(direct_final_failure=True)
        self.assertEqual(code, 0)  # Fully known-cost coverage; the case still fails.
        self.assertEqual(report['totals']['correct'], 0)
        self.assertEqual(report['totals']['normal'], 0)
        self.assertEqual(report['all_known_generated_including_warmups_and_partial'], 130)
        first = report['direct_attempts']['1']
        self.assertEqual(first['reached'], 1)
        self.assertEqual(first['judge_yes'], 1)
        self.assertEqual(first['final_correct'], 0)
        self.assertEqual(first['final_incorrect'], 1)
        self.assertEqual(first['completion_tokens'], 130)


if __name__ == '__main__':
    unittest.main()
