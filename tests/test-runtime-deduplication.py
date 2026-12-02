#!/usr/bin/env -S python3 -B
"""Packing must preserve bytes, library versions and relocated backend paths."""
import sys
sys.dont_write_bytecode = True
import hashlib
import importlib.util
import shutil
import tempfile
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('dedup', PROJECT / 'tools/deduplicate-runtime.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
with tempfile.TemporaryDirectory(dir='/tmp/bonsai27', prefix='dedup-test.') as directory:
    root = Path(directory) / 'pack'
    for backend in ('ampere-ada', 'blackwell', 'ada-source', 'blackwell-source', 'experimental/sm120'):
        lib = root / backend / 'lib'
        lib.mkdir(parents=True)
        (lib / 'libsame.so.12').write_bytes(b'identical library')
        (lib / 'libversion.so.12').write_bytes(backend.encode().ljust(32, b' '))
        (lib / 'libsame.so').symlink_to('libsame.so.12')
        (lib.parent / 'SHA256SUMS').write_text('preserved inventory\n')
    # Equal contents with different permissions must retain their modes.
    (root / 'ampere-ada/lib/libmode.so').write_bytes(b'identical library')
    (root / 'ampere-ada/lib/libmode.so').chmod(0o700)
    # Two repeated permission groups with identical names must not overwrite
    # one another in the shared store.
    for backend in ('ampere-ada', 'blackwell', 'ada-source', 'blackwell-source'):
        path = root / backend / 'lib/libpermissions.so'
        path.write_bytes(b'permission groups')
        path.chmod(0o600 if backend in ('ampere-ada', 'blackwell') else 0o644)
    before = {p.relative_to(root): (hashlib.sha256(p.read_bytes()).hexdigest(), p.stat().st_mode)
              for p in root.rglob('*') if p.is_file()}
    assert module.deduplicate(root) == 4 * len(b'identical library') + 2 * len(b'permission groups')
    assert not (root / 'ampere-ada/lib/libmode.so').is_symlink()
    assert all(not p.is_symlink() for p in root.glob('*/lib/libversion.so.12'))
    # Mimic COPY --from to a new final-stage filesystem, preserving symlinks.
    final = Path(directory) / 'final'
    shutil.copytree(root, final, symlinks=True)
    shutil.rmtree(root)
    for name, expected in before.items():
        path = final / name
        assert (hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mode) == expected, name
    assert module.deduplicate(final) == 0
    # Optional source backends may both be absent in published-only builds.
    shutil.rmtree(final / 'ada-source')
    shutil.rmtree(final / 'blackwell-source')
    shutil.rmtree(final / 'experimental')
    assert module.deduplicate(final) == 0
image = (PROJECT / 'Containerfile').read_text()
assert image.index('AS backend-pack') < image.index('RUN python3 -B /tmp/deduplicate-runtime.py')
assert 'COPY --from=backend-pack /packed/opt/bonsai/ /opt/bonsai/' in image
assert '!tools/deduplicate-runtime.py' in (PROJECT / '.containerignore').read_text()
print('Passed byte/mode preservation, distinct versions, relocation and optional backends.')
