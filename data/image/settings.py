"""Validated image-service configuration; importing this module never loads CUDA."""
import sys
sys.dont_write_bytecode = True
import os
from dataclasses import dataclass
from pathlib import Path


def flag(name, default='0'):
    value = os.environ.get('BONSAI_IMAGE_' + name, default)
    if value not in ('0', '1'):
        raise ValueError(f'BONSAI_IMAGE_{name} must be 0 or 1')
    return value == '1'


def integer(name, default, minimum, maximum):
    value = os.environ.get('BONSAI_IMAGE_' + name, str(default))
    if not value.isascii() or not value.isdecimal() or len(value) > 10:
        raise ValueError(f'BONSAI_IMAGE_{name} must be an integer')
    result = int(value)
    if not minimum <= result <= maximum:
        raise ValueError(f'BONSAI_IMAGE_{name} must be {minimum}..{maximum}')
    return result


@dataclass
class Settings:
    enabled: bool
    llm_enabled: bool
    profile: str
    encoder: str
    width: int
    height: int
    steps: int
    seed: int
    max_sequence_length: int
    tiled_vae: bool
    tile_size: int
    cpu_threads: int
    cuda_budget_mb: int
    download_wait_seconds: int
    download_timeout: int
    port: int
    model_dir: Path
    output_dir: Path

    @classmethod
    def read(cls):
        profile = os.environ.get('BONSAI_IMAGE_PROFILE', 'staged')
        encoder = os.environ.get('BONSAI_IMAGE_ENCODER', 'native')
        if profile not in ('baseline', 'staged'):
            raise ValueError('BONSAI_IMAGE_PROFILE must be baseline or staged')
        if encoder not in ('native', 'small-cpu'):
            raise ValueError('BONSAI_IMAGE_ENCODER must be native or small-cpu')
        if profile == 'baseline' and encoder != 'native':
            raise ValueError('The baseline requires the native encoder')
        width = integer('WIDTH', 512, 256, 2048)
        height = integer('HEIGHT', 512, 256, 2048)
        if width % 32 or height % 32:
            raise ValueError('Image dimensions must be multiples of 32')
        if os.environ.get('BONSAI_IMAGE_GUIDANCE', '1.0') not in ('1', '1.0'):
            raise ValueError('This distilled model requires BONSAI_IMAGE_GUIDANCE=1.0')
        tiled = flag('VAE_TILING')
        tile_size = integer('VAE_TILE_SIZE', 256, 128, 512)
        if tile_size % 32:
            raise ValueError('BONSAI_IMAGE_VAE_TILE_SIZE must be a multiple of 32')
        if profile == 'baseline' and tiled:
            raise ValueError('The baseline requires VAE tiling disabled')
        enabled, llm = flag('ENABLED'), flag('LLM_ENABLED', '1')
        if not enabled and not llm:
            raise ValueError('Enable at least one of image generation or LLM')
        port = integer('MCP_PORT', 8081, 1, 65535)
        if enabled and llm and port == 8080:
            raise ValueError('BONSAI_IMAGE_MCP_PORT conflicts with the LLM container port 8080')
        return cls(
            enabled=enabled, llm_enabled=llm, profile=profile, encoder=encoder,
            width=width, height=height, steps=integer('STEPS', 4, 1, 8),
            seed=integer('SEED', 42, 0, 2**32 - 1),
            max_sequence_length=integer('MAX_SEQUENCE_LENGTH', 256 if encoder == 'small-cpu' else 512,
                                        32, 256 if encoder == 'small-cpu' else 512),
            tiled_vae=tiled, tile_size=tile_size, cpu_threads=integer('CPU_THREADS', 4, 1, 128),
            cuda_budget_mb=integer('CUDA_BUDGET_MB', 3500 if profile == 'staged' else 0, 0, 65536),
            download_wait_seconds=integer('DOWNLOAD_WAIT_SECONDS', 600, 1, 86400),
            download_timeout=integer('DOWNLOAD_TIMEOUT', 3600, 1, 86400), port=port,
            model_dir=Path(os.environ.get('BONSAI_IMAGE_MODEL_DIR', '/models/image')),
            output_dir=Path(os.environ.get('BONSAI_IMAGE_OUTPUT_DIR', '/models/image-output')),
        )


if __name__ == '__main__':
    try:
        Settings.read()
    except ValueError as error:
        print(f'Image configuration error: {error}', file=sys.stderr)
        raise SystemExit(2)
