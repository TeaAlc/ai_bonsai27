#!/usr/bin/env -S python3 -B
"""Check fit-only geometry, aligned state contracts and fixture isolation."""
import sys
sys.dont_write_bytecode = True
import copy
import json
import unittest
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from analyze_reasoning_geometry import analyze


class GeometryTests(unittest.TestCase):
    def test_test_values_cannot_change_fit_transform(self):
        metadata=[]
        for split in ('fit','test'):
            for i in range(12):
                for style in ('direct','verbose','necessary'):
                    for boundary in (1,2):
                        metadata.append(dict(id=f'{split}-{i}',split=split,
                            domain='math' if i<6 else 'code',style=style,boundary=boundary,
                            trace_incremental_tokens=10+boundary))
        states=np.random.default_rng(29).normal(size=(144,20))
        original=analyze(states,metadata)
        changed=states.copy();changed[72:]*=100
        other=analyze(changed,metadata)
        self.assertEqual(original['fit_explained_variance_fraction'],other['fit_explained_variance_fraction'])
        self.assertEqual(original['states'][:72],other['states'][:72])
        self.assertNotEqual(original['test_tasks'],other['test_tasks'])
        self.assertIsNone(original['token_savings'])
        self.assertFalse(original['quality_acceptance'])
        broken=copy.deepcopy(metadata);broken[-1]['boundary']=1
        with self.assertRaises(ValueError):analyze(states,broken)

    def test_frozen_tasks_are_distinct_and_balanced(self):
        data=json.loads((ROOT/'data/research/strategic-20261112/independent-geometry-cases.json').read_text())
        cases=data['cases']
        self.assertEqual(len({r['prompt'] for r in cases}),24)
        for split in ('fit','test'):
            for domain in ('math','code'):
                self.assertEqual(sum(r['split']==split and r['domain']==domain for r in cases),6)
        self.assertTrue(all(len(p)==2 for r in cases for p in r['traces'].values()))


if __name__=='__main__':unittest.main()
