#!/usr/bin/env -S python3 -B
"""Reject wrong answers, empty results, stale evidence, and mixed image logs."""
import sys
sys.dont_write_bytecode = True
import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

spec=importlib.util.spec_from_file_location('qa',Path(__file__).with_name('qa.py'))
qa=importlib.util.module_from_spec(spec);spec.loader.exec_module(qa)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir='/tmp/bonsai27',prefix='qa-fixture.')
        self.root=Path(self.temp.name)
        self.identity={'run_id':'run16','suite_id':'suite','image_id':'sha256:image','revision':'source','context':16384,'model_hashes':['1e33c571a5ce7a9a3e42474d66192923d5a6d77da7fb3a22986dc809522b5685  /models/model.gguf','e287342d92332fa3577ed1d42e921dac9370c08da58ba9337fa450f6cc76cfd7  /models/vision.gguf'],'started_at':'2026-09-30T00:00:00+00:00'}
        (self.root/'identity.json').write_text(json.dumps(self.identity))
        small=self.root/'context-8192';small.mkdir()
        self.small=dict(self.identity,run_id='run8',context=8192)
        (small/'identity.json').write_text(json.dumps(self.small))
        self.write('props',{'default_generation_settings':{'n_ctx':8192}},small,self.small)
        self.write('props',{'default_generation_settings':{'n_ctx':16384}})
        self.write('models',{'data':[{'id':'bonsai2-27b'}]})
        self.write('chat',{'choices':[{'message':{'content':'42'}}]})
        self.write('context-16k',{'usage':{'prompt_tokens':15000}})
        self.write('api-test-summary',{'long_context_pass':True})
        self.write('vision/summary',[{'passed':True}]*2)
        self.write('coding/summary',[{'passed':True, 'timings':{'draft_n':10, 'draft_n_accepted':8}}]*3)
        log='''offloaded 66/66 layers to GPU
CUDA0 model buffer size
flash_attn            = enabled
flash_attn            = enabled
K (q8_0) V (q8_0)
K (q8_0) V (q8_0)
n_max=2,
speculative decoding enabled: draft-mtp
devices=[CUDA0]
CLIP using CPU backend
Ternary-Bonsai-2-27B-mmproj-BF16.gguf
'''
        (self.root/'server.log').write_text(log)
        self.write('server-log',{'sha256':hashlib.sha256(log.encode()).hexdigest()})

    def tearDown(self):self.temp.cleanup()
    def write(self,name,data,root=None,metadata=None):
        root=root or self.root;metadata=metadata or self.identity
        path=root/(name+'.json');path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps({'run_id':metadata['run_id'],'image_id':metadata['image_id'],'recorded_at':'2026-09-30T00:01:00+00:00','data':data}))

    def test_valid(self):self.assertTrue(all(qa.audit(self.root).values()))

    def test_bonsai_25_variant_pins(self):
        path = self.root / 'server.log'
        log = path.read_text().replace('Ternary-Bonsai-2-27B-mmproj-BF16.gguf',
                                       'Ternary-Bonsai-2.5-27B-mmproj-BF16.gguf')
        path.write_text(log)
        self.write('server-log', {'sha256': hashlib.sha256(log.encode()).hexdigest()})
        for variant, name, checksum in (
            ('ptq1_0', 'PTQ1_0', 'e0fc5f3d47b9c926d52677d303b19df356a2376614b3e1cb9973865fc04ca431'),
            ('pq2_0', 'PQ2_0', 'ededc9fc0a8a6a8dd30914d107b2d2ce7674d789f1d05a1a481f240609aa6c23'),
        ):
            with self.subTest(variant=variant):
                for directory, identity in ((self.root, self.identity), (self.root / 'context-8192', self.small)):
                    identity['model_variant'] = variant
                    identity['model_pin_sha256'] = checksum
                    identity['model_hashes'] = [f'{checksum}  /models/Ternary-Bonsai-2.5-27B-{name}-mtp.gguf',
                                                identity['model_hashes'][1]]
                    (directory / 'identity.json').write_text(json.dumps(identity))
                self.assertTrue(all(qa.audit(self.root).values()))

    def test_pq2_variant_pins(self):
        checksum = '78df4279d40ebebdccfd2dae0e9d4847afee52e94f48f3542ae9437220dbd847'
        for identity in (self.identity, self.small):
            identity['model_variant'] = 'pq2_0'
            identity['model_pin_sha256'] = checksum
            identity['model_hashes'] = [checksum + '  /models/Bonsai-2-27B-PQ2_0-MTP.gguf', identity['model_hashes'][1]]
        (self.root / 'identity.json').write_text(json.dumps(self.identity))
        (self.root / 'context-8192/identity.json').write_text(json.dumps(self.small))
        self.assertTrue(all(qa.audit(self.root).values()))
        self.identity['model_hashes'][0] = '0' * 64 + '  /models/Bonsai-2-27B-PQ2_0-MTP.gguf'
        self.small['model_hashes'] = self.identity['model_hashes']
        (self.root / 'identity.json').write_text(json.dumps(self.identity))
        (self.root / 'context-8192/identity.json').write_text(json.dumps(self.small))
        with self.assertRaises(AssertionError):qa.audit(self.root)

    def test_wrong_model_variant(self):
        (self.root / 'context-8192/identity.json').write_text(json.dumps(dict(self.small, model_variant='pq2_0')))
        with self.assertRaises(ValueError):qa.audit(self.root)

    def test_wrong_image_model_pin(self):
        (self.root / 'identity.json').write_text(json.dumps(dict(self.identity, model_pin_sha256='0' * 64)))
        with self.assertRaises(AssertionError):qa.audit(self.root)

    def test_unknown_model_variant(self):
        for path, identity in ((self.root / 'identity.json', self.identity), (self.root / 'context-8192/identity.json', self.small)):
            path.write_text(json.dumps(dict(identity, model_variant='unknown')))
        with self.assertRaises(ValueError):qa.audit(self.root)
    def test_token_byte_log(self):
        path = self.root / 'server.log'
        raw = path.read_bytes() + b'\nverbose token fragment: \xe2\x80\n'
        path.write_bytes(raw)
        self.write('server-log', {'sha256': hashlib.sha256(raw).hexdigest()})
        self.assertTrue(all(qa.audit(self.root).values()))
        path.write_bytes(raw + b'tampered')
        with self.assertRaises(ValueError):
            qa.audit(self.root)

    def test_published_backend_mtp_log(self):
        path = self.root / 'server.log'
        log = path.read_text().replace('speculative decoding enabled: draft-mtp',
            "adding speculative implementation 'draft-mtp'\nspeculative decoding context initialized")
        path.write_text(log)
        self.write('server-log', {'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
        self.assertTrue(all(qa.audit(self.root).values()))
        path.write_text(log.replace('speculative decoding context initialized', ''))
        self.write('server-log', {'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
        with self.assertRaises(AssertionError):
            qa.audit(self.root)

    def test_wrong_answer(self):
        self.write('chat',{'choices':[{'message':{'content':'142'}}]})
        with self.assertRaises(AssertionError):qa.audit(self.root)
    def test_empty_summary(self):
        self.write('coding/summary',[])
        with self.assertRaises(AssertionError):qa.audit(self.root)
    def test_wrong_image(self):
        self.write('chat',{},metadata=dict(self.identity,image_id='other'))
        with self.assertRaises(ValueError):qa.audit(self.root)
    def test_stale(self):
        path=self.root/'chat.json';data=json.loads(path.read_text());data['recorded_at']='2025';path.write_text(json.dumps(data))
        with self.assertRaises(ValueError):qa.audit(self.root)
    def test_replaced_log(self):
        with (self.root/'server.log').open('a') as stream:stream.write('different log')
        with self.assertRaises(ValueError):qa.audit(self.root)
    def test_unrelated_small_run(self):
        (self.root/'context-8192/identity.json').write_text(json.dumps(dict(self.small,suite_id='other')))
        with self.assertRaises(ValueError):qa.audit(self.root)


if __name__=='__main__':unittest.main()
