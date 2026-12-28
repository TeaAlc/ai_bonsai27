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
import socket
import subprocess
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
from api import create_app, ImageService, encode_output
from settings import Settings
from contract import capabilities, RECOMMENDED_SIZES

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII=')


class FakeService:
    def __init__(self, settings):
        self.settings = settings
        self.calls = []
        self.active = self.peak_active = 0
        self.fail = False

    def status(self):
        return {'engine': 'host-cache-hidden', 'test': True, 'capabilities': capabilities()}

    def generate(self, arguments, save=False, output_format='png'):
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
                (self.settings.output_dir / (identity + '.' + output_format)).write_bytes(encode_output(PNG, output_format))
            return encode_output(PNG, output_format), dict(id=identity, success=True,
                reference_count=len(arguments.get('references', [])),
                **{key: value for key, value in arguments.items() if key != 'references'})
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


class ImageSettings(unittest.TestCase):
    def test_empty_values_select_defaults_without_losing_zero(self):
        with patch.dict(os.environ, {}, clear=True):
            defaults = Settings.read()
        names = ('ENABLED LLM_ENABLED ENGINE PROFILE ENCODER WIDTH HEIGHT STEPS SEED '
                 'GUIDANCE MAX_SEQUENCE_LENGTH VAE_TILING VAE_TILE_SIZE CPU_THREADS '
                 'CUDA_BUDGET_MB DOWNLOAD_WAIT_SECONDS DOWNLOAD_TIMEOUT MCP_PORT '
                 'LLM_PORT REQUEST_TIMEOUT MODEL_DIR SAVE_OUTPUTS OUTPUT_DIR').split()
        empty = {'BONSAI_IMAGE_' + name: '' for name in names}
        with patch.dict(os.environ, empty, clear=True):
            self.assertEqual(Settings.read(), defaults)
            os.environ.update(BONSAI_IMAGE_ENABLED='1', BONSAI_IMAGE_LLM_ENABLED='0',
                              BONSAI_IMAGE_CUDA_BUDGET_MB='0', BONSAI_IMAGE_SEED='0')
            settings = Settings.read()
            self.assertFalse(settings.llm_enabled)
            self.assertEqual(settings.cuda_budget_mb, 0)
            self.assertEqual(settings.seed, 0)
            os.environ['BONSAI_IMAGE_PROFILE'] = 'baseline'
            self.assertEqual(Settings.read().engine, 'reference-v1')
            os.environ.update(BONSAI_IMAGE_PROFILE='staged', BONSAI_IMAGE_ENCODER='small-cpu')
            self.assertEqual(Settings.read().max_sequence_length, 256)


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
                      user='ignored', stream=True, extra_unknown={'x': 1})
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
               ('response_format', False), ('response_format', ''), ('response_format', []), ('output_format', []), ('output_format', False),
               ('output_format', 'jpg'), ('output_format', '../png')]
        for key, value in bad:
            with self.subTest(key=key, value=str(value)[:40]):
                r = self.post(**{key: value})
                self.assertEqual(r.status_code, 400, r.text)
                self.assertEqual(r.json()['error']['param'], key)
        self.assertEqual(self.service.calls, [])

    def test_reference_policy_rejects_before_cuda(self):
        policy = self.client.get('/v1/images/status').json()['capabilities']['reference_images']
        self.assertEqual(policy['max_images'], 2)
        self.assertTrue(policy['supported'])
        self.assertIn('very detailed', policy['prompt_guidance'])
        for field in ('image', 'images', 'reference_images'):
            for count in (1, 2, 3, 4):
                with self.subTest(field=field, count=count):
                    reply = self.post(**{field: ['source'] * count})
                    self.assertEqual(reply.status_code, 400)
                    self.assertEqual(reply.json()['error']['param'], field)
                    self.assertIn('At most 2' if count > 2 else '/v1/images/edits', reply.json()['error']['message'])
        reply = self.post(image=['one', 'two'], reference_images=['three'])
        self.assertIn('At most 2', reply.json()['error']['message'])
        self.assertEqual(self.service.calls, [])
        self.assertEqual(self.post(reference_images=[]).status_code, 200)

    def test_small_encoder_reference_rejection_and_mcp_error(self):
        import anyio
        import server
        from mcp.server.fastmcp.exceptions import ToolError
        settings = replace(self.settings, encoder='small-cpu', engine='reference-v1')
        with TestClient(create_app(settings, lambda s: self.service)) as client:
            for path in ('/v1/images/edits', '/v1/images/generations'):
                for field in ('image', 'images', 'reference_images'):
                    reply = client.post(path, json={'prompt': 'fox', field: ['source']})
                    self.assertEqual(reply.status_code, 400)
                    failure = reply.json()['error']
                    self.assertEqual(failure['type'], 'invalid_request_error')
                    self.assertEqual(failure['param'], 'image')
                    self.assertIn('small-cpu', failure['message'])
                    self.assertIn('not supported', failure['message'])
            multipart = client.post('/v1/images/edits', data={'prompt': 'fox'},
                                    files={'image': ('source.png', PNG, 'image/png')})
            self.assertEqual(multipart.status_code, 400)
            message = multipart.json()['error']['message']
        self.assertEqual(self.service.calls, [])
        tool = next(t for t in anyio.run(server.mcp.list_tools) if t.name == 'generate_image')
        self.assertIn('small-cpu', tool.description)
        with patch.object(server, 'rest', side_effect=ValueError(message)):
            with self.assertRaises(ToolError) as failure:
                anyio.run(lambda: server.mcp.call_tool('generate_image',
                    {'prompt': 'fox', 'reference_images': ['data:image/png;base64,' + base64.b64encode(PNG).decode()]}))
        self.assertIn(message, str(failure.exception))

    def test_edit_json_multipart_formats_and_limits(self):
        from io import BytesIO
        from PIL import Image
        encoded = {}
        for fmt in ('PNG', 'JPEG', 'WEBP'):
            stream = BytesIO()
            Image.new('RGB', (768, 512), 'blue').save(stream, format=fmt)
            encoded[fmt] = stream.getvalue()
        for count in (1, 2):
            for fmt, data in encoded.items():
                with self.subTest(count=count, fmt=fmt):
                    url = 'data:image/' + fmt.lower() + ';base64,' + base64.b64encode(data).decode()
                    response = self.client.post('/v1/images/edits', json=dict(prompt='Retain the objects on a shared table',
                        images=[dict(image_url=url)]*count, output_format='webp', n=2))
                    self.assertEqual(response.status_code, 200, response.text)
                    self.assertEqual(response.json()['bonsai'][0]['reference_count'], count)
                    refs = self.service.calls[-1]['references']
                    self.assertEqual(len(refs), count)
                    self.assertTrue(all(image.size == (512, 336) and image.mode == 'RGB' for image in refs))
                    response = self.client.post('/v1/images/edits', data=dict(prompt='Preserve both objects', seed='0'),
                        files=[('image[]', ('source.'+fmt.lower(), data, 'image/'+fmt.lower()))]*count)
                    self.assertEqual(response.status_code, 200, response.text)
        before = len(self.service.calls)
        bad = [[], [dict(image_url='invalid')], [dict(file_id='file-1')],
               [dict(image_url='http://localhost/private')], [dict(image_url='bad')]*3,
               [dict(image_url='data:image/png;base64,'+base64.b64encode(b'bad').decode())],
               [dict(image_url='data:image/png;base64,'+base64.b64encode(PNG).decode())]]
        for images in bad:
            response = self.client.post('/v1/images/edits', json=dict(prompt='test', images=images))
            self.assertEqual(response.status_code, 400, response.text)
        response = self.client.post('/v1/images/edits', data={'prompt':'test'},
            files=[('image[]', ('test.png', encoded['PNG'], 'image/png'))]*3)
        self.assertEqual(response.status_code, 400)
        self.assertIn('Maximum number of files is 2', response.json()['error']['message'])
        response = self.client.post('/v1/images/edits', data={'prompt':'test'},
            files=[('image', ('test.png', encoded['PNG'], 'image/png')), ('mask', ('mask.png', encoded['PNG'], 'image/png'))])
        self.assertEqual(response.status_code, 400)
        self.assertEqual(len(self.service.calls), before)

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
        contract = self.client.get('/v1/images/status').json()['capabilities']
        self.assertEqual(contract['output_formats'], ['png', 'jpeg', 'webp'])
        self.assertEqual(contract['recommended_sizes'], list(RECOMMENDED_SIZES))
        self.assertEqual(len(contract['recommended_sizes']), 16)
        self.assertEqual(self.client.get('/health').status_code, 200)
        self.assertEqual(self.client.post('/v1/chat/completions', json={}).status_code, 503)
        self.assertEqual(self.client.post('/v1/images/edits', json={}).status_code, 400)

    def test_neutrino_only_exposes_rest_and_mcp_without_loading_image_service(self):
        import importlib.util

        model = {'id': 'neutrino-2', 'object': 'model'}
        completion = {'model': 'neutrino-2', 'choices': [{'message': {'content': 'One owl.'}}]}
        expected_messages = [{'role': 'user', 'content': [
            {'type': 'text', 'text': 'What is in this image?'},
            {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + base64.b64encode(PNG).decode()}},
        ]}]
        requests = []

        async def upstream(request):
            if request.url.path == '/v1/models':
                return httpx.Response(200, json={'data': [model]})
            self.assertEqual(request.url.path, '/v1/chat/completions')
            body = json.loads(await request.aread())
            self.assertEqual(body['model'], model['id'])
            self.assertEqual(body['messages'], expected_messages)
            requests.append(body)
            return httpx.Response(200, stream=RawStream([json.dumps(completion).encode()]),
                                  headers={'content-type': 'application/json'})

        with patch.dict(os.environ, {'BONSAI_IMAGE_ENABLED': '0', 'BONSAI_IMAGE_LLM_ENABLED': '1',
                                     'BONSAI_LLM_MODEL': model['id']}):
            spec = importlib.util.spec_from_file_location('neutrino_mcp_fixture', Path(sys.path[0]) / 'server.py')
            mcp_server = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mcp_server)
        app = create_app(mcp_server.settings, lambda _: self.fail('Loaded image service'), httpx.MockTransport(upstream))
        with TestClient(app) as api, TestClient(mcp_server.http_app()) as mcp:
            self.assertEqual(api.get('/v1/models').json()['data'], [model])
            self.assertEqual(api.get('/v1/images/status').status_code, 404)

            def post_rest(method, path, body):
                response = api.request(method, path, json=body)
                response.raise_for_status()
                return response.json()

            def rpc(method, params):
                response = mcp.post('/mcp', headers={'Accept': 'application/json, text/event-stream'},
                                    json={'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})
                self.assertEqual(response.status_code, 200, response.text)
                return response.json()['result']

            with patch.object(mcp_server, 'rest', post_rest):
                self.assertEqual([tool['name'] for tool in rpc('tools/list', {})['tools']], ['chat_completion'])
                for thinking in (False, True):
                    result = rpc('tools/call', {'name': 'chat_completion', 'arguments': {
                        'messages': expected_messages, 'enable_thinking': thinking, 'max_tokens': 64,
                    }})
                    self.assertFalse(result.get('isError'), result)
                    self.assertEqual(json.loads(result['content'][0]['text']), completion)
        self.assertNotIn('reasoning_effort', requests[0])
        self.assertEqual(requests[0]['chat_template_kwargs'], {'enable_thinking': False})
        self.assertEqual(requests[1]['reasoning_effort'], 'medium')
        self.assertEqual(requests[1]['chat_template_kwargs'], {'enable_thinking': True, 'reasoning_effort': 'medium'})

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

    def test_output_codecs_and_transparency(self):
        from io import BytesIO
        from PIL import Image
        for mode in ('RGBA', 'P'):
            rgba = Image.new('RGBA', (4, 1))
            rgba.putdata([(255, 0, 0, 0), (0, 255, 0, 64), (0, 0, 255, 128), (5, 10, 15, 255)])
            source = rgba if mode == 'RGBA' else rgba.quantize(colors=4)
            stream = BytesIO()
            source.save(stream, format='PNG')
            png = stream.getvalue()
            self.assertEqual(encode_output(png, 'png'), png)
            decoded = Image.open(BytesIO(encode_output(png, 'webp'))).convert('RGBA')
            self.assertEqual(decoded.tobytes(), source.convert('RGBA').tobytes())
            jpeg = Image.open(BytesIO(encode_output(png, 'jpeg')))
            self.assertEqual(jpeg.mode, 'RGB')
            self.assertTrue(all(x >= 245 for x in jpeg.getpixel((0, 0))))
        for fmt in ('png', 'jpeg', 'webp'):
            for response_format in ('b64_json', 'url'):
                result = self.post(output_format=fmt, response_format=response_format, n=2)
                self.assertEqual(result.status_code, 200, result.text)
                self.assertEqual(result.json()['output_format'], fmt)
                for item in result.json()['data']:
                    if response_format == 'url':
                        response = self.client.get(item['url'])
                        self.assertEqual(response.headers['content-type'], 'image/' + fmt)
                        raw = response.content
                    else:
                        raw = base64.b64decode(item['b64_json'])
                    self.assertEqual(Image.open(BytesIO(raw)).format.lower(), fmt)
        self.assertEqual(self.client.get('/v1/images/' + 'a'*32 + '.gif').status_code, 404)

    def test_real_service_conversion_metadata_and_mcp_delegation(self):
        from types import SimpleNamespace
        service = ImageService.__new__(ImageService)
        service.settings = self.settings
        service.status = lambda: {'test': True}
        service.runtime = SimpleNamespace(generate=lambda **kwargs: (PNG, {'sha256': 'old'}))
        for fmt in ('png', 'jpeg', 'webp'):
            raw, record = service.generate(dict(prompt='owl'), save=True, output_format=fmt)
            self.assertEqual(record['sha256'], hashlib.sha256(raw).hexdigest())
            self.assertEqual(record['source_png_sha256'], hashlib.sha256(PNG).hexdigest())
            self.assertEqual(Path(record['output']).suffix, '.' + fmt)
            self.assertEqual(Path(record['output']).read_bytes(), raw)
            self.assertGreaterEqual(record['conversion_seconds'], 0)
        import server
        import anyio
        tool = next(t for t in anyio.run(server.mcp.list_tools) if t.name == 'generate_image')
        self.assertEqual(tool.inputSchema['properties']['output_format']['enum'], ['png', 'jpeg', 'webp'])
        for fmt in ('png', 'jpeg', 'webp'):
            raw = encode_output(PNG, fmt)
            with patch.object(server, 'rest', return_value={'output_format': fmt,
                'data': [{'b64_json': base64.b64encode(raw).decode()}], 'bonsai': [{}]}) as request:
                context = SimpleNamespace(request_context=SimpleNamespace(
                    request=SimpleNamespace(base_url='http://[2001:db8::1]:18081/')))
                with patch.object(server, '_artifacts', None), patch.object(server, 'settings', self.settings):
                    blocks = server.generate_image('owl', output_format=fmt, ctx=context).model_dump()
                    store = server._artifacts
                self.addCleanup(store.close)
                self.assertEqual(request.call_args.args[2]['output_format'], fmt)
                self.assertTrue(blocks['url'].startswith('http://[2001:db8::1]:18081/images/'))
                self.assertEqual(store.get(blocks['id'] + '.' + fmt).read_bytes(), raw)
                self.assertNotIn('b64_json', blocks)
                self.assertIn('DOWNLOAD THE IMAGE IMMEDIATELY', tool.description)
        for size in ('384x384', '512x512', '768x768', '1024x1024', '384x512', '512x384',
                     '512x768', '768x512', '512x1024', '1024x512', '640x960', '960x640',
                     '576x1024', '1024x576', '768x1024', '1024x768'):
            self.assertIn(size, server.generate_image.__doc__)

    def test_mcp_http_returns_metadata_and_download_expires(self):
        import server
        from artifacts import Artifacts
        store = Artifacts(self.settings.output_dir / 'mcp-http')
        self.addCleanup(store.close)
        reply = {'data': [{'b64_json': base64.b64encode(PNG).decode()}],
                 'bonsai': [{'sha256': hashlib.sha256(PNG).hexdigest()}]}
        with patch.object(server, '_artifacts', store), patch.object(server, 'rest', return_value=reply):
            with TestClient(server.http_app(), base_url='http://[::1]:18081') as client:
                result = client.post('/mcp', headers={'Accept': 'application/json, text/event-stream'},
                    json={'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call',
                          'params': {'name': 'generate_image', 'arguments': {'prompt': 'owl'}}})
                self.assertEqual(result.status_code, 200, result.text)
                payload = result.json()['result']
                self.assertFalse(payload.get('isError'), payload)
                self.assertTrue(all(block['type'] == 'text' for block in payload['content']))
                artifact = payload['structuredContent']
                self.assertTrue(artifact['url'].startswith('http://[::1]:18081/images/'))
                download = client.get(artifact['url'])
                self.assertEqual(download.content, PNG)
                self.assertEqual(download.headers['cache-control'], 'no-store')
                with store.lock:
                    name = artifact['id'] + '.png'
                    store.expirations[name] = (0, 0)
                self.assertEqual(client.get(artifact['url']).status_code, 404)
                self.assertEqual(list(store.directory.iterdir()), [])

    def test_mcp_transient_rest_never_saves_even_with_persistence(self):
        service = ImageService.__new__(ImageService)
        service.settings = replace(self.settings, save_outputs=True)
        from types import SimpleNamespace
        service.status = lambda: {'test': True}
        service.runtime = SimpleNamespace(generate=lambda **kwargs: (PNG, {}))
        with TestClient(create_app(service.settings, lambda s: service)) as client:
            response = client.post('/v1/images/generations', headers={'X-Bonsai-Transient': '1'},
                                   json={'prompt': 'owl'})
            self.assertEqual(response.status_code, 200)
            self.assertIsNone(response.json()['bonsai'][0]['output'])
            self.assertEqual(list(self.settings.output_dir.glob('*')), [])

    def test_mcp_artifacts_expire_without_download_and_restart_removes_orphans(self):
        from artifacts import Artifacts
        directory = self.settings.output_dir / 'temporary-test'
        with patch('artifacts.RETENTION_SECONDS', 0.15):
            store = Artifacts(directory)
            self.addCleanup(store.close)
            identity, _ = store.put(PNG, 'png')
            self.assertEqual(store.get(identity + '.png').read_bytes(), PNG)
            deadline = time.monotonic() + 2
            while list(directory.iterdir()) and time.monotonic() < deadline:
                time.sleep(.02)
            self.assertEqual(list(directory.iterdir()), [])
            self.assertEqual(store.expirations, {})
            self.assertIsNone(store.get(identity + '.png'))
            store.close()
        (directory / 'orphan.png').write_bytes(PNG)
        restarted = Artifacts(directory)
        restarted.close()
        self.assertEqual(list(directory.iterdir()), [])

    def test_vlm_proxy_converts_webp_preserving_alpha_and_request_fields(self):
        from io import BytesIO
        from PIL import Image
        original = Image.new('RGBA', (16, 16))
        original.putdata([(x * 7, y * 9, 137, (x + 16*y) % 256)
                          for y in range(16) for x in range(16)])
        encoded = BytesIO()
        original.save(encoded, format='WEBP', lossless=True, exact=True)
        webp = encoded.getvalue()
        expected = Image.open(BytesIO(webp)).convert('RGBA').tobytes()
        webp_url = 'data:image/webp;base64,' + base64.b64encode(webp).decode()
        png_url = 'data:image/png;base64,' + base64.b64encode(PNG).decode()
        seen = []
        async def upstream(request):
            raw = await request.aread()
            self.assertEqual(int(request.headers['content-length']), len(raw))
            self.assertEqual(request.headers['authorization'], 'Bearer fixture')
            seen.append(json.loads(raw))
            return httpx.Response(200, stream=RawStream([b'data: [DONE]\n\n']),
                                  headers={'content-type': 'text/event-stream'})
        settings = replace(self.settings, llm_enabled=True)
        body = {'model': 'bonsai2-27b', 'stream': True, 'max_tokens': 64,
                'messages': [{'role': 'user', 'content': [
                    {'type': 'text', 'text': 'Describe these images'},
                    {'type': 'image_url', 'image_url': {'url': webp_url, 'detail': 'high'}},
                    {'type': 'image_url', 'image_url': {'url': png_url}},
                    {'type': 'image_url', 'image_url': {'url': webp_url}}]}]}
        with TestClient(create_app(settings, lambda s:self.service, httpx.MockTransport(upstream))) as client:
            response = client.post('/v1/chat/completions', json=body,
                                   headers={'authorization': 'Bearer fixture'})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.content, b'data: [DONE]\n\n')
        forwarded = seen[0]
        parts = forwarded['messages'][0]['content']
        for index in (1, 3):
            url = parts[index]['image_url']['url']
            self.assertTrue(url.startswith('data:image/png;base64,'))
            with Image.open(BytesIO(base64.b64decode(url.split(',', 1)[1]))) as decoded:
                self.assertEqual(decoded.format, 'PNG')
                self.assertEqual(decoded.size, original.size)
                self.assertEqual(decoded.mode, 'RGBA')
                self.assertEqual(decoded.tobytes(), expected)
                self.assertEqual(decoded.getchannel('A').tobytes(), original.getchannel('A').tobytes())
            parts[index]['image_url']['url'] = webp_url
        self.assertEqual(forwarded, body)

    def test_vlm_proxy_rejects_invalid_webp_without_forwarding(self):
        async def upstream(request):
            self.fail('Invalid WebP must not reach llama-server')
        settings = replace(self.settings, llm_enabled=True)
        values = ['data:image/webp;base64,invalid!',
                  'data:image/webp;base64,' + base64.b64encode(PNG).decode()]
        with TestClient(create_app(settings, lambda s:self.service, httpx.MockTransport(upstream))) as client:
            for value in values:
                response = client.post('/v1/chat/completions', json={'messages': [
                    {'role': 'user', 'content': [{'type': 'image_url', 'image_url': {'url': value}}]}]})
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()['error']['param'], 'messages')

    def test_vlm_proxy_leaves_non_webp_json_byte_identical(self):
        from vlm_images import normalize_chat_images
        for raw in (b'{"messages": [{"role":"user", "content":"hello"}]}',
                    b'{"messages":[{"content":[{"type":"image_url","image_url":{"url":"https://example.test/a.webp"}}]}]}',
                    b'{invalid json', b'[]'):
            self.assertEqual(normalize_chat_images(raw), raw)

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


