#!/usr/bin/env -S python3 -B
"""The optional runtime must reject changed files, pins, and architectures."""
import sys
sys.dont_write_bytecode = True
import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('blackwell_source', Path(__file__).resolve().parents[1] / 'tools/verify-blackwell-source.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir='/tmp/bonsai27')
        self.root = Path(self.temp.name)
        for name in ('bin/llama-server', 'lib/libggml-cuda.so.0', 'lib/libnccl.so.2',
                     'LICENSES/llama.cpp-LICENSE.txt', 'LICENSES/NCCL-copyright.txt'):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('fixture')
        self.record = {key: module.PROFILE[key] for key in ('source_revision', 'source_sha256', 'compiler_image', 'architectures')}
        self.record['cmake_cache'] = ''.join(f'{key}:STRING={value}\n' for key, value in module.PROFILE['cmake_options'].items())
        for license_name in module.PROFILE['licenses']:
            (self.root / 'LICENSES' / license_name).write_text('fixture')
        self.write_inventory()

    def tearDown(self):
        self.temp.cleanup()

    def write_inventory(self):
        (self.root / 'build.json').write_text(json.dumps(self.record))
        entries = []
        for path in sorted(self.root.rglob('*')):
            if path.is_file() and path.name != 'SHA256SUMS':
                entries.append(hashlib.sha256(path.read_bytes()).hexdigest() + '  ' + str(path.relative_to(self.root)))
        (self.root / 'SHA256SUMS').write_text('\n'.join(entries) + '\n')

    def test_valid(self):
        self.assertEqual(len(module.verify(self.root)), 64)

    def test_changed_file(self):
        (self.root / 'bin/llama-server').write_text('changed')
        with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
            module.verify(self.root)

    def test_unlisted_file(self):
        (self.root / 'lib/unlisted.so').write_text('extra')
        with self.assertRaisesRegex(ValueError, 'inventory mismatch'):
            module.verify(self.root)

    def test_compiler_cache_with_comments_and_blank_lines(self):
        self.record['cmake_cache'] = '# Generated CMake cache\n// option descriptions\n\n' + self.record['cmake_cache']
        self.write_inventory()
        self.assertEqual(len(module.verify(self.root)), 64)

    def test_wrong_actual_compiler_architecture(self):
        self.record['cmake_cache'] = self.record['cmake_cache'].replace('120-real', '89-real')
        self.write_inventory()
        with self.assertRaisesRegex(ValueError, 'Blackwell compiler option'):
            module.verify(self.root)

    def test_experimental_controls_require_bound_executable_and_log(self):
        declaration = module.PROFILE['optional_source_patches']['reasoning-controls']
        self.record['source_patches'] = [{'name': 'reasoning-controls', **declaration}]
        self.write_inventory()
        with self.assertRaisesRegex(ValueError, 'reasoning control tests'):
            module.verify(self.root)
        log = self.root / 'TESTS/reasoning-controls.log'
        log.parent.mkdir()
        log.write_text('Experimental control vocabulary, phase, margin, clone/copy/replay tests passed')
        executable = self.root / 'TESTS/test-reasoning-budget'
        executable.write_text('fixture executed test binary')
        receipt = {
            'executable': 'TESTS/test-reasoning-budget',
            'executable_sha256': hashlib.sha256(executable.read_bytes()).hexdigest(),
            'vocabulary': 'models/ggml-vocab-qwen35.gguf',
            'vocabulary_sha256': '63ed952ff338996cf0bdf24a7b10015124273f75c6dc9bb427356aa3f67ec62c',
            'log': 'TESTS/reasoning-controls.log',
            'log_sha256': hashlib.sha256(log.read_bytes()).hexdigest(),
        }
        self.record['reasoning_controls_tests'] = receipt
        self.write_inventory()
        self.assertEqual(len(module.verify(self.root)), 64)
        for key in ('executable_sha256', 'vocabulary_sha256', 'log_sha256'):
            value = receipt[key]
            receipt[key] = '0' * 64
            self.write_inventory()
            with self.assertRaisesRegex(ValueError, 'reasoning control tests'):
                module.verify(self.root)
            receipt[key] = value
        executable.write_text('different binary despite refreshed inventory')
        self.write_inventory()
        with self.assertRaisesRegex(ValueError, 'reasoning control tests'):
            module.verify(self.root)

    def test_wrong_pin_and_architecture(self):
        for key, value in [('source_revision', 'unreviewed'), ('source_sha256', 'unverified'),
                           ('compiler_image', 'latest'), ('architectures', ['86-real'])]:
            original = self.record[key]
            self.record[key] = value
            self.write_inventory()
            with self.assertRaisesRegex(ValueError, 'unpinned Blackwell source'):
                module.verify(self.root)
            self.record[key] = original


if __name__ == '__main__':
    unittest.main()
