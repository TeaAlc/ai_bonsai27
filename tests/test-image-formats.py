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


if __name__=='__main__':unittest.main()
