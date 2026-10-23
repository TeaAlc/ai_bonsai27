"""Validated Klein reference conditioning in the single REST-owned CUDA runtime."""
import sys
sys.dont_write_bytecode = True
import time
from types import SimpleNamespace
import torch
from diffusers import Flux2KleinPipeline, Flux2Pipeline
from diffusers.pipelines.flux2.pipeline_flux2_klein import Flux2ImageProcessor
from backend_gpu import pipeline_gpu as upstream
from runtime import Runtime as BaseRuntime


class Runtime(BaseRuntime):
    """Use Diffusers' reference VAE encoding, coordinates and token concatenation.

    Hooks add reference tokens to the same unmodified ternary transformer and
    crop its prediction back to generated tokens. References are encoded one at
    a time with the staged VAE; all production runtime files remain unchanged.
    """
    def __init__(self, settings):
        self.references = []
        self.hooks = []
        self.reference_tokens = self.reference_ids = None
        self.reference_seconds = 0
        super().__init__(settings)

    @torch.inference_mode()
    def generate(self, prompt, width, height, steps, seed, references=None):
        from contract import MAX_REFERENCE_IMAGES
        if references and len(references) > MAX_REFERENCE_IMAGES:
            raise ValueError('At most two reference images are allowed')
        self.references = references or []
        try:
            return super().generate(prompt, width, height, steps, seed)
        finally:
            # Clear request-owned tensors/hooks even after interrupted staging.
            for hook in self.hooks:
                hook.remove()
            self.hooks = []
            self.references = []
            self.reference_tokens = self.reference_ids = None
            self.cpu_tokens = self.cpu_ids = None

    def activate(self, name, loader):
        module = super().activate(name, loader)
        if name == 'transformer' and self.references:
            self.reference_tokens = self.cpu_tokens.to('cuda:0', dtype=torch.float16)
            self.reference_ids = self.cpu_ids.to('cuda:0')

            def before(module, args, kwargs):
                self.generated_length = kwargs['hidden_states'].shape[1]
                kwargs['hidden_states'] = torch.cat((kwargs['hidden_states'], self.reference_tokens), dim=1)
                kwargs['img_ids'] = torch.cat((kwargs['img_ids'], self.reference_ids), dim=1)
                return args, kwargs

            def after(module, args, result):
                return (result[0][:, :self.generated_length],)

            self.hooks = [module.register_forward_pre_hook(before, with_kwargs=True),
                          module.register_forward_hook(after)]
        return module

    def deactivate(self, name):
        if name == 'transformer':
            for hook in self.hooks:
                hook.remove()
            self.hooks = []
            self.reference_tokens = self.reference_ids = None
        super().deactivate(name)

    @torch.inference_mode()
    def encode(self, prompt):
        embeds = super().encode(prompt)
        self.reference_seconds = 0
        if not self.references:
            return embeds
        started = time.perf_counter()
        vae = self.activate('vae', lambda: upstream._load_vae(self.root / 'vae', device='cuda:0'))
        helper = SimpleNamespace(vae=vae, _patchify_latents=Flux2KleinPipeline._patchify_latents)
        processor = Flux2ImageProcessor(vae_scale_factor=16)
        latents = []
        try:
            for source in self.references:
                # Match official normalization AND tensor strides. A manual
                # unsqueeze has batch stride 3; although pixels are equal,
                # CUDA selects a numerically different BF16 VAE path.
                tensor = processor.preprocess(source.convert('RGB'),
                    height=source.height, width=source.width)
                tensor = tensor.to('cuda:0', dtype=torch.bfloat16)
                latent = Flux2KleinPipeline._encode_vae_image(helper, tensor, None)
                latents.append(latent.cpu())
                del tensor, latent
            self.cpu_ids = Flux2KleinPipeline._prepare_image_ids(latents)
            self.cpu_tokens = torch.cat([Flux2Pipeline._pack_latents(x) for x in latents], dim=1)
        finally:
            del helper, vae
            self.deactivate('vae')
        self.reference_seconds = time.perf_counter() - started
        return embeds
