#!/usr/bin/env -S python3 -B
"""Image configuration, pinned sources and malformed request protections."""
import sys
sys.dont_write_bytecode = True
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root / 'data/image'))
from settings import Settings


class ImageSettings(unittest.TestCase):
    def read(self, **values):
        with patch.dict(os.environ, values, clear=True):
            return Settings.read()

    def test_modes(self):
        self.assertTrue(self.read().enabled)
        self.assertFalse(self.read(BONSAI_IMAGE_ENABLED='0').enabled)
        self.assertEqual(self.read().engine,'host-cache-hidden')
        self.assertEqual(str(self.read().model_dir),'/models')
        self.assertEqual(self.read(BONSAI_IMAGE_PROFILE='baseline').engine,'reference-v1')
        settings=self.read(BONSAI_IMAGE_ENABLED='1',BONSAI_IMAGE_LLM_ENABLED='0')
        self.assertTrue(settings.enabled)
        self.assertFalse(settings.llm_enabled)
        with self.assertRaises(ValueError):
            self.read(BONSAI_IMAGE_ENABLED='0', BONSAI_IMAGE_LLM_ENABLED='0')

    def test_invalid_values(self):
        for key,value in [('WIDTH','513'),('HEIGHT','999999999999999999'),('STEPS','0'),
                          ('SEED','-1'),('GUIDANCE','3.5'),('PROFILE','auto'),('ENCODER','binary'),
                          ('ENABLED','yes'),('OUTPUT_DIR','/models/images'),('OUTPUT_DIR','/outputs/../models'),('OUTPUT_DIR','relative'),('SAVE_OUTPUTS','yes'),('REQUEST_TIMEOUT','0'),('MCP_PORT','65536'),('MAX_SEQUENCE_LENGTH','0')]:
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.read(**{'BONSAI_IMAGE_'+key:value})

    def test_memory_and_download_limits(self):
        s=self.read()
        self.assertEqual(s.cuda_budget_mb,3500)
        self.assertEqual(s.download_wait_seconds,600)
        self.assertEqual(s.download_timeout,3600)
        for key,value in [('CUDA_BUDGET_MB','-1'),('VAE_TILE_SIZE','129'),
                          ('CPU_THREADS','0'),('DOWNLOAD_TIMEOUT','86401'),('DOWNLOAD_WAIT_SECONDS','0')]:
            with self.subTest(key=key),self.assertRaises(ValueError):
                self.read(**{'BONSAI_IMAGE_'+key:value})

    def test_small_encoder(self):
        s=self.read(BONSAI_IMAGE_PROFILE='staged',BONSAI_IMAGE_ENCODER='small-cpu')
        self.assertEqual(s.max_sequence_length,256)
        self.assertFalse(s.tiled_vae)
        with self.assertRaises(ValueError):
            self.read(BONSAI_IMAGE_PROFILE='baseline', BONSAI_IMAGE_ENCODER='small-cpu')
        with self.assertRaises(ValueError):
            self.read(BONSAI_IMAGE_PROFILE='staged',BONSAI_IMAGE_ENCODER='small-cpu',BONSAI_IMAGE_MAX_SEQUENCE_LENGTH='512')

    def test_pins_and_source_integrity(self):
        reference=json.loads((root/'data/research/image/native-staged-reference-v1.json').read_text())
        self.assertEqual(hashlib.sha256((root/'data/image/reference/staged_v1.py').read_bytes()).hexdigest(),
                         reference['runtime_sha256'])
        upstream=root/'data/image/upstream'
        provenance=json.loads((upstream/'provenance.json').read_text())
        for name,sha in provenance['files'].items():
            self.assertEqual(hashlib.sha256((upstream/name).read_bytes()).hexdigest(),sha)
        pins=json.loads((root/'data/image/models.json').read_text())
        self.assertTrue(pins)
        for pin in pins:
            self.assertEqual(len(pin['sha256']),64)
            self.assertNotIn('/main/',pin['url'])
            self.assertNotIn('..',Path(pin['path']).parts)
            self.assertNotIn('binary',pin['url'])

    def test_native_cache_engines(self):
        for engine in ('host-cache','host-cache-hidden'):
            self.assertEqual(self.read(BONSAI_IMAGE_ENGINE=engine).engine,engine)
            for values in ({'BONSAI_IMAGE_PROFILE':'baseline'}, {'BONSAI_IMAGE_ENCODER':'small-cpu'}):
                with self.assertRaises(ValueError):
                    self.read(BONSAI_IMAGE_ENGINE=engine,**values)
        with self.assertRaises(ValueError):self.read(BONSAI_IMAGE_ENGINE='automatic')


if __name__=='__main__':
    unittest.main()
