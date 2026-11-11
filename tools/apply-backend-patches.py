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


def apply(work, profile_name, name):
    profile = load(profile_name)
    declaration = profile.get('optional_source_patches', {}).get(name)
    if declaration is None:
        raise ValueError('Unsupported project source patch')
    patch = Path(__file__).with_name(declaration['file'])
    if digest(patch) != declaration['sha256']:
        raise ValueError('Source patch checksum mismatch')
    source = work / 'source'
    for relative, hashes in declaration['source_files'].items():
        if digest(source / relative) != hashes['before']:
            raise ValueError('Patch input source checksum mismatch: ' + relative)
    subprocess.run(['git', 'apply', '--check', str(patch.resolve())], cwd=source, check=True)
    subprocess.run(['git', 'apply', str(patch.resolve())], cwd=source, check=True)
    for relative, hashes in declaration['source_files'].items():
        if digest(source / relative) != hashes['after']:
            raise ValueError('Patch output source checksum mismatch: ' + relative)
    receipt = [{'name': name, **declaration}]
    validate_source_patches(profile, receipt)
    (work / 'applied-patches.json').write_text(json.dumps(receipt, indent=2) + '\n')


if __name__ == '__main__':
    apply(Path(sys.argv[1]), sys.argv[2], sys.argv[3])
