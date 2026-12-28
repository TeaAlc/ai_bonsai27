"""Validated image-service configuration; importing this module never loads CUDA."""
import sys
sys.dont_write_bytecode = True
import os
from dataclasses import dataclass
from pathlib import Path


def flag(name, default='0'):
    value = os.environ.get('BONSAI_IMAGE_' + name) or default
    if value not in ('0', '1'):
        raise ValueError(f'BONSAI_IMAGE_{name} must be 0 or 1')
    return value == '1'


def integer(name, default, minimum, maximum):
    value = os.environ.get('BONSAI_IMAGE_' + name) or str(default)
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
    llm_model: str
    engine: str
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
    llm_port: int
    request_timeout: int
    model_dir: Path
    save_outputs: bool
    output_dir: Path

    @property
    def mcp_enabled(self):
        return self.enabled or (self.llm_enabled and self.llm_model == 'neutrino-2')

    @classmethod
    def read(cls):
        profile = os.environ.get('BONSAI_IMAGE_PROFILE') or 'staged'
        encoder = os.environ.get('BONSAI_IMAGE_ENCODER') or 'native'
        default_engine = 'host-cache-hidden' if profile == 'staged' and encoder == 'native' else 'reference-v1'
        engine = os.environ.get('BONSAI_IMAGE_ENGINE') or default_engine
        if engine not in ('reference-v1', 'host-cache', 'host-cache-hidden'):
            raise ValueError('BONSAI_IMAGE_ENGINE must be reference-v1, host-cache or host-cache-hidden')
        if engine != 'reference-v1' and (profile != 'staged' or encoder != 'native'):
            raise ValueError('Host caching requires the staged profile and native encoder')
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
        if (os.environ.get('BONSAI_IMAGE_GUIDANCE') or '1.0') not in ('1', '1.0'):
            raise ValueError('This distilled model requires BONSAI_IMAGE_GUIDANCE=1.0')
        tiled = flag('VAE_TILING')
        tile_size = integer('VAE_TILE_SIZE', 256, 128, 512)
        if tile_size % 32:
            raise ValueError('BONSAI_IMAGE_VAE_TILE_SIZE must be a multiple of 32')
        if profile == 'baseline' and tiled:
            raise ValueError('The baseline requires VAE tiling disabled')
        enabled, llm = flag('ENABLED', '1'), flag('LLM_ENABLED', '1')
        if not enabled and not llm:
            raise ValueError('Enable at least one of image generation or LLM')
        port = integer('MCP_PORT', 8081, 1, 65535)
        llm_port = integer('LLM_PORT', 8082, 1, 65535)
        llm_model = os.environ.get('BONSAI_LLM_MODEL') or 'bonsai2-27b'
        if (enabled or (llm and llm_model == 'neutrino-2')) and (port == 8080 or llm_port in (8080, port)):
            raise ValueError('Image MCP, internal LLM and public API ports must differ')
        output_dir = Path(os.environ.get('BONSAI_IMAGE_OUTPUT_DIR') or '/outputs')
        model_dir = Path(os.environ.get('BONSAI_IMAGE_MODEL_DIR') or '/models')
        output = output_dir.resolve()
        cache = model_dir.resolve()
        if (not output_dir.is_absolute() or output == Path('/')
                or output.is_relative_to(Path('/models')) or output.is_relative_to(cache)
                or cache.is_relative_to(output)):
            raise ValueError('Image outputs must use an absolute path outside the model cache')
        return cls(
            enabled=enabled, llm_enabled=llm, llm_model=llm_model, engine=engine, profile=profile, encoder=encoder,
            width=width, height=height, steps=integer('STEPS', 4, 1, 8),
            seed=integer('SEED', 42, 0, 2**32 - 1),
            max_sequence_length=integer('MAX_SEQUENCE_LENGTH', 256 if encoder == 'small-cpu' else 512,
                                        32, 256 if encoder == 'small-cpu' else 512),
            tiled_vae=tiled, tile_size=tile_size, cpu_threads=integer('CPU_THREADS', 4, 1, 128),
            cuda_budget_mb=integer('CUDA_BUDGET_MB', 3500 if profile == 'staged' else 0, 0, 65536),
            download_wait_seconds=integer('DOWNLOAD_WAIT_SECONDS', 600, 1, 86400),
            download_timeout=integer('DOWNLOAD_TIMEOUT', 3600, 1, 86400), port=port,
            llm_port=llm_port, request_timeout=integer('REQUEST_TIMEOUT', 600, 1, 86400),
            model_dir=model_dir,
            save_outputs=flag('SAVE_OUTPUTS'),
            output_dir=output_dir,
        )


if __name__ == '__main__':
    try:
        Settings.read()
    except ValueError as error:
        print(f'Image configuration error: {error}', file=sys.stderr)
        raise SystemExit(2)
