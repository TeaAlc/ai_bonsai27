"""Native image generation with prepared host components and bounded CUDA residency."""
import sys
sys.dont_write_bytecode = True
import time
import numpy as np
import torch
from diffusers import Flux2Pipeline
from gemlite.core import GemLiteLinearTriton
from backend_gpu import pipeline_gpu as upstream
from backend_gpu import diffusion_klein as forward
from reference.staged_v1 import Runtime as ReferenceRuntime, load_transformer, release
from residency import HostComponent


class Runtime(ReferenceRuntime):
    def __init__(self, settings):
        self.components = {}
        super().__init__(settings)

    def metrics(self):
        return dict(ReferenceRuntime.metrics(),
                    host_component_bytes=sum(component.host_bytes for component in self.components.values()),
                    cached_components=len(self.components),
                    cuda_resident_components=[name for name, component in self.components.items() if component.active])

    def activate(self, name, loader):
        if name in self.components and self.components[name].active:
            return self.components[name].module
        # The small VAE remains resident. Only the two large components are
        # mutually exclusive, including during next-request encoder prefetch.
        if name != 'vae' and any(component.active for key, component in self.components.items()
                                 if key not in ('vae', name)):
            raise RuntimeError('Cannot overlap text encoder and transformer on CUDA')
        if name not in self.components:
            self.components[name] = HostComponent(loader(), GemLiteLinearTriton)
            return self.components[name].module
        return self.components[name].onload()

    def deactivate(self, name):
        if name == 'vae':
            # Both reference encoding and output decoding reuse this VAE.
            return
        self.components[name].offload()
        release()

    @torch.inference_mode()
    def generate(self, prompt, width, height, steps, seed):
        try:
            return super().generate(prompt, width, height, steps, seed)
        except BaseException:
            # A failed request must not strand a large component on CUDA. The
            # next request can reuse the VAE and reload its text encoder.
            for name, component in self.components.items():
                if component.active and name != 'vae':
                    self.deactivate(name)
            release()
            raise

    @torch.inference_mode()
    def encode(self, prompt):
        encoder = self.activate('encoder', lambda: upstream._load_text_encoder(
            self.root / 'text_encoder-hqq-4bit', device='cuda:0'))
        if self.tokenizer is None:
            self.tokenizer = upstream._load_tokenizer(str(self.root / 'text_encoder-hqq-4bit/tokenizer'))
        # Hidden states come from the identical native model. Vocabulary logits
        # are unused by the conditioner; this independent candidate skips them.
        model = encoder.model if self.settings.engine == 'host-cache-hidden' else encoder
        try:
            embeds = forward._encode_klein_qwen3_prompt(model, self.tokenizer, prompt,
                max_sequence_length=self.settings.max_sequence_length).cpu()
        finally:
            self.deactivate('encoder')
        return embeds

    @torch.inference_mode()
    def staged(self, prompt, width, height, steps, seed):
        stages = {}
        start = time.perf_counter()
        embeds = self.encode(prompt)
        stages['encode_seconds'] = time.perf_counter() - start
        stages['encode_memory'] = self.metrics()
        start_load = time.perf_counter()
        transformer = self.activate('transformer', lambda: load_transformer(self.root / 'transformer-gemlite-int2'))
        stages['transformer_onload_seconds'] = time.perf_counter() - start_load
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
        start_load = time.perf_counter()
        self.deactivate('transformer')
        stages['transformer_offload_seconds'] = time.perf_counter() - start_load
        start_load = time.perf_counter()
        vae = self.activate('vae', lambda: upstream._load_vae(self.root / 'vae', device='cuda:0'))
        stages['vae_onload_seconds'] = time.perf_counter() - start_load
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
        start_load = time.perf_counter()
        self.deactivate('vae')
        stages['vae_offload_seconds'] = time.perf_counter() - start_load
        # Decoding temporaries are gone before loading the encoder. Include
        # prefetch in request latency and peak-memory accounting, rather than
        # moving that work outside the measured request.
        release()
        start_load = time.perf_counter()
        self.activate('encoder', lambda: upstream._load_text_encoder(
            self.root / 'text_encoder-hqq-4bit', device='cuda:0'))
        stages['encoder_prefetch_seconds'] = time.perf_counter() - start_load
        stages['ready_memory'] = self.metrics()
        return result, stages
