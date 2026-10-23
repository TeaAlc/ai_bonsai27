"""MCP adapter for the shared REST image service; never imports CUDA or weights."""
import sys
sys.dont_write_bytecode = True
import base64
import json
import time
from typing import Annotated, Literal
from pydantic import Field
from contract import MAX_REFERENCE_IMAGES
import httpx
from mcp.server.fastmcp import FastMCP, Image
from mcp.types import ImageContent, TextContent
from settings import Settings

settings = Settings.read()
mcp = FastMCP('Bonsai Ternary Image 4B', host='0.0.0.0', port=settings.port,
              stateless_http=True, json_response=True)


def rest(method, path, body=None):
    with httpx.Client(base_url='http://127.0.0.1:8080', trust_env=False,
                      timeout=settings.request_timeout) as client:
        response = client.request(method, path, json=body)
        if response.is_error:
            raise ValueError(response.json()['error']['message'])
        return response.json()


@mcp.tool()
def image_status() -> dict:
    """Return REST configuration, loading peak, supported formats and recommended sizes."""
    return rest('GET', '/v1/images/status')


@mcp.tool()
def generate_image(prompt: str, width: int | None = None, height: int | None = None,
                   steps: int | None = None, seed: int | None = None, output_format: Literal['png', 'jpeg', 'webp'] = 'png',
                   reference_images: Annotated[list[str] | None, Field(max_length=MAX_REFERENCE_IMAGES,
                       description='One or two PNG/JPEG/WebP base64 data URLs, in source image order; omit for text-to-image.')] = None) -> list[ImageContent | TextContent]:
    """Generate one PNG, JPEG or lossless WebP through POST /v1/images/generations.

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
    does not add transparency. Returns an image with matching MIME type plus
    JSON metadata (output/source checksums, model timing and CPU encoding time).
    Base64/MCP responses save no server files unless persistence is enabled.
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
    return [Image(data=base64.b64decode(result['data'][0]['b64_json']), format=result['output_format']).to_image_content(),
            TextContent(type='text', text=json.dumps(result['bonsai'][0]))]


if __name__ == '__main__':
    # Do not advertise MCP readiness before its single REST backend is ready.
    for attempt in range(120):
        try:
            image_status()
            break
        except (httpx.HTTPError, ValueError):
            time.sleep(1)
    else:
        raise SystemExit('Shared image REST service did not become ready')
    from listen import serve
    serve(mcp.streamable_http_app(), settings.port, log_level=mcp.settings.log_level.lower())
