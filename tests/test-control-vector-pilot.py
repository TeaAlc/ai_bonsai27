#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from control_vector_pilot import remove_owned, semantic


class OwnershipTests(unittest.TestCase):
    def test_missing_receipt_requires_confirmed_absence(self):
        with tempfile.TemporaryDirectory() as temporary:
            receipt = Path(temporary) / 'owner.cid'
            with patch('control_vector_pilot.subprocess.run', return_value=SimpleNamespace(returncode=0)):
                with self.assertRaises(RuntimeError):
                    remove_owned(receipt)
            with patch('control_vector_pilot.subprocess.run', return_value=SimpleNamespace(returncode=1)) as run:
                remove_owned(receipt)
                self.assertEqual(run.call_args.args[0][1:3], ['container', 'exists'])

    def test_only_owned_id_removed_and_absence_verified(self):
        with tempfile.TemporaryDirectory() as temporary:
            receipt = Path(temporary) / 'owner.cid'
            identifier = 'a' * 64
            receipt.write_text(identifier)
            with patch('control_vector_pilot.subprocess.run', side_effect=[SimpleNamespace(returncode=0), SimpleNamespace(returncode=1)]) as run:
                remove_owned(receipt)
                self.assertEqual(run.call_args_list[0].args[0], ['podman', 'rm', '--force', identifier])
            with patch('control_vector_pilot.subprocess.run', return_value=SimpleNamespace(returncode=0)):
                with self.assertRaises(RuntimeError):
                    remove_owned(receipt)

    def test_invalid_receipt_never_invokes_engine(self):
        with tempfile.TemporaryDirectory() as temporary:
            receipt = Path(temporary) / 'owner.cid'
            receipt.write_text('unrelated-container')
            with patch('control_vector_pilot.subprocess.run') as run:
                with self.assertRaises(RuntimeError):
                    remove_owned(receipt)
                run.assert_not_called()

    def test_equivalence_keeps_reasoning_and_usage(self):
        response = {'id': 'different', 'choices': [{'finish_reason': 'stop', 'message': {'content': 'x', 'reasoning_content': 'derive'}}], 'usage': {'total_tokens': 10}, 'timings': {'draft_n': 5}}
        self.assertEqual(semantic(response), {'finish': 'stop', 'message': response['choices'][0]['message'], 'usage': response['usage']})


if __name__ == '__main__':
    unittest.main()
