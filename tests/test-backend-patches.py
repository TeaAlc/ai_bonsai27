#!/usr/bin/env -S python3 -B
"""Check patch input integrity, exact outputs, and legacy/optional provenance."""
import sys
sys.dont_write_bytecode = True
import hashlib
import copy
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / 'tools'
sys.path.insert(0, str(TOOLS))
from backend_profile import load, validate_source_patches
spec = importlib.util.spec_from_file_location('apply_patches', TOOLS / 'apply-backend-patches.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
mode_spec = importlib.util.spec_from_file_location('build_mode', TOOLS / 'native-build-mode.py')
mode = importlib.util.module_from_spec(mode_spec)
mode_spec.loader.exec_module(mode)


class PatchTests(unittest.TestCase):
    def test_resume_rejects_patch_transitions_and_missing_receipts(self):
        with tempfile.TemporaryDirectory(dir='/tmp/bonsai27') as temp:
            work = Path(temp)
            helpers = work / 'helpers'
            helpers.mkdir()
            (helpers / 'compile.sh').write_text('fixed compiler input')
            with self.assertRaisesRegex(ValueError, 'provenance is missing'):
                mode.check(work, 'blackwell', [], True, helpers)
            mode.check(work, 'blackwell', ['mtp-probabilities'], False, helpers)
            mode.check(work, 'blackwell', ['mtp-probabilities'], True, helpers)
            with self.assertRaisesRegex(ValueError, 'Resume inputs differ'):
                mode.check(work, 'blackwell', ['mtp-probabilities-utf8'], True, helpers)
            changed = copy.deepcopy(load('blackwell'))
            changed['cmake_options']['GGML_CUDA_FA'] = 'OFF'
            with patch.object(mode, 'load', return_value=changed):
                with self.assertRaisesRegex(ValueError, 'Resume inputs differ'):
                    mode.check(work, 'blackwell', ['mtp-probabilities'], True, helpers)
            with self.assertRaisesRegex(ValueError, 'Resume inputs differ'):
                mode.check(work, 'blackwell', [], True, helpers)
            (helpers / 'compile.sh').write_text('changed compiler input')
            with self.assertRaisesRegex(ValueError, 'Resume inputs differ'):
                mode.check(work, 'blackwell', ['mtp-probabilities'], True, helpers)
            (work / 'source-mode.json').unlink()
            mode.check(work, 'blackwell', [], False, helpers)
            with self.assertRaisesRegex(ValueError, 'Resume inputs differ'):
                mode.check(work, 'blackwell', ['mtp-probabilities'], True, helpers)

    def test_legacy_and_exact_receipt(self):
        profile = load('blackwell')
        validate_source_patches(profile, [])
        record = {'name': 'mtp-probabilities', **profile['optional_source_patches']['mtp-probabilities']}
        validate_source_patches(profile, [record])
        for records in ([record, record], [{'name': 'unknown'}], [{**record, 'sha256': '0' * 64}]):
            with self.assertRaises(ValueError):
                validate_source_patches(profile, records)
        with self.assertRaises(ValueError):
            validate_source_patches(load('ada'), [record])
        self.assertEqual(hashlib.sha256((TOOLS / record['file']).read_bytes()).hexdigest(), record['sha256'])
        updated = {'name': 'mtp-probabilities-utf8', **profile['optional_source_patches']['mtp-probabilities-utf8']}
        validate_source_patches(profile, [updated])
        self.assertEqual(hashlib.sha256((TOOLS / updated['file']).read_bytes()).hexdigest(), updated['sha256'])
        with self.assertRaises(ValueError):
            validate_source_patches(profile, [record, updated])

    def test_verified_application_and_tamper(self):
        with tempfile.TemporaryDirectory(dir='/tmp/bonsai27') as temp:
            work = Path(temp)
            (work / 'source').mkdir()
            source = work / 'source/example.cpp'
            source.write_text('before\n')
            patch_file = work / 'change.patch'
            patch_file.write_text('--- a/example.cpp\n+++ b/example.cpp\n@@ -1 +1 @@\n-before\n+after\n')
            sha = lambda value: hashlib.sha256(value).hexdigest()
            declaration = {'file': patch_file.name, 'sha256': sha(patch_file.read_bytes()),
                           'source_files': {'example.cpp': {'before': sha(b'before\n'), 'after': sha(b'after\n')}}}
            profile = {'optional_source_patches': {'fixture': declaration}}
            with patch.object(module, '__file__', str(work / 'apply-backend-patches.py')), patch.object(module, 'load', return_value=profile):
                module.apply(work, 'blackwell', 'fixture')
                self.assertEqual(source.read_text(), 'after\n')
                self.assertTrue((work / 'applied-patches.json').is_file())
                with self.assertRaises(ValueError):
                    module.apply(work, 'blackwell', 'fixture')
                source.write_text('before\n')
                patch_file.write_text('tampered')
                with self.assertRaises(ValueError):
                    module.apply(work, 'blackwell', 'fixture')
                self.assertEqual(source.read_text(), 'before\n')


if __name__ == '__main__':
    Path('/tmp/bonsai27').mkdir(parents=True, exist_ok=True)
    unittest.main()
