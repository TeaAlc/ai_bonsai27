"""Shared OpenAI-compatible gateway; exactly one process owns image CUDA state."""
import sys
sys.dont_write_bytecode = True
import base64
from contextlib import asynccontextmanager
from dataclasses import replace
import datetime
import hashlib
from io import BytesIO
from PIL import Image
import json
import logging
import os
from pathlib import Path
import re
import time
import uuid
import anyio
import httpx
from starlette.applications import Starlette
from starlette.responses import FileResponse, JSONResponse, StreamingResponse
from starlette.routing import Route
from starlette.exceptions import HTTPException
from settings import Settings
from model_cache import model_view
from vlm_images import normalize_chat_images
from contract import OUTPUT_TYPES, MAX_REFERENCE_IMAGES, capabilities, validate_reference_input
from inputs import MAX_EDIT_BODY_BYTES, MAX_IMAGE_BYTES, decode_image, json_references

MODEL_ID = 'bonsai-image-4b'

def encode_output(png, output_format):
    """Convert only in the REST owner; retain PNG bytes and WebP alpha exactly."""
    if output_format == 'png':
        return png
    with Image.open(BytesIO(png)) as source:
        source.load()
        output = BytesIO()
        if output_format == 'jpeg':
            rgba = source.convert('RGBA')
            rgb = Image.new('RGB', source.size, 'white')
            rgb.paste(rgba, mask=rgba.getchannel('A'))
            rgb.save(output, format='JPEG', quality=95, subsampling=0)
        else:
            source.convert('RGBA').save(output, format='WEBP', lossless=True, exact=True)
        return output.getvalue()

HOP_HEADERS = {'connection', 'keep-alive', 'proxy-authenticate', 'proxy-authorization',
               'te', 'trailer', 'transfer-encoding', 'upgrade'}
log = logging.getLogger('bonsai.image.api')


class InvalidRequest(ValueError):
    def __init__(self, message, param=None):
        super().__init__(message)
        self.param = param


def error(message, status=400, param=None, code=None):
    return JSONResponse({'error': {'message': message, 'type': 'invalid_request_error'
        if status < 500 else 'server_error', 'param': param, 'code': code}}, status_code=status)


def parse_generation(body, settings):
    if not isinstance(body, dict):
        raise InvalidRequest('Request body must be a JSON object')
    reference_error = validate_reference_input(body)
    if reference_error:
        raise InvalidRequest(reference_error[1], reference_error[0])
    prompt = body.get('prompt')
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 8000:
        raise InvalidRequest('Prompt must contain 1..8000 characters', 'prompt')
    size = body.get('size')
    if size in (None, 'auto'):
        width, height = settings.width, settings.height
    elif isinstance(size, str) and re.fullmatch(r'[0-9]{3,4}x[0-9]{3,4}', size):
        width, height = map(int, size.split('x'))
    else:
        raise InvalidRequest('Size must be auto or WIDTHxHEIGHT', 'size')
    if any(x < 256 or x > 2048 or x % 32 for x in (width, height)):
        raise InvalidRequest('Dimensions must be multiples of 32 in 256..2048', 'size')
    values = {}
    for name, default, low, high in (('n', 1, 1, 10), ('steps', settings.steps, 1, 8),
                                   ('seed', settings.seed, 0, 2**32 - 1)):
        value = body.get(name)
        value = default if value is None else value
        if type(value) is not int or not low <= value <= high:
            raise InvalidRequest(f'{name} must be an integer in {low}..{high}', name)
        values[name] = value
    response_format = body.get('response_format')
    response_format = 'b64_json' if response_format is None else response_format
    if response_format not in ('b64_json', 'url'):
        raise InvalidRequest('response_format must be b64_json or url', 'response_format')
    output_format = body.get('output_format')
    output_format = 'png' if output_format is None else output_format
    if not isinstance(output_format, str) or output_format not in OUTPUT_TYPES:
        raise InvalidRequest('output_format must be png, jpeg or webp', 'output_format')
    # Unsupported OpenAI controls are intentionally ignored; generation always
    # uses the native encoder, configured guidance and full VAE settings.
    return dict(prompt=prompt, width=width, height=height, response_format=response_format, output_format=output_format, **values)


