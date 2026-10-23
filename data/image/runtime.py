"""Ternary-only image pipeline and explicit memory stages."""
import sys
sys.dont_write_bytecode = True
import gc
import hashlib
import importlib.util
import io
import json
import os
import resource
from pathlib import Path
import time
import types
import numpy as np
import torch
from diffusers import Flux2Transformer2DModel, Flux2Pipeline
from gemlite.core import DType, GemLiteLinearTriton, set_packing_bitwidth
from backend_gpu import pipeline_gpu as upstream
from backend_gpu import diffusion_klein as forward


def release():
    gc.collect()
    torch.cuda.empty_cache()


def load_transformer(path):
    """Preserve upstream inference, avoid constructing 16 GB of dense random weights."""
    cfg = json.loads((path / 'config.json').read_text())
    quant = json.loads((path / 'quantization_config.json').read_text())
    if quant['bits'] != 2:
        raise ValueError('Only the pinned ternary INT2 transformer is supported')
    set_packing_bitwidth(quant['packing_bitwidth'])
    # The published autotune cache is H100-specific; GemLite will select/compile
    # kernels for this device. Do not mutate the verified upstream cache file.
    with torch.device('meta'):
        model = Flux2Transformer2DModel.from_config(cfg)
    state = torch.load(path / 'state_dict.pt', map_location='cpu', weights_only=True, mmap=True)
    _, remainder = upstream._load_gemlite_layers_from_state(
        model, state, bits=2, group_size=quant['group_size'], device='cuda:0',
        DType=DType, GemLiteLinearTriton=GemLiteLinearTriton)
    missing, unexpected = model.load_state_dict(remainder, strict=False, assign=True)
    if missing or unexpected:
        raise ValueError(f'Transformer checkpoint mismatch: missing={missing[:8]}, unexpected={unexpected[:8]}')
    model = model.to(dtype=torch.float16, device='cuda:0').eval()
    upstream._null_gemlite_weights(model, GemLiteLinearTriton)
    model._inference_dtype = torch.float16
    return model


