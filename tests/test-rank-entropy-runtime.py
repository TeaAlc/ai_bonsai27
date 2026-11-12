#!/usr/bin/env -S python3 -B
"""Owned client groups must be gone before restoring an inference owner."""
import sys
sys.dont_write_bytecode = True
import signal
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from rank_entropy_runtime import stop_child, interrupted


class CleanupTests(unittest.TestCase):
    def test_real_live_client_is_reaped(self):
        child = subprocess.Popen([sys.executable, '-B', '-c', 'import time; time.sleep(30)'], start_new_session=True)
        try:
            stop_child(child)
            self.assertIsNotNone(child.poll())
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()

    def test_exited_client_does_not_signal_reused_group(self):
        child = subprocess.Popen([sys.executable, '-B', '-c', 'pass'], start_new_session=True)
        child.wait()
        with patch('rank_entropy_runtime.os.killpg') as kill:
            stop_child(child)
        kill.assert_not_called()

    def test_running_race_and_escalation_are_reaped(self):
        child = Mock(pid=123)
        child.poll.side_effect = [None, 0]
        with patch('rank_entropy_runtime.os.killpg', side_effect=ProcessLookupError):
            stop_child(child)
        child.wait.assert_called()
        child = Mock(pid=123)
        child.poll.side_effect = [None, -9]
        child.wait.side_effect = [subprocess.TimeoutExpired('child', 5), -9]
        with patch('rank_entropy_runtime.os.killpg') as kill:
            stop_child(child)
        self.assertEqual([call.args[1] for call in kill.call_args_list], [signal.SIGTERM, signal.SIGKILL])

    def test_stop_signal_enters_exception_cleanup(self):
        with self.assertRaisesRegex(RuntimeError, 'Interrupted by signal'):
            interrupted(signal.SIGTERM, None)


if __name__ == '__main__':
    unittest.main()
