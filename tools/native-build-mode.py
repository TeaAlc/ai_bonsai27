#!/usr/bin/env -S python3 -B
"""Reject resumes whose objects were compiled with different frozen inputs."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
from pathlib import Path
from backend_profile import load, validate_source_patches


def check(work, name, patches, resume, helpers=None):
    profile = load(name)
    if name == 'bonsai-inference' and not patches:
        patches = profile['required_source_patches']
    selected = [{'name': patch, **profile.get('optional_source_patches', {})[patch]} for patch in patches]
    validate_source_patches(profile, selected)
    helpers = helpers or Path(__file__).parent
    mode = {'schema_version': 1, 'profile': name, 'inputs': profile, 'source_patches': selected,
            'helpers': {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                        for path in sorted(helpers.iterdir()) if path.is_file()}}
    path = work / 'source-mode.json'
    if resume:
        if not path.is_file() or json.loads(path.read_text()) != mode:
            raise ValueError('Resume inputs differ or provenance is missing; start a fresh build')
    else:
        if path.exists():
            raise ValueError('Fresh build mode receipt already exists')
        path.write_text(json.dumps(mode, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('profile', choices=('ada', 'blackwell', 'ada-reasoning', 'bonsai-inference'))
    parser.add_argument('--patch', action='append', default=[])
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    check(args.work, args.profile, args.patch, args.resume)
