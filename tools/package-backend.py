#!/usr/bin/env -S python3 -B
"""Package the pinned compiler output, runtime libraries, and licenses."""
import sys
sys.dont_write_bytecode = True
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from backend_profile import load, validate_source_patches

profile = load(sys.argv[2])
work = Path(sys.argv[1])
patch_receipt = work / 'applied-patches.json'
patches = json.loads(patch_receipt.read_text()) if patch_receipt.exists() else []
validate_source_patches(profile, patches)
mode_path = work / 'source-mode.json'
if mode_path.exists():
    mode = json.loads(mode_path.read_text())
    if mode.get('inputs') != profile or mode.get('profile') != sys.argv[2] or mode.get('source_patches') != patches:
        raise ValueError('Source mode and applied patch receipts differ')
for patch in patches:
    for relative, hashes in patch['source_files'].items():
        if hashlib.sha256((work / 'source' / relative).read_bytes()).hexdigest() != hashes['after']:
            raise ValueError('Packaged source does not match patch receipt')
root = work / 'runtime'
for directory in ('bin', 'lib', 'LICENSES'):
    (root / directory).mkdir(parents=True, exist_ok=True)
for name in ('llama-server', 'test-backend-ops'):
    shutil.copy2(work / 'build/bin' / name, root / 'bin' / name)
# Dereference SONAME links: the inventory verifier rejects symlinks.
for path in (work / 'build/bin').glob('*.so*'):
    if path.name.endswith('.so.0') or (not path.is_symlink() and path.name.endswith('.so')):
        shutil.copy2(path.resolve(), root / 'lib' / path.name)
for name in ('libcudart.so.12', 'libcublas.so.12', 'libcublasLt.so.12'):
    shutil.copy2((Path('/usr/local/cuda/lib64') / name).resolve(), root / 'lib' / name)
for name in ('libgomp.so.1', 'libnccl.so.2'):
    shutil.copy2((Path('/usr/lib/x86_64-linux-gnu') / name).resolve(), root / 'lib' / name)
licenses = {
    'libgomp-copyright.txt': '/usr/share/doc/libgomp1/copyright',
    'llama.cpp-LICENSE.txt': work / 'source/LICENSE',
    'cuda-cudart-copyright.txt': '/usr/share/doc/cuda-cudart-12-8/copyright',
    'cublas-copyright.txt': '/usr/share/doc/libcublas-12-8/copyright',
    'NCCL-copyright.txt': '/usr/share/doc/libnccl2/copyright',
}
for name, source in licenses.items():
    shutil.copy2(source, root / 'LICENSES' / name)
record = {
    'profile': sys.argv[2],
    'source_patches': patches,
    **{key: profile[key] for key in ('source_revision', 'source_sha256', 'compiler_image', 'architectures')},
    'cmake_cache': (work / 'build/CMakeCache.txt').read_text(),
    'compiler_helpers': {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                         for path in sorted(Path(__file__).parent.iterdir()) if path.is_file()},
    'packages': subprocess.check_output(['dpkg-query', '-W'], text=True),
}
if any(patch['name'] == 'reasoning-controls' for patch in patches):
    test_log = work / 'reasoning-controls-tests.log'
    success = 'Experimental control vocabulary, phase, margin, clone/copy/replay tests passed'
    if success not in test_log.read_text():
        raise ValueError('Experimental controls require completed vocabulary tests')
    vocabulary_sha = hashlib.sha256((work / 'source/models/ggml-vocab-qwen35.gguf').read_bytes()).hexdigest()
    if vocabulary_sha != '63ed952ff338996cf0bdf24a7b10015124273f75c6dc9bb427356aa3f67ec62c':
        raise ValueError('Unpinned reasoning control test vocabulary')
    (root / 'TESTS').mkdir(exist_ok=True)
    shutil.copy2(test_log, root / 'TESTS/reasoning-controls.log')
    shutil.copy2(work / 'build/bin/test-reasoning-budget', root / 'TESTS/test-reasoning-budget')
    record['reasoning_controls_tests'] = {
        'executable': 'TESTS/test-reasoning-budget',
        'executable_sha256': hashlib.sha256((work / 'build/bin/test-reasoning-budget').read_bytes()).hexdigest(),
        'vocabulary': 'models/ggml-vocab-qwen35.gguf',
        'vocabulary_sha256': vocabulary_sha,
        'log': 'TESTS/reasoning-controls.log',
        'log_sha256': hashlib.sha256(test_log.read_bytes()).hexdigest(),
    }
(root / 'build.json').write_text(json.dumps(record, indent=2) + '\n')
entries = []
for path in sorted(root.rglob('*')):
    if path.is_file() and path.name != 'SHA256SUMS':
        with path.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        entries.append(digest + '  ' + str(path.relative_to(root)))
(root / 'SHA256SUMS').write_text('\n'.join(entries) + '\n')
print('Packaged', root)
