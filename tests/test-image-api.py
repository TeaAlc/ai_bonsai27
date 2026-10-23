#!/usr/bin/env -S python3 -B
"""Contract, validation, concurrency, failure recovery and transparent LLM proxy."""
import sys
sys.dont_write_bytecode = True
import base64
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import gzip
import hashlib
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'data/image'))
try:
    import httpx
    from starlette.testclient import TestClient
except ImportError:
    print('HTTP dependencies missing: run this test with the bundled container Python')
    raise SystemExit(77)
from api import create_app, ImageService
from settings import Settings

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII=')


class FakeService:
    def __init__(self, settings):
        self.settings = settings
        self.calls = []
        self.active = self.peak_active = 0
        self.fail = False

    def status(self):
        return {'engine': 'host-cache-hidden', 'test': True}

    def generate(self, arguments, save=False):
        self.calls.append(arguments)
        self.active += 1
        self.peak_active = max(self.active, self.peak_active)
        try:
            time.sleep(.015)
            if self.fail:
                self.fail = False
                raise RuntimeError('fixture failure')
            identity = hashlib.sha256(str(arguments).encode()).hexdigest()[:32]
            if save:
                self.settings.output_dir.mkdir(parents=True, exist_ok=True)
                (self.settings.output_dir / (identity + '.png')).write_bytes(PNG)
            return PNG, dict(id=identity, success=True, **arguments)
        finally:
            self.active -= 1


class RawStream(httpx.AsyncByteStream):
    def __init__(self, chunks):
        self.chunks = chunks
        self.closed = False

    async def __aiter__(self):
        for chunk in self.chunks:
            yield chunk

    async def aclose(self):
        self.closed = True


