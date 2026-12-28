"""MCP adapter for the shared REST image service; never imports CUDA or weights."""
import sys
sys.dont_write_bytecode = True
import base64
import atexit
from contextlib import asynccontextmanager
import datetime
import time
from typing import Annotated, Literal
from pydantic import Field, BaseModel
from contract import MAX_REFERENCE_IMAGES
import httpx
from mcp.server.fastmcp import FastMCP, Context
from starlette.responses import FileResponse, JSONResponse
from artifacts import Artifacts
from contract import OUTPUT_TYPES
from settings import Settings

settings = Settings.read()


mcp = FastMCP('Bonsai' if settings.llm_enabled else 'Bonsai Ternary Image 4B',
              host='0.0.0.0', port=settings.port,
              stateless_http=True, json_response=True)


class ImageArtifact(BaseModel):
    id: str
    url: str
    output_format: str
    size: str
    sha256: str | None
    expires_at: str
    download_immediately: bool
    warning: str


_artifacts = None


def artifacts():
    global _artifacts
    if _artifacts is None:
        _artifacts = Artifacts(settings.output_dir / 'mcp-temporary')
        atexit.register(_artifacts.close)
    return _artifacts


def http_app():
    app = mcp.streamable_http_app()
    original_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(app):
        if settings.enabled:
            artifacts()
        try:
            async with original_lifespan(app) as state:
                yield state
        finally:
            if settings.enabled:
                _artifacts.close()

    app.router.lifespan_context = lifespan
    return app


@mcp.custom_route('/images/{name}', methods=['GET'])
async def download_image(request):
    name = request.path_params['name']
    path = artifacts().get(name) if settings.enabled else None
    if path is None:
        return JSONResponse({'error': 'Image expired or not found'}, status_code=404,
                            headers={'Cache-Control': 'no-store'})
    return FileResponse(path, media_type=OUTPUT_TYPES[path.suffix[1:]],
                        headers={'Cache-Control': 'no-store'})


def rest(method, path, body=None):
    with httpx.Client(base_url='http://127.0.0.1:8080', trust_env=False,
                      timeout=settings.request_timeout) as client:
        response = client.request(method, path, json=body,
            headers={'X-Bonsai-Transient': '1'})
        if response.is_error:
            raise ValueError(response.json()['error']['message'])
        return response.json()


def image_status() -> dict:
    """Return REST configuration, loading peak, supported formats and recommended sizes."""
    return rest('GET', '/v1/images/status')


def generate_image(prompt: str, width: int | None = None, height: int | None = None,
                   steps: int | None = None, seed: int | None = None, output_format: Literal['png', 'jpeg', 'webp'] = 'png',
                   reference_images: Annotated[list[str] | None, Field(max_length=MAX_REFERENCE_IMAGES,
                       description='One or two PNG/JPEG/WebP base64 data URLs, in source image order; omit for text-to-image.')] = None,
                   ctx: Context = None) -> ImageArtifact:
    """Generate one PNG, JPEG or lossless WebP through POST /v1/images/generations.

    Returns only image ID, download URL, expiration time and compact metadata;
    no embedded image or base64 is returned to the agent context.
    DOWNLOAD THE IMAGE IMMEDIATELY. The server deletes image data from disk and
    releases its metadata within at most 15 minutes; expired links return 404.
    Download to the caller's own storage to preserve it. Do not fetch image bytes
    into the agent context unless visual inspection is explicitly needed.

    Reference-image input: supply one or two base64 image data URLs in
    reference_images. MCP sends them to POST /v1/images/edits. More than two
    references are rejected. Inputs are resized to a longest edge <=512.
    References require the native host-cache-hidden or host-cache engine.
    BONSAI_IMAGE_ENCODER=small-cpu uses reference-v1 and does not support
    reference images. Check image_status for capabilities; REST rejection
    messages are passed through as MCP tool errors.
    For reference-image input, describe the desired result in very detailed terms:
    name each source image and its role, the objects and features to preserve,
    placement, and the shared scene, camera perspective and lighting. Detailed
    prompts improve the chance of a good result; identity preservation is not guaranteed.

    Recommended sizes: 384x384, 512x512, 768x768, 1024x1024;
    384x512, 512x384; 512x768, 768x512; 512x1024, 1024x512;
    640x960, 960x640; 576x1024, 1024x576; 768x1024, 1024x768.
    output_format: png (default), jpeg or webp. REST converts the model PNG;
    PNG bytes are unchanged. WebP preserves existing transparency exactly;
    JPEG uses quality 95, 4:4:4 and white behind transparent pixels. Encoding
    does not add transparency. MCP downloads are always temporary, even when
    BONSAI_IMAGE_SAVE_OUTPUTS=1; no permanent MCP image or metadata is saved.
    Dimensions: multiples of 32 in 256..2048; recommendations are not restrictions.
    Omitted width, height, steps and seed use server env settings; shipped defaults
    are 512 square, four steps,
    guidance 1.0, seed 42. REST and MCP share one serialized CUDA runtime.
    """
    body = dict(output_format=output_format, prompt=prompt, model='bonsai-image-4b',
                size=f'{settings.width if width is None else width}x{settings.height if height is None else height}',
                steps=settings.steps if steps is None else steps,
                seed=settings.seed if seed is None else seed)
    path = '/v1/images/generations'
    if reference_images:
        body['images'] = [dict(image_url=image) for image in reference_images]
        path = '/v1/images/edits'
    result = rest('POST', path, body)
    record = result['bonsai'][0]
    request = ctx.request_context.request if ctx is not None else None
    if request is None:
        raise ValueError('MCP HTTP request context is required for a reachable download URL')
    identity, expires = artifacts().put(base64.b64decode(result['data'][0]['b64_json']), output_format)
    url = str(request.base_url).rstrip('/') + '/images/' + identity + '.' + output_format
    return ImageArtifact(id=identity, url=url, output_format=output_format,
                size=body['size'], sha256=record.get('sha256'),
                expires_at=datetime.datetime.fromtimestamp(expires, datetime.timezone.utc).isoformat(),
                download_immediately=True,
                warning='Download immediately: image data is deleted within 15 minutes.')


def chat_completion(messages: list[dict], reasoning_effort: Literal['low', 'medium', 'xhigh'] = 'medium',
                    max_tokens: Annotated[int, Field(ge=1, le=4096)] = 4096,
                    enable_thinking: bool = True) -> dict:
    """Chat with the selected language model.

    Pass OpenAI messages with role and content. For vision, use content parts
    containing text and image_url with an inline PNG, JPEG or WebP data URL.
    Returns the OpenAI completion, including reasoning and usage where available.
    """
    payload = {
        'model': settings.llm_model, 'messages': messages,
        'max_tokens': max_tokens,
        'chat_template_kwargs': {'enable_thinking': enable_thinking},
    }
    if enable_thinking:
        payload['reasoning_effort'] = reasoning_effort
        payload['chat_template_kwargs']['reasoning_effort'] = reasoning_effort
    return rest('POST', '/v1/chat/completions', payload)


if settings.enabled:
    mcp.add_tool(image_status)
    mcp.add_tool(generate_image)
if settings.llm_enabled:
    mcp.add_tool(chat_completion)


if __name__ == '__main__':
    if settings.enabled:
        for attempt in range(120):
            try:
                image_status()
                break
            except (httpx.HTTPError, ValueError):
                time.sleep(1)
        else:
            raise SystemExit('Shared image REST service did not become ready')
    from listen import serve
    serve(http_app(), settings.port, log_level=mcp.settings.log_level.lower())
