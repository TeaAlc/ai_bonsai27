#!/usr/bin/env -S python3 -B
"""Verify real subprocess draining, timeout and output bounds without Podman."""
import sys
sys.dont_write_bytecode = True
import unittest
from bounded_coding_runner import capture


class CaptureTests(unittest.TestCase):
    def run_python(self, code, **kwargs):
        return capture([sys.executable, '-B', '-c', code], **kwargs)

    def test_success(self):
        result = self.run_python('import sys; print("done"); print("err", file=sys.stderr)', timeout=2)
        self.assertIsNone(result['failure'])
        self.assertEqual(result['returncode'], 0)
        self.assertEqual(result['stdout'], 'done\n')
        self.assertEqual(result['stderr'], 'err\n')

    def test_output_limit(self):
        result = self.run_python('import os\nwhile True: os.write(1, b"x" * 8192)',
                                 timeout=2, output_limit=1024)
        self.assertEqual(result['failure'], 'output_limit')
        self.assertEqual(len(result['stdout']) + len(result['stderr']), 1024)

    def test_timeout(self):
        result = self.run_python('import time; time.sleep(5)', timeout=0.1)
        self.assertEqual(result['failure'], 'timeout')

    def test_stderr_and_nonzero_exit(self):
        result = self.run_python('import sys; print("bad", file=sys.stderr); sys.exit(7)', timeout=2)
        self.assertEqual(result['returncode'], 7)
        self.assertEqual(result['stderr'], 'bad\n')


if __name__ == '__main__':
    unittest.main()
