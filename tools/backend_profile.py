#!/usr/bin/env -S python3 -B
"""Read the allowlisted pinned native compilation profiles."""
import sys
sys.dont_write_bytecode = True
import json
from pathlib import Path


def load(name):
    if name not in ('ada', 'blackwell', 'ada-reasoning', 'bonsai-inference'):
        raise ValueError('Unknown backend profile')
    profiles = json.loads(Path(__file__).with_name('backend-profiles.json').read_text())
    profile = profiles[name]
    if name == 'bonsai-inference':
        base = profiles[profile['base']]
        profile = {**base, **profile, 'optional_source_patches': {
            **base['optional_source_patches'], **profile['optional_source_patches']},
            'cmake_options': {**base['cmake_options'], **profile['cmake_options']}}
    return profile


def validate_source_patches(profile, patches):
    """Accept legacy builds and exact allowlisted project patch receipts."""
    if not isinstance(patches, list):
        raise ValueError('Source patches must be a list')
    seen = set()
    modified_files = set()
    for record in patches:
        name = record.get('name')
        expected = profile.get('optional_source_patches', {}).get(name)
        if name in seen or expected is None or record != {'name': name, **expected}:
            raise ValueError('Unpinned or duplicate source patch')
        seen.add(name)
        if modified_files.intersection(record['source_files']):
            raise ValueError('Overlapping source patch revisions')
        modified_files.update(record['source_files'])
    if not set(profile.get('required_source_patches', [])).issubset(seen):
        raise ValueError('Missing required experimental source patch')


if __name__ == '__main__':
    profile = load(sys.argv[1])
    field = sys.argv[2]
    if field == 'patch-files':
        for name in profile['required_source_patches']:
            print(profile['optional_source_patches'][name]['file'])
    elif field == 'patch-names':
        print('\n'.join(profile['required_source_patches']))
    else:
        print(profile['architectures'][0] if field == 'architecture' else profile[field])
