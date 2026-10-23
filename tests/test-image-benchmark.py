#!/usr/bin/env -S python3 -B
"""Warm timing eligibility: every shape must be warmed before measured work."""
import sys
sys.dont_write_bytecode = True
import copy
import importlib.util
from pathlib import Path
import unittest


def module(name, file):
    spec=importlib.util.spec_from_file_location(name,Path(__file__).with_name(file))
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result)
    return result


benchmark=module('image_benchmark','benchmark-image.py')
auditor=module('image_audit','audit-image.py')


class WarmBenchmarks(unittest.TestCase):
    def report(self):
        report={'protocol':2,'warmup_count_per_resolution':2,'warmups':[],'records':[],'quality_records':[]}
        for sequence,(phase,name,args) in enumerate(benchmark.request_plan(),1):
            group='warmups' if phase=='warmup' else 'records' if phase=='measurement' else 'quality_records'
            report[group].append({'phase':phase,'name':name,'arguments':args,'sequence':sequence,
                                  'success':True,'utc':f'{sequence:03d}','end_utc':f'{sequence:03d}'})
        return report

    def test_warm_each_resolution_and_quality(self):
        report=self.report()
        self.assertTrue(auditor.verify_warmups(report))
        self.assertEqual(len(report['records']),6)
        self.assertEqual(len(report['quality_records']),4)
        self.assertTrue(all(r['arguments']['width']==512 for r in report['quality_records']))

    def test_missing_failed_or_duplicate_warmup(self):
        for change in ('missing','failed','duplicate','late'):
            report=self.report()
            if change=='missing':report['warmups'].pop()
            if change=='failed':report['warmups'][0]['success']=False
            if change=='duplicate':report['warmups'][1]['name']=report['warmups'][0]['name']
            if change=='late':report['warmups'][0]['end_utc']='999'
            with self.subTest(change=change),self.assertRaises(ValueError):
                auditor.verify_warmups(report)

    def test_historical_results_are_not_called_warm(self):
        self.assertFalse(auditor.verify_warmups({'records':[]}))

    def test_rubric_is_explicit_and_shared(self):
        cases=benchmark.CASES['quality_cases']
        self.assertEqual(len({c['id'] for c in cases}),4)
        self.assertEqual(sum(len(c['criteria']) for c in cases),40)
        self.assertTrue(all(len(c['prompt'].split())>90 for c in cases))


if __name__=='__main__':unittest.main()
