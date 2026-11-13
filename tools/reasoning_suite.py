"""Outcome-independent expansion of the frozen original benchmark selection."""
import sys
sys.dont_write_bytecode = True
import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT / 'tests/reasoning-data/stratified60.json'
PARENT_SHA256 = '88832da898449ad00bc7b22533a1b2958fdf2278b05a00db8d03cd6c376a97f7'


def expanded_suite(parent_path=PARENT):
    material = parent_path.read_bytes()
    if hashlib.sha256(material).hexdigest() != PARENT_SHA256:
        raise ValueError('Frozen parent fixture checksum mismatch')
    parent = json.loads(material)
    result = copy.deepcopy(parent)
    result['schema_version'] = 3
    result['selection'] = ('Frozen original dev60 plus original holdout60; all become development '
                           'tasks, with no outcome-based selection or relabeling. Warmups unchanged.')
    result['quotas_per_tier'] = {key: value * 2 for key, value in parent['quotas_per_tier'].items()}
    result['expansion'] = {
        'parent_fixture': 'tests/reasoning-data/stratified60.json',
        'parent_sha256': PARENT_SHA256,
        'tasks': 120,
        'membership': {row['id']: row['split'] for row in parent['cases'] if row['split'] != 'warmup'},
        'notice': 'The former holdout is consumed as development data; this is not independent holdout validation.'}
    for row in result['cases']:
        if row['split'] == 'holdout':
            row['split'] = 'dev'
    return result