class ImageService:
    def __init__(self, settings):
        import torch
        if settings.engine == 'reference-v1':
            from reference.staged_v1 import Runtime
        else:
            from reference_runtime import Runtime
        self.settings = settings
        self.view = model_view(settings.model_dir)
        self.runtime = Runtime(replace(settings, model_dir=Path(self.view.name)))
        self.torch = torch

    def status(self):
        s = self.settings
        return dict(capabilities=capabilities(s.engine != 'reference-v1'), model='prism-ml/bonsai-image-ternary-4B-gemlite-2bit',
            profile=s.profile, encoder=s.encoder, engine=s.engine, vae_tiling=s.tiled_vae,
            width=s.width, height=s.height, vae_tile_size=s.tile_size, cpu_threads=s.cpu_threads,
            cuda_budget_mb=s.cuda_budget_mb, steps=s.steps, guidance=1.0, seed=s.seed,
            max_sequence_length=s.max_sequence_length, gpu=self.torch.cuda.get_device_name(0),
            startup=self.runtime.startup, torch=self.torch.__version__,
            model_manifest_sha256=hashlib.sha256(Path(__file__).with_name('models.json').read_bytes()).hexdigest())

    def generate(self, arguments, save=False, output_format='png'):
        identity = uuid.uuid4().hex
        references = arguments.get('references', [])
        public_arguments = {key: value for key, value in arguments.items() if key != 'references'}
        record = dict(id=identity, utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                      **public_arguments, reference_count=len(references),
                      reference_sizes=[list(image.size) for image in references], status=self.status())
        path = self.settings.output_dir / (identity + '.' + output_format)
        try:
            png, metrics = self.runtime.generate(**arguments)
            started = time.perf_counter()
            original_sha256 = hashlib.sha256(png).hexdigest()
            png = encode_output(png, output_format)
            metrics.update(source_png_sha256=original_sha256,
                           sha256=hashlib.sha256(png).hexdigest(),
                           output_format=output_format, media_type=OUTPUT_TYPES[output_format],
                           conversion_seconds=time.perf_counter() - started)
            if save:
                path.parent.mkdir(parents=True, exist_ok=True)
                temporary = path.with_suffix('.tmp')
                temporary.write_bytes(png)
                os.replace(temporary, path)
            record.update(success=True, output=str(path) if save else None, **metrics)
        except Exception as exc:
            record.update(success=False, error=str(exc), **self.runtime.metrics())
            raise
        finally:
            if save:
                path.parent.mkdir(parents=True, exist_ok=True)
                (self.settings.output_dir / (identity + '.json')).write_text(json.dumps(record, indent=2) + '\n')
        return png, record


def forwarded_headers(headers):
    # RFC 9110: also strip fields nominated by the Connection header.
    connection = headers.get('connection', '')
    blocked = HOP_HEADERS | {x.strip().lower() for x in connection.split(',')}
    items = headers.multi_items() if hasattr(headers, 'multi_items') else headers.items()
    return [(key, value) for key, value in items
            if key.lower() not in blocked and key.lower() != 'host']


