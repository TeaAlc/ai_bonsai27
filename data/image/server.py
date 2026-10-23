"""Streamable HTTP MCP for serialized, local ternary image generation."""
import sys
sys.dont_write_bytecode = True
import datetime
import hashlib
import json
import os
from pathlib import Path
import threading
import uuid
from mcp.server.fastmcp import FastMCP, Image
from mcp.types import ImageContent, TextContent
from settings import Settings
from runtime import Runtime

settings = Settings.read()
settings.output_dir.mkdir(parents=True, exist_ok=True)
runtime = Runtime(settings)
lock = threading.Lock()
mcp = FastMCP('Bonsai Ternary Image 4B', host='0.0.0.0', port=settings.port,
              stateless_http=True, json_response=True)


@mcp.tool()
def image_status() -> dict:
    """Return configuration, GPU identity and loading peak; does not generate an image."""
    import torch
    return {'model':'prism-ml/bonsai-image-ternary-4B-gemlite-2bit',
            'profile':settings.profile, 'encoder':settings.encoder,
            'vae_tiling':settings.tiled_vae, 'width':settings.width, 'height':settings.height,
            'vae_tile_size':settings.tile_size, 'cpu_threads':settings.cpu_threads,
            'cuda_budget_mb':settings.cuda_budget_mb,
            'steps':settings.steps, 'guidance':1.0, 'seed':settings.seed,
            'max_sequence_length':settings.max_sequence_length,
            'gpu':torch.cuda.get_device_name(0), 'startup':runtime.startup,
            'torch':torch.__version__, 'model_manifest_sha256':hashlib.sha256(
                Path(__file__).with_name('models.json').read_bytes()).hexdigest()}


@mcp.tool()
def generate_image(prompt: str, width: int | None = None, height: int | None = None,
                   steps: int | None = None, seed: int | None = None) -> list[ImageContent | TextContent]:
    """Generate one PNG with ternary Bonsai; return image content and measured metadata.

    Dimensions must be multiples of 32 in 256..2048. Default: 512 square, four
    steps, guidance 1.0, seed 42. Requests serialize to bound GPU memory.
    """
    width = settings.width if width is None else width
    height = settings.height if height is None else height
    steps = settings.steps if steps is None else steps
    seed = settings.seed if seed is None else seed
    if not prompt.strip() or len(prompt) > 8000:
        raise ValueError('Prompt must contain 1..8000 characters')
    if any(type(x) is not int or x < 256 or x > 2048 or x % 32 for x in (width, height)):
        raise ValueError('Dimensions must be multiples of 32 in 256..2048')
    if type(steps) is not int or not 1 <= steps <= 8 or type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError('Steps must be 1..8 and seed 0..4294967295')
    with lock:
        identity = uuid.uuid4().hex
        record = dict(id=identity, utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                      prompt=prompt, width=width, height=height, steps=steps, seed=seed,
                      status=image_status())
        try:
            png, metrics = runtime.generate(prompt, width, height, steps, seed)
            path = settings.output_dir / (identity + '.png')
            temporary = path.with_suffix('.tmp')
            temporary.write_bytes(png)
            os.replace(temporary, path)
            record.update(success=True, output=str(path), **metrics)
        except Exception as error:
            record.update(success=False, error=str(error), **runtime.metrics())
            (settings.output_dir / (identity + '.json')).write_text(json.dumps(record, indent=2)+'\n')
            raise
        (settings.output_dir / (identity + '.json')).write_text(json.dumps(record, indent=2)+'\n')
        return [Image(data=png, format='png').to_image_content(),
                TextContent(type='text', text=json.dumps(record))]


if __name__ == '__main__':
    mcp.run(transport='streamable-http')