class ImageAPI(unittest.TestCase):
    def setUp(self):
        Path('/tmp/bonsai27').mkdir(parents=True, exist_ok=True)
        self.directory = tempfile.TemporaryDirectory(dir='/tmp/bonsai27')
        with patch.dict(os.environ, {}, clear=True):
            self.settings = replace(Settings.read(), enabled=True, llm_enabled=False,
                                    output_dir=Path(self.directory.name))
        self.service = FakeService(self.settings)
        self.client = TestClient(create_app(self.settings, lambda s: self.service))
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.directory.cleanup()

    def post(self, **body):
        return self.client.post('/v1/images/generations', json={'prompt': 'A blue owl', **body})

    def test_defaults_and_ignored_openai_fields(self):
        r = self.post(model='gpt-image-1', quality='high', background='transparent',
                      output_format='jpeg', user='ignored', stream=True, extra_unknown={'x': 1})
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertIsInstance(data['created'], int)
        self.assertEqual(base64.b64decode(data['data'][0]['b64_json']), PNG)
        self.assertEqual(data['output_format'], 'png')
        self.assertEqual(data['size'], '512x512')
        self.assertEqual(list(self.settings.output_dir.iterdir()), [])
        self.assertEqual(self.service.calls[0], dict(prompt='A blue owl', width=512, height=512, steps=4, seed=42))

    def test_null_defaults_auto_and_custom_dimensions(self):
        self.assertEqual(self.post(n=None, seed=None, steps=None, size='auto').status_code, 200)
        self.assertEqual(self.post(size='768x512', seed=0, steps=8).json()['size'], '768x512')
        self.assertEqual(self.post(size='256x2048').status_code, 200)

    def test_validation_before_model_work(self):
        bad = [('prompt', ''), ('prompt', ' '), ('prompt', 2), ('prompt', 'x'*8001),
               ('size', '512'), ('size', '../512x512'), ('size', '513x512'), ('size', '0x0'),
               ('size', '4096x4096'), ('size', []), ('n', True), ('n', 0), ('n', 11),
               ('n', '2'), ('n', 1.5), ('seed', -1), ('seed', 2**32), ('seed', False),
               ('steps', 9), ('steps', False), ('response_format', 'jpeg'),
               ('response_format', False), ('response_format', ''), ('response_format', [])]
        for key, value in bad:
            with self.subTest(key=key, value=str(value)[:40]):
                r = self.post(**{key: value})
                self.assertEqual(r.status_code, 400, r.text)
                self.assertEqual(r.json()['error']['param'], key)
        self.assertEqual(self.service.calls, [])

    def test_malformed_and_oversized_json(self):
        for body in (b'{', b'[]', b'null', b'1', b'"string"', b'\xff'):
            r = self.client.post('/v1/images/generations', content=body, headers={'Content-Type': 'application/json'})
            self.assertEqual(r.status_code, 400, r.text)
        self.assertEqual(self.client.post('/v1/images/generations', content='x').status_code, 415)
        self.assertEqual(self.client.post('/v1/images/generations', content=b'x'*65537,
                                         headers={'Content-Type':'application/json'}).status_code, 413)
        self.assertEqual(self.service.calls, [])

    def test_batch_url_and_path_safety(self):
        r = self.post(n=3, seed=2**32-1, response_format='url')
        self.assertEqual(r.status_code, 200)
        self.assertEqual([x['seed'] for x in self.service.calls], [2**32-1, 0, 1])
        for item in r.json()['data']:
            image = self.client.get(item['url'])
            self.assertEqual(image.content, PNG)
            self.assertEqual(image.headers['content-type'], 'image/png')
        self.assertEqual(self.client.get('/v1/images/not-a-uuid.png').status_code, 404)
        self.assertEqual(self.client.get('/v1/images/'+'0'*32+'.png').status_code, 404)
        (self.settings.output_dir / ('f'*32+'.png')).symlink_to('/etc/passwd')
        self.assertEqual(self.client.get('/v1/images/'+'f'*32+'.png').status_code, 404)

    def test_serialization_and_failure_recovery(self):
        with ThreadPoolExecutor(max_workers=6) as pool:
            replies = list(pool.map(lambda x: self.post(n=2, seed=x), range(6)))
        self.assertTrue(all(r.status_code == 200 for r in replies))
        self.assertEqual(len(self.service.calls), 12)
        self.assertEqual(self.service.peak_active, 1)
        self.service.fail = True
        self.assertEqual(self.post().status_code, 500)
        self.assertEqual(self.post().status_code, 200)

    def test_models_status_disabled_llm_and_unsupported_image_api(self):
        self.assertEqual(self.client.get('/v1/models').json()['data'][0]['id'], 'bonsai-image-4b')
        self.assertEqual(self.client.get('/v1/images/status').json()['engine'], 'host-cache-hidden')
        self.assertEqual(self.client.get('/health').status_code, 200)
        self.assertEqual(self.client.post('/v1/chat/completions', json={}).status_code, 503)
        self.assertEqual(self.client.post('/v1/images/edits', json={}).status_code, 404)

    def test_image_service_persistence_is_explicit(self):
        from types import SimpleNamespace
        service = ImageService.__new__(ImageService)
        service.settings = self.settings
        service.status = lambda: {'test': True}
        service.runtime = SimpleNamespace(generate=lambda **kwargs:(PNG, {'sha256':'fixture'}))
        arguments = dict(prompt='owl', width=512, height=512, steps=4, seed=42)
        png, record = service.generate(arguments)
        self.assertIsNone(record['output'])
        self.assertEqual(list(self.settings.output_dir.iterdir()), [])
        png, record = service.generate(arguments, save=True)
        self.assertEqual(Path(record['output']).read_bytes(), PNG)
        metadata = self.settings.output_dir / (record['id'] + '.json')
        self.assertEqual(json.loads(metadata.read_text())['id'], record['id'])
        self.assertEqual(len(list(self.settings.output_dir.iterdir())), 2)

    def test_proxy_headers_errors_raw_compression_and_stream(self):
        seen = []
        streams = []
        compressed = gzip.compress(b'{"answer":"ok"}')

        async def upstream(request):
            seen.append((request, await request.aread()))
            if request.url.path == '/timeout':
                raise httpx.ReadTimeout('fixture')
            if request.url.path == '/offline':
                raise httpx.ConnectError('fixture')
            if request.url.path == '/v1/models':
                return httpx.Response(200, json={'data':[{'id':'bonsai2-27b'}]})
            if request.url.path == '/compressed':
                stream = RawStream([compressed])
                streams.append(stream)
                return httpx.Response(200, stream=stream, headers={'content-encoding':'gzip',
                    'content-length':str(len(compressed)), 'connection':'x-remove', 'x-remove':'secret'})
            stream = RawStream([b'data: {"x":1}\n\n', b'data: [DONE]\n\n'])
            streams.append(stream)
            return httpx.Response(418, stream=stream, headers={'content-type':'text/event-stream',
                                                            'x-upstream':'preserved'})

        settings = replace(self.settings, llm_enabled=True)
        with TestClient(create_app(settings, lambda s:self.service, httpx.MockTransport(upstream))) as client:
            r = client.post('/v1/chat/completions?x=1&x=2', content=b'{"stream":true}',
                headers={'authorization':'Bearer fixture', 'connection':'x-drop','x-drop':'secret'})
            self.assertEqual(r.status_code, 418)
            self.assertEqual(r.content, b'data: {"x":1}\n\ndata: [DONE]\n\n')
            self.assertEqual(r.headers['x-upstream'], 'preserved')
            request, body = seen[0]
            self.assertEqual(str(request.url), 'http://127.0.0.1:8082/v1/chat/completions?x=1&x=2')
            self.assertEqual(body, b'{"stream":true}')
            self.assertEqual(request.headers['authorization'], 'Bearer fixture')
            self.assertNotIn('x-drop', request.headers)
            r = client.get('/compressed')
            self.assertEqual(r.json(), {'answer':'ok'})
            self.assertNotIn('x-remove', r.headers)
            self.assertEqual(client.get('/timeout').status_code, 504)
            self.assertEqual(client.get('/offline').status_code, 502)
            self.assertEqual([x['id'] for x in client.get('/v1/models').json()['data']],
                             ['bonsai2-27b','bonsai-image-4b'])
        self.assertTrue(all(x.closed for x in streams))


if __name__ == '__main__':
    unittest.main()
