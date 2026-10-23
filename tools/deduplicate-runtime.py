#!/usr/bin/env -S python3 -B
"""Share identical backend libraries in the disposable image packing stage."""
import sys
sys.dont_write_bytecode = True
import hashlib
import os
from pathlib import Path


def deduplicate(root):
    # Keep distinct versions and every backend's original search path. Never
    # apply this transformation to the verified source bundles on the host.
    groups = {}
    for backend in ('ampere-ada', 'blackwell', 'ada-source', 'blackwell-source'):
        for path in sorted((root / backend / 'lib').glob('*.so*')):
            if path.is_file() and not path.is_symlink():
                groups.setdefault((path.stat().st_size, path.stat().st_mode), []).append(path)
    saved = 0
    for (size, mode), paths in groups.items():
        if len(paths) < 2:
            continue
        by_digest = {}
        for path in paths:
            with path.open('rb') as stream:
                digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            by_digest.setdefault(digest, []).append(path)
        for digest, duplicates in by_digest.items():
            if len(duplicates) < 2:
                continue
            shared = root / 'shared-libs' / digest / duplicates[0].name
            if shared.exists() and shared.stat().st_mode != mode:
                shared = shared.with_name(f'{mode:o}-{shared.name}')
            shared.parent.mkdir(parents=True, exist_ok=True)
            duplicates[0].rename(shared)
            for path in duplicates:
                if path.exists():
                    path.unlink()
                path.symlink_to(os.path.relpath(shared, path.parent))
            saved += size * (len(duplicates) - 1)
    print(f'Backend library deduplication: saved {saved} bytes ({saved / 2**30:.2f} GiB).')
    return saved


if __name__ == '__main__':
    deduplicate(Path(sys.argv[1]))