class Runtime:
    def __init__(self, settings):
        self.settings = settings
        self.transformer = self.encoder = self.vae = None
        self.tokenizer = self.adapter = None
        self.root = settings.model_dir / 'native'
        torch.set_num_threads(settings.cpu_threads)
        torch.cuda.init()
        if settings.cuda_budget_mb:
            budget = settings.cuda_budget_mb * 1_000_000
            total = torch.cuda.get_device_properties(0).total_memory
            if budget > total:
                raise ValueError('BONSAI_IMAGE_CUDA_BUDGET_MB exceeds the physical CUDA device memory')
            torch.cuda.set_per_process_memory_fraction(budget / total, 0)
        torch.cuda.reset_peak_memory_stats()
        start = time.perf_counter()
        if settings.profile == 'baseline':
            self.transformer = load_transformer(self.root / 'transformer-gemlite-int2')
            self.encoder = upstream._load_text_encoder(self.root / 'text_encoder-hqq-4bit', device='cuda:0')
            self.tokenizer = upstream._load_tokenizer(str(self.root / 'text_encoder-hqq-4bit/tokenizer'))
            self.vae = upstream._load_vae(self.root / 'vae', device='cuda:0')
        elif settings.encoder == 'small-cpu':
            from transformers import AutoModel, AutoTokenizer
            small = settings.model_dir / 'small'
            self.encoder = AutoModel.from_pretrained(small, dtype=torch.bfloat16,
                                                    local_files_only=True).eval()
            self.tokenizer = AutoTokenizer.from_pretrained(small, local_files_only=True)
            adapter_path = settings.model_dir / 'adapter'
            spec = importlib.util.spec_from_file_location('bonsai_adapter_lib', adapter_path / 'src/adapter_lib.py')
            module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = module
            spec.loader.exec_module(module)
            self.adapter_module = module
            self.adapter_path = adapter_path / 'adapter_v14_bal.safetensors'
            self.adapter, self.adapter_metadata = module.load_adapter(str(self.adapter_path), device='cpu', dtype=torch.float32)
        self.startup = self.metrics()
        self.startup['seconds'] = time.perf_counter() - start

    @staticmethod
    def metrics():
        torch.cuda.synchronize()
        return {'cuda_peak_allocated_bytes': torch.cuda.max_memory_allocated(),
                'cuda_peak_reserved_bytes': torch.cuda.max_memory_reserved(),
                'cuda_allocated_bytes': torch.cuda.memory_allocated(),
                'cuda_reserved_bytes': torch.cuda.memory_reserved(),
                'process_peak_rss_bytes': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                'process_rss_bytes': int(Path('/proc/self/statm').read_text().split()[1]) * os.sysconf('SC_PAGE_SIZE')}

    @torch.inference_mode()
    def encode(self, prompt):
        s = self.settings
        if s.encoder == 'native':
            encoder = upstream._load_text_encoder(self.root / 'text_encoder-hqq-4bit', device='cuda:0')
            tokenizer = upstream._load_tokenizer(str(self.root / 'text_encoder-hqq-4bit/tokenizer'))
            embeds = forward._encode_klein_qwen3_prompt(encoder, tokenizer, prompt,
                                                       max_sequence_length=s.max_sequence_length)
            embeds = embeds.cpu()
            del encoder, tokenizer
            release()
            return embeds
        text = self.tokenizer.apply_chat_template([{'role':'user','content':prompt}], tokenize=False,
                                                  add_generation_prompt=True, enable_thinking=False)
        inputs = self.tokenizer(text, return_tensors='pt', padding='max_length', truncation=True,
                                max_length=s.max_sequence_length)
        output = self.encoder(**inputs, output_hidden_states=True, use_cache=False)
        hidden = torch.cat([output.hidden_states[k] for k in (2, 9, 14, 18, 23, 27)], dim=-1)
        return self.adapter(hidden.float()).to(torch.float16)

    @torch.inference_mode()
    def staged(self, prompt, width, height, steps, seed):
        stages = {}
        start = time.perf_counter()
        embeds = self.encode(prompt)
        stages['encode_seconds'] = time.perf_counter() - start
        stages['encode_memory'] = self.metrics()
        transformer = load_transformer(self.root / 'transformer-gemlite-int2')
        embeds = embeds.to('cuda:0', dtype=torch.float16)
        text_ids = Flux2Pipeline._prepare_text_ids(embeds).to('cuda:0')
        if self.settings.encoder == 'small-cpu':
            # The trained adapter drops chat-template attention-sink tokens.
            # Slice IDs after constructing them to preserve original positions.
            drop = int(self.adapter_metadata.get('drop_first', 5))
            if not 0 <= drop < embeds.shape[1]:
                raise ValueError('Invalid adapter drop_first metadata')
            embeds = embeds[:, drop:].contiguous()
            text_ids = text_ids[:, drop:].contiguous()
        generator = torch.Generator(device='cpu').manual_seed(seed)
        noise = torch.randn((1, 128, height // 16, width // 16), generator=generator, dtype=torch.float32)
        noise = noise.to('cuda:0', dtype=torch.float16)
        ids = Flux2Pipeline._prepare_latent_ids(noise).to('cuda:0')
        latents = Flux2Pipeline._pack_latents(noise)
        scheduler = forward._build_default_scheduler()
        timesteps, _ = forward.retrieve_timesteps(scheduler, steps, 'cuda:0',
            sigmas=np.linspace(1., 1. / steps, steps), mu=forward._mflux_empirical_mu(latents.shape[1], steps))
        scheduler.set_begin_index(0)
        guidance = torch.ones((1,), device='cuda:0', dtype=torch.float32)
        start = time.perf_counter()
        for timestep in timesteps:
            prediction = transformer(hidden_states=latents, timestep=timestep.expand(1).to(latents.dtype) / 1000,
                guidance=guidance, encoder_hidden_states=embeds, txt_ids=text_ids, img_ids=ids, return_dict=False)[0]
            latents = scheduler.step(prediction, timestep, latents, return_dict=False)[0].to(torch.float16)
        torch.cuda.synchronize()
        stages['denoise_seconds'] = time.perf_counter() - start
        stages['denoise_memory'] = self.metrics()
        latents = Flux2Pipeline._unpack_latents_with_ids(latents, ids).cpu().to(torch.bfloat16)
        del transformer, prediction, noise, embeds, text_ids, ids, guidance, timestep, timesteps, scheduler
        release()
        vae = upstream._load_vae(self.root / 'vae', device='cuda:0')
        if self.settings.tiled_vae:
            vae.enable_tiling()
            vae.tile_sample_min_size = self.settings.tile_size
            vae.tile_latent_min_size = self.settings.tile_size // 8
            vae.tile_overlap_factor = 0.25
        latents = latents.to('cuda:0')
        mean = vae.bn.running_mean.view(1, -1, 1, 1)
        std = torch.sqrt(vae.bn.running_var.view(1, -1, 1, 1) + vae.config.batch_norm_eps)
        latents = Flux2Pipeline._unpatchify_latents(latents * std + mean)
        start = time.perf_counter()
        image = vae.decode(latents, return_dict=False)[0]
        if not torch.isfinite(image).all().item():
            raise ValueError('VAE produced non-finite pixels')
        pixels = ((image[0].clamp(-1, 1).float() + 1) * 127.5).round().clamp(0, 255).to(torch.uint8)
        from PIL import Image
        result = Image.fromarray(pixels.permute(1, 2, 0).cpu().numpy())
        stages['decode_seconds'] = time.perf_counter() - start
        stages['decode_memory'] = self.metrics()
        del vae, image, latents, pixels, mean, std
        release()
        return result, stages

    @torch.inference_mode()
    def generate(self, prompt, width, height, steps, seed):
        torch.cuda.reset_peak_memory_stats()
        start = time.perf_counter()
        if self.settings.profile == 'baseline':
            image = forward.diffusion_forward(self.transformer, self.encoder, self.tokenizer, self.vae,
                prompt, height=height, width=width, num_steps=steps, seed=seed,
                max_sequence_length=self.settings.max_sequence_length, guidance=1.0)
            stages = {}
        else:
            image, stages = self.staged(prompt, width, height, steps, seed)
        memory = self.metrics()
        elapsed = time.perf_counter() - start
        pixels = np.asarray(image)
        if image.size != (width, height) or image.mode != 'RGB' or float(pixels.std()) < 2:
            raise ValueError('Image failed dimensions/RGB/nonconstant checks')
        buffer = io.BytesIO()
        image.save(buffer, format='PNG')
        data = buffer.getvalue()
        return data, dict(seconds=elapsed, **memory, stages=stages,
                          pixel_mean=float(pixels.mean()), pixel_std=float(pixels.std()),
                          sha256=hashlib.sha256(data).hexdigest())
