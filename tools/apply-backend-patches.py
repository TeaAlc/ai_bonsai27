#!/usr/bin/env -S python3 -B
"""Apply a hash-pinned optional patch to an extracted, verified source tree."""
import sys
sys.dont_write_bytecode = True
import hashlib
import json
import subprocess
from pathlib import Path
from backend_profile import load, validate_source_patches


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def apply(work, profile_name, *names):
    profile = load(profile_name)
    declarations = profile.get('optional_source_patches', {})
    if not names or any(name not in declarations for name in names):
        raise ValueError('Unsupported project source patch')
    receipt = [{'name': name, **declarations[name]} for name in names]
    validate_source_patches(profile, receipt)
    source = work / 'source'
    patches = []
    for declaration in receipt:
        patch = Path(__file__).with_name(declaration['file'])
        if digest(patch) != declaration['sha256']:
            raise ValueError('Source patch checksum mismatch')
        for relative, hashes in declaration['source_files'].items():
            path = source / relative
            if (digest(path) if path.exists() else None) != hashes['before']:
                raise ValueError('Patch input source checksum mismatch: ' + relative)
        patches.append(str(patch.resolve()))
    subprocess.run(['git', 'apply', '--check', *patches], cwd=source, check=True)
    subprocess.run(['git', 'apply', *patches], cwd=source, check=True)
    for declaration in receipt:
        for relative, hashes in declaration['source_files'].items():
            if digest(source / relative) != hashes['after']:
                raise ValueError('Patch output source checksum mismatch: ' + relative)
    (work / 'applied-patches.json').write_text(json.dumps(receipt, indent=2) + '\n')


if __name__ == '__main__':
    apply(Path(sys.argv[1]), sys.argv[2], *sys.argv[3:])
