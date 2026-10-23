"""MCP adapter for the shared REST image service; never imports CUDA or weights."""
import sys
sys.dont_write_bytecode = True
import base64
import json
import time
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
    """Return configuration and loading peak from the shared image REST service."""
    return rest('GET', '/v1/images/status')


@mcp.tool()
def generate_image(prompt: str, width: int | None = None, height: int | None = None,
                   steps: int | None = None, seed: int | None = None, output_format: str = 'png') -> list[ImageContent | TextContent]:
    """Generate one PNG, JPEG or lossless WebP through POST /v1/images/generations.

    Recommended sizes: 384x384, 512x512, 768x768, 1024x1024;
    384x512, 512x384; 512x768, 768x512; 512x1024, 1024x512;
    640x960, 960x640; 576x1024, 1024x576; 768x1024, 1024x768.
    output_format: png (default), jpeg or webp. REST converts the model PNG;
    WebP preserves transparency; JPEG uses white behind transparent pixels.
    Dimensions: multiples of 32 in 256..2048. Default: 512 square, four steps,
    guidance 1.0, seed 42. REST and MCP share one serialized CUDA runtime.
    """
    body = dict(output_format=output_format, prompt=prompt, model='bonsai-image-4b',
                size=f'{settings.width if width is None else width}x{settings.height if height is None else height}',
                steps=settings.steps if steps is None else steps,
                seed=settings.seed if seed is None else seed)
    result = rest('POST', '/v1/images/generations', body)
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
    mcp.run(transport='streamable-http')
