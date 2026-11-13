#!/usr/bin/env -S python3 -B
"""Keep the experimental SM89 source identity separate and patch-mandatory."""
import sys
sys.dont_write_bytecode = True
import json
import runpy
from unittest.mock import patch
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from backend_profile import load, validate_source_patches


class ExperimentalProfileTests(unittest.TestCase):
    def test_independent_source_and_architecture(self):
        experiment, ada, blackwell = (load(name) for name in ('ada-reasoning', 'ada', 'blackwell'))
        self.assertEqual(experiment['source_revision'], blackwell['source_revision'])
        self.assertNotEqual(experiment['source_revision'], ada['source_revision'])
        self.assertEqual(experiment['architectures'], ['89-real'])
        self.assertEqual(experiment['cmake_options']['CMAKE_CUDA_ARCHITECTURES'], '89-real')
        self.assertEqual(blackwell['architectures'], ['120-real'])
        self.assertNotIn('required_source_patches', ada)

    def test_patch_is_mandatory_and_exact(self):
        profile = load('ada-reasoning')
        record = {'name': 'reasoning-controls', **profile['optional_source_patches']['reasoning-controls']}
        validate_source_patches(profile, [record])
        for patches in ([], [dict(record, sha256='0' * 64)], [record, record]):
            with self.assertRaises(ValueError):
                validate_source_patches(profile, patches)
        with self.assertRaises(ValueError):
            validate_source_patches(load('ada'), [record])

    def test_receipt_rejects_profile_label_without_packaged_runtime(self):
        with tempfile.TemporaryDirectory(dir='/tmp/bonsai27') as directory:
            root = Path(directory)
            for backend in ('blackwell', 'ampere-ada'):
                manifest = root/'data/backends'/backend/'runtime/SHA256SUMS'
                manifest.parent.mkdir(parents=True)
                manifest.write_text('fixture')
            labels = {'org.opencontainers.image.version': '1.0.0',
                      'org.opencontainers.image.revision': 'fixture',
                      'io.bonsai.git.dirty': 'true',
                      'org.opencontainers.image.source': 'https://github.com/TeaAlc/ai_bonsai27',
                      'io.bonsai.backend.ada-profile': 'ada-reasoning'}
            (root/'image.json').write_text(json.dumps([{'Config': {'Labels': labels}}]))
            script = Path(__file__).resolve().parents[1]/'tools/build-receipt.py'
            args = [str(script), str(root), '1.0.0', 'fixture', 'true', str(root/'receipt.json')]
            with patch.object(sys, 'argv', args):
                with self.assertRaisesRegex(ValueError, 'profile label differs'):
                    runpy.run_path(str(script))
            self.assertFalse((root/'receipt.json').exists())

    def test_resume_rejects_other_architecture_and_profile(self):
        import importlib.util
        path = Path(__file__).resolve().parents[1] / 'tools/native-build-mode.py'
        spec = importlib.util.spec_from_file_location('native_mode', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory(dir='/tmp/bonsai27') as directory:
            work = Path(directory)
            module.check(work, 'ada-reasoning', ['reasoning-controls'], False)
            module.check(work, 'ada-reasoning', ['reasoning-controls'], True)
            with self.assertRaises(ValueError):
                module.check(work, 'blackwell', ['reasoning-controls'], True)
            with self.assertRaises(ValueError):
                module.check(work, 'ada-reasoning', [], True)


if __name__ == '__main__':
    unittest.main()
