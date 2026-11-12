#!/usr/bin/env -S python3 -B
import sys
sys.dont_write_bytecode = True
import json
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from synthetic_report import ROOT,summarize


class GateTests(unittest.TestCase):
    def check_gate(self,mutate,experiment='test'):
        with tempfile.TemporaryDirectory(dir=ROOT/'results') as temp:
            p=Path(temp)
            rows=[dict(id='a',arm=arm,warmup=False,passed=True,normal=True,visible_internal_tag=False,usage={'total_tokens':tokens},seconds=1) for arm,tokens in [('baseline',100),('candidate',40)]]
            report=dict(rows=rows,status='completed',sources_unchanged=True,idle=True,total_issued_tokens=200)
            mutate(report)
            (p/'report.json').write_text(json.dumps(report))
            (p/'plan.json').write_text(json.dumps(dict(experiment=experiment,cases=[{'id':'a'}],arms=[['baseline',{}],['candidate',{}]])))
            (p/'benchmark-index.json').write_text('{}')
            return summarize(p)['selected_for_next_gate']

    def test_terminal_requires_half_and_lower_time(self):
        self.assertIsNone(self.check_gate(lambda r:None,'python-terminal'))
        self.assertEqual(self.check_gate(lambda r:r['rows'][1].update(seconds=0.5),'python-terminal'),'candidate')
        def below_half(r):
            r['rows'][1]['usage']['total_tokens']=51
            r['rows'][1]['seconds']=0.5
        self.assertIsNone(self.check_gate(below_half,'python-terminal'))

    def test_complete_savings_pass(self):self.assertEqual(self.check_gate(lambda r:None),'candidate')
    def test_quality_loss_fails(self):self.assertIsNone(self.check_gate(lambda r:r['rows'][1].update(passed=False)))
    def test_partial_fails(self):self.assertIsNone(self.check_gate(lambda r:r.update(status='incomplete')))
    def test_unknown_cost_fails(self):self.assertIsNone(self.check_gate(lambda r:r.update(total_issued_tokens=None)))
    def test_cap_fails(self):self.assertIsNone(self.check_gate(lambda r:r['rows'][1].update(normal=False)))
    def test_changed_sources_fail(self):self.assertIsNone(self.check_gate(lambda r:r.update(sources_unchanged=False)))

if __name__=='__main__':unittest.main()