class PublicListenerTests(unittest.TestCase):
    @unittest.skipUnless(socket.has_dualstack_ipv6(), 'Dual-stack IPv6 unavailable')
    def test_public_socket_serves_both_address_families(self):
        with socket.socket(socket.AF_INET6) as reservation:
            reservation.bind(('::1', 0))
            port = reservation.getsockname()[1]
        program = """
from listen import serve
async def app(scope, receive, send):
    await send({'type': 'http.response.start', 'status': 200, 'headers': []})
    await send({'type': 'http.response.body', 'body': b'dual-stack'})
serve(app, PORT, lifespan='off', log_level='error')
""".replace('PORT', str(port))
        process = subprocess.Popen([sys.executable, '-B', '-c', program],
            env=dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / 'data/image')))
        try:
            with httpx.Client(trust_env=False, timeout=2) as client:
                deadline = time.monotonic() + 10
                while True:
                    try:
                        first = client.get(f'http://127.0.0.1:{port}/')
                        break
                    except httpx.ConnectError:
                        if process.poll() is not None or time.monotonic() > deadline:
                            raise
                        time.sleep(0.05)
                self.assertEqual(first.text, 'dual-stack')
                second = client.get(f'http://[::1]:{port}/')
                self.assertEqual(second.status_code, 200)
                self.assertEqual(second.text, 'dual-stack')
        finally:
            process.terminate()
            process.wait(timeout=10)


if __name__ == '__main__':
    unittest.main()
