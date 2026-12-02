#!/usr/bin/env -S python3 -B
"""Check an allowlisted native runtime inventory and pinned build provenance."""
import sys
sys.dont_write_bytecode = True
import hashlib
import importlib.util
import json
import re
from pathlib import Path

from backend_profile import load, validate_source_patches


def verify(root, name, required_patches_only=False):
    profile = load(name)
    label = {"ada": "Ada", "blackwell": "Blackwell", "ada-reasoning": "Ada reasoning",
             "bonsai-inference": "Bonsai-Inference"}[name]
    root = Path(root)
    module_path = Path(__file__).with_name('verify-backend.py')
    spec = importlib.util.spec_from_file_location('backend_inventory', module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    manifest = module.verify(root)
    record = json.loads((root / 'build.json').read_text())
    source_patches = record.get('source_patches', [])
    validate_source_patches(profile, source_patches)
    if required_patches_only and [patch['name'] for patch in source_patches] != profile['required_source_patches']:
        raise ValueError(f'Expected the exact {label} release patch series in order')
    if profile.get('required_source_patches') and record.get('profile') != name:
        raise ValueError('Experimental runtime profile is missing or mislabeled')
    if any(patch['name'] == 'reasoning-controls' for patch in source_patches):
        tests = record.get('reasoning_controls_tests', {})
        log = root / 'TESTS/reasoning-controls.log'
        expected_vocabulary = '63ed952ff338996cf0bdf24a7b10015124273f75c6dc9bb427356aa3f67ec62c'
        if (tests.get('executable') != 'TESTS/test-reasoning-budget'
                or not (root / 'TESTS/test-reasoning-budget').is_file()
                or tests.get('executable_sha256') != hashlib.sha256((root / 'TESTS/test-reasoning-budget').read_bytes()).hexdigest()
                or tests.get('vocabulary') != 'models/ggml-vocab-qwen35.gguf'
                or tests.get('vocabulary_sha256') != expected_vocabulary
                or tests.get('log') != 'TESTS/reasoning-controls.log'
                or not log.is_file()
                or tests.get('log_sha256') != hashlib.sha256(log.read_bytes()).hexdigest()
                or 'Experimental control vocabulary, phase, margin, clone/copy/replay tests passed' not in log.read_text()):
            raise ValueError('Missing or invalid experimental reasoning control tests')
    expected = {key: profile[key] for key in ('source_revision', 'source_sha256', 'compiler_image', 'architectures')}
    for key, value in expected.items():
        if record.get(key) != value:
            raise ValueError(f'unpinned {label} source build: {key}')
    # Check actual compiler cache entries as well as the declared architecture.
    # This rejects a mistakenly packaged Ada build before it reaches an image.
    cache = dict(re.findall(r'^([A-Za-z_][A-Za-z0-9_]*):[^=\r\n]+=([^\r\n]*)$', record.get('cmake_cache', ''), re.MULTILINE))
    options = profile['cmake_options']
    for key, value in options.items():
        if cache.get(key) != value:
            raise ValueError(f'unpinned {label} compiler option: {key}')
    required = ('bin/llama-server', 'lib/libggml-cuda.so.0', 'lib/libnccl.so.2',
                'LICENSES/llama.cpp-LICENSE.txt', 'LICENSES/NCCL-copyright.txt')
    for name in required:
        if not (root / name).is_file():
            raise ValueError(f'missing {label} source runtime file: {name}')
    for license_name in profile["licenses"]:
        if not (root / "LICENSES" / license_name).is_file():
            raise ValueError(f"Missing required license: {license_name}")
    return manifest


if __name__ == '__main__':
    try:
        options = sys.argv[3:]
        if options not in ([], ['--required-patches-only']):
            raise ValueError('Usage: verify-source.py RUNTIME PROFILE [--required-patches-only]')
        print(verify(sys.argv[1], sys.argv[2], bool(options)))
    except Exception as error:
        print(f'Error: {error}', file=sys.stderr)
        sys.exit(2)
