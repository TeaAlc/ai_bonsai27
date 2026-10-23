#!/usr/bin/env -S python3 -B
"""Reject unproven shape warmups, including equal-width/different-height cases."""
import sys
sys.dont_write_bytecode = True
import importlib.util
from pathlib import Path
import unittest

p=Path(__file__).with_name('audit-image-formats.py')
spec=importlib.util.spec_from_file_location('format_audit',p);audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)


class ShapeWarmups(unittest.TestCase):
    def shape(self):
        return dict(size='512x768',records=[dict(phase='warmup' if n<2 else 'measurement',success=True,
            sequence=n+1,arguments={'size':'512x768'},utc=f'2026-10-23T10:00:0{n*2}Z',
            end_utc=f'2026-10-23T10:00:0{n*2+1}Z') for n in range(3)])

    def test_valid(self):
        audit.warm_shape(self.shape())

    def test_missing_failed_late_duplicate_wrong_shape(self):
        for issue in ('missing','failed','late','duplicate','wrong_height'):
            s=self.shape()
            if issue=='missing':s['records'].pop(0)
            if issue=='failed':s['records'][0]['success']=False
            if issue=='late':s['records'][1]['end_utc']='2026-10-23T11:00:00Z'
            if issue=='duplicate':s['records'][1]['sequence']=1
            if issue=='wrong_height':s['records'][0]['arguments']['size']='512x384'
            with self.subTest(issue=issue),self.assertRaises(ValueError):audit.warm_shape(s)


class SeedSchedule(unittest.TestCase):
    def test_extra_seed_sets_preserve_original_and_declared_counts(self):
        import json
        spec=importlib.util.spec_from_file_location('format_benchmark',p.with_name('benchmark-image-formats.py'))
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        cases=json.loads(p.with_name('image-cases.json').read_text())
        jobs=module.build_jobs({'protocol':{'quality_seed_offsets':[0,1000], 'quality_per_shape':8}},cases)
        self.assertEqual(len(jobs),13)
        self.assertEqual(jobs[5][1:4],('quality-relations',cases['quality_cases'][0]['prompt'],101))
        self.assertEqual(jobs[9][1:4],('quality-relations-seed-1101',cases['quality_cases'][0]['prompt'],1101))
        for offsets,count in (([0,0],8),([-1],4),([True],4),([0,1000],4)):
            with self.subTest(offsets=offsets),self.assertRaises(ValueError):
                module.build_jobs({'protocol':{'quality_seed_offsets':offsets,'quality_per_shape':count}},cases)


if __name__=='__main__':unittest.main()