def create_app(settings, service_factory=ImageService, transport=None):
    @asynccontextmanager
    async def lifespan(app):
        if settings.enabled:
            app.state.service = await anyio.to_thread.run_sync(lambda: service_factory(settings))
            app.state.image_lock = anyio.Lock()
        async with httpx.AsyncClient(timeout=httpx.Timeout(settings.request_timeout, connect=5),
                                     trust_env=False, transport=transport) as client:
            app.state.client = client
            yield

    async def status(request):
        return JSONResponse(request.app.state.service.status())

    async def respond_images(request, args, references=None):
        data, metadata = [], []
        # Never abandon a CUDA worker on client cancellation: the lock stays
        # held until the thread finishes, including cleanup after an OOM.
        async with request.app.state.image_lock:
            for index in range(args['n']):
                arguments = {key: args[key] for key in ('prompt', 'width', 'height', 'steps', 'seed')}
                if references:
                    arguments['references'] = references
                arguments['seed'] = (args['seed'] + index) % 2**32
                try:
                    png, record = await anyio.to_thread.run_sync(
                        lambda: request.app.state.service.generate(arguments,
                            save=(settings.save_outputs or args['response_format'] == 'url')
                                and request.headers.get('x-bonsai-transient') != '1',
                            output_format=args['output_format']))
                except Exception:
                    log.exception('Image generation failed')
                    return error('Image generation failed; see the container log', 500, code='image_generation_failed')
                if args['response_format'] == 'url':
                    item = {'url': str(request.url_for('image_file', identity=record['id'], extension=args['output_format']))}
                else:
                    item = {'b64_json': base64.b64encode(png).decode('ascii')}
                data.append(item)
                metadata.append(record)
        return JSONResponse(dict(created=int(time.time()), data=data,
            output_format=args['output_format'], size=f"{args['width']}x{args['height']}", bonsai=metadata))

    async def generations(request):
        if request.headers.get('content-type', '').split(';')[0].strip().lower() != 'application/json':
            return error('Content-Type must be application/json', 415)
        try:
            content = bytearray()
            async for part in request.stream():
                content.extend(part)
                if len(content) > 65536:
                    return error('Image request exceeds 65536 bytes', 413)
            body = json.loads(content)
            if (settings.engine == 'reference-v1' and isinstance(body, dict)
                    and any(body.get(key) is not None for key in ('image', 'images', 'reference_images'))):
                return unsupported_references()
            args = parse_generation(body, settings)
        except (ValueError, UnicodeError) as exc:
            return error(str(exc), param=getattr(exc, 'param', None))
        return await respond_images(request, args)

    def unsupported_references():
        return error(f'Reference images are not supported with BONSAI_IMAGE_ENCODER={settings.encoder} '
                     f'and BONSAI_IMAGE_ENGINE={settings.engine}. Use BONSAI_IMAGE_ENCODER=native '
                     'with BONSAI_IMAGE_ENGINE unset (host-cache-hidden default) to enable reference images.',
                     400, 'image')

    async def edits(request):
        media_type = request.headers.get('content-type', '').split(';')[0].strip().lower()
        if media_type not in ('application/json', 'multipart/form-data'):
            return error('Use application/json or multipart/form-data for image edits', 415)
        try:
            content = bytearray()
            async for part in request.stream():
                content.extend(part)
                if len(content) > MAX_EDIT_BODY_BYTES:
                    return error('Image edit request exceeds 30 MiB', 413)
            # Consume the bounded upload before rejecting this configuration,
            # so clients sending large images receive the JSON error cleanly.
            if settings.engine == 'reference-v1':
                return unsupported_references()
            if media_type == 'application/json':
                body = json.loads(content)
                if not isinstance(body, dict):
                    raise ValueError('Request body must be a JSON object')
                uploads = json_references(body)
                body = {key: value for key, value in body.items() if key not in ('images', 'image', 'reference_images')}
            else:
                # Starlette parses the already bounded cached body, not an unbounded stream.
                request._body = bytes(content)
                async with request.form(max_files=MAX_REFERENCE_IMAGES, max_fields=32, max_part_size=MAX_IMAGE_BYTES) as form:
                    if 'mask' in form:
                        raise ValueError('Masks are not supported; use whole-image reference conditioning')
                    files = [value for key, value in form.multi_items() if key in ('image', 'image[]')]
                    if not 1 <= len(files) <= MAX_REFERENCE_IMAGES:
                        raise ValueError('Provide one or two image/image[] uploads')
                    if any(not hasattr(file, 'read') for file in files):
                        raise ValueError('image/image[] must be uploaded files')
                    uploads = [await file.read(MAX_IMAGE_BYTES + 1) for file in files]
                    body = {key: value for key, value in form.multi_items() if isinstance(value, str) and key not in ('image', 'image[]')}
                    for key in ('n', 'steps', 'seed'):
                        if key in body:
                            if not body[key].isascii() or not body[key].isdecimal() or len(body[key]) > 10:
                                raise InvalidRequest(f'{key} must be a decimal integer', key)
                            body[key] = int(body[key])
            if body.get('mask') is not None:
                raise ValueError('Masks are not supported; this endpoint uses whole-image reference conditioning')
            # Decode all references on CPU before taking the shared CUDA lock.
            references = await anyio.to_thread.run_sync(lambda: [decode_image(data) for data in uploads])
            args = parse_generation(body, settings)
        except (ValueError, UnicodeError) as exc:
            return error(str(exc), param=getattr(exc, 'param', 'image'))
        except HTTPException as exc:
            return error(str(exc.detail), exc.status_code, 'image')
        return await respond_images(request, args, references)

    async def image_file(request):
        identity = request.path_params['identity']
        if not re.fullmatch('[0-9a-f]{32}', identity):
            return error('Image not found', 404)
        extension = request.path_params['extension']
        if extension not in OUTPUT_TYPES:
            return error('Image not found', 404)
        path = settings.output_dir / (identity + '.' + extension)
        if not path.is_file() or path.is_symlink():
            return error('Image not found', 404)
        return FileResponse(path, media_type=OUTPUT_TYPES[extension])

    async def models(request):
        items = []
        if settings.llm_enabled:
            try:
                upstream = await request.app.state.client.get(
                    f'http://127.0.0.1:{settings.llm_port}/v1/models',
                    headers=forwarded_headers(request.headers))
                if upstream.status_code != 200:
                    return JSONResponse(upstream.json(), status_code=upstream.status_code)
                items = upstream.json()['data']
            except (httpx.HTTPError, ValueError, KeyError):
                return error('LLM backend is not ready', 503, code='backend_unavailable')
        if settings.enabled:
            items.append({'id': MODEL_ID, 'object': 'model', 'created': 0, 'owned_by': 'prism-ml'})
        return JSONResponse({'object': 'list', 'data': items})

    async def proxy(request):
        if request.url.path.startswith('/v1/images'):
            return error('Image endpoint not implemented', 404, code='unsupported_endpoint')
        if not settings.llm_enabled:
            if request.url.path in ('/health', '/healthz'):
                return JSONResponse({'status': 'ok'})
            return error('LLM is disabled', 503, code='llm_disabled')
        # A fixed loopback upstream prevents Host/header/path-controlled SSRF.
        url = httpx.URL(f'http://127.0.0.1:{settings.llm_port}').copy_with(
            raw_path=request.scope['raw_path'] + (b'?' + request.scope['query_string']
                                                if request.scope['query_string'] else b''))
        headers = forwarded_headers(request.headers)
        content = request.stream()
        if (request.method == 'POST' and request.url.path in ('/v1/chat/completions', '/chat/completions')
                and request.headers.get('content-type', '').split(';')[0].strip().lower() == 'application/json'
                and not request.headers.get('content-encoding')):
            # Image decoding is CPU work. Bound the upload before buffering,
            # preserve response streaming, and recalculate changed body length.
            upload = bytearray()
            async for chunk in content:
                upload.extend(chunk)
                if len(upload) > MAX_EDIT_BODY_BYTES:
                    return error('Chat request exceeds 30 MiB', 413)
            try:
                content = await anyio.to_thread.run_sync(lambda: normalize_chat_images(bytes(upload)))
            except ValueError as exc:
                return error(str(exc), param='messages')
            headers = [(key, value) for key, value in headers if key.lower() != 'content-length']
        try:
            outbound = request.app.state.client.build_request(request.method, url,
                headers=headers, content=content)
            response = await request.app.state.client.send(outbound, stream=True)
        except httpx.TimeoutException:
            return error('LLM backend timed out', 504, code='backend_timeout')
        except httpx.HTTPError:
            return error('LLM backend is not available', 502, code='backend_unavailable')
        async def response_body():
            try:
                async for chunk in response.aiter_raw():
                    yield chunk
            finally:
                with anyio.CancelScope(shield=True):
                    await response.aclose()
        result = StreamingResponse(response_body(), status_code=response.status_code)
        result.raw_headers = [(k.encode('latin-1'), v.encode('latin-1'))
                              for k, v in forwarded_headers(response.headers)]
        return result

    async def http_error(request, exc):
        response = error(str(exc.detail), exc.status_code)
        if exc.headers:
            response.headers.update(exc.headers)
        return response

    image_routes = [
        Route('/v1/images/generations', generations, methods=['POST']),
        Route('/v1/images/edits', edits, methods=['POST']),
        Route('/v1/images/status', status),
        Route('/v1/images/{identity}.{extension}', image_file, name='image_file'),
    ] if settings.enabled else []
    return Starlette(lifespan=lifespan, exception_handlers={HTTPException: http_error}, routes=[
        *image_routes, Route('/v1/models', models),
        Route('/{path:path}', proxy, methods=['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS', 'HEAD']),
    ])


if __name__ == '__main__':
    from listen import serve
    serve(create_app(Settings.read()), 8080, proxy_headers=False)
