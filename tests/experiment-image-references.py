#!/usr/bin/env -S python3 -B
"""Isolated ternary reference-conditioning experiment; no public API changes."""
import sys
sys.dont_write_bytecode = True
import argparse
from dataclasses import replace
import datetime
import hashlib
import json
from pathlib import Path
import statistics
import time
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'data/image'))
import numpy as np
from PIL import Image
import torch
from diffusers import Flux2KleinPipeline, Flux2Pipeline
from diffusers.pipelines.flux2.pipeline_flux2_klein import Flux2ImageProcessor
from backend_gpu import pipeline_gpu as upstream
from model_cache import model_view
from runtime import Runtime
from settings import Settings


class ReferenceExperiment(Runtime):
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
            for path in self.references:
                with Image.open(path) as source:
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True)
    args = parser.parse_args()
    directory = Path(args.output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    settings = Settings.read()
    view = model_view(settings.model_dir)
    runtime = ReferenceExperiment(replace(settings, model_dir=Path(view.name)))
    records = []
    sources = [
        'Studio product photograph of one red toy robot, square head, two large round blue eyes, cyan five-pointed star on its chest, short blocky legs, plain light gray background, full object centered.',
        'Studio product photograph of one turquoise ceramic teapot with a large golden crescent moon on its side, curved handle and long spout, plain light gray background, full object centered.',
        'Studio product photograph of one purple rain boot with bright yellow horizontal stripes, tall shaft, thick yellow sole, plain light gray background, full object centered.',
        'Studio product photograph of one orange origami paper crane with a long pointed beak and two folded wings, plain light gray background, full object centered.',
    ]
    paths = []
    for i, prompt in enumerate(sources, 1):
        png, metadata = runtime.generate(prompt, 512, 512, 4, 200 + i)
        path = directory / f'reference-{i}.png'
        path.write_bytes(png)
        paths.append(path)
        records.append(dict(name=f'reference-{i}', phase='source', prompt=prompt,
                            seed=200+i, metadata=metadata, path=str(path)))
        print(f'Source {i} generated', flush=True)
    prompts = {
        0: 'Place the exact object from image 1 on a round gray plinth on a sandy beach. Preserve its shape, colors and markings. No additional objects.',
        1: 'Place the exact object from image 1 on a round gray plinth on a sandy beach. Preserve its shape, colors and markings. No additional objects.',
        2: 'Place the object from image 1 on the left and the object from image 2 on the right on a gray table. Preserve their exact designs, colors and markings. Show exactly two separate objects. Plain white studio background.',
        3: 'Place the object from image 1 on the left, the object from image 2 in the middle and the object from image 3 on the right on a gray table. Preserve their exact designs, colors and markings. Show exactly three separate objects. Plain white studio background.',
        4: 'Arrange the object from image 1 at top left, the object from image 2 at top right, the object from image 3 at bottom left, and the object from image 4 at bottom right on a gray table. Preserve their exact designs, colors and markings. Show exactly four separate objects in one cohesive studio photograph. Plain white background.',
    }
    plan = [(f'refs-{count}-512', count, 512, False) for count in (0, 1, 2, 3, 4)]
    plan += [('refs-4-reversed-512', 4, 512, True), ('refs-4-1024', 4, 1024, False)]
    for name, count, size, reverse in plan:
        runtime.references = list(reversed(paths[:count])) if reverse else paths[:count]
        for index in range(5):
            phase = 'warmup' if index < 2 else 'timing'
            started = time.perf_counter()
            record = dict(name=name, phase=phase, index=index, count=count, size=size,
                          prompt=prompts[count], seed=42, references=[str(p) for p in runtime.references])
            try:
                png, metadata = runtime.generate(prompts[count], size, size, 4, 42)
                path = directory / f'{name}-{index}.png'
                path.write_bytes(png)
                record.update(success=True, path=str(path), metadata=metadata,
                              reference_encode_seconds=runtime.reference_seconds)
            except Exception as exc:
                record.update(success=False, error=f'{type(exc).__name__}: {exc}', metadata=runtime.metrics())
            record['operation_seconds'] = time.perf_counter() - started
            records.append(record)
            (directory/'records.json').write_text(json.dumps(records, indent=2)+'\n')
            print(f'{name} {phase} {index}: {record["success"]}', flush=True)
            if not record['success']:
                break
    summary = {}
    for name, count, size, reverse in plan:
        rows = [r for r in records if r['name'] == name]
        timed = [r for r in rows if r['phase'] == 'timing' and r.get('success')]
        summary[name] = dict(completed=len(timed), success=len(timed)==3,
            seconds_median=statistics.median(r['metadata']['seconds'] for r in timed) if len(timed)==3 else None,
            cuda_peak_reserved_bytes=max(r['metadata']['cuda_peak_reserved_bytes'] for r in rows),
            process_peak_rss_bytes=max(r['metadata']['process_peak_rss_bytes'] for r in rows))
    report = dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), protocol='isolated-reference-experiment-v1',
        script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        source_references=[dict(path=str(p),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths],
        warmups_per_configuration=2, timings_per_configuration=3,
        settings=dict(engine=settings.engine,profile=settings.profile,encoder=settings.encoder,cuda_budget_mb=settings.cuda_budget_mb),
        summary=summary, records=records, quality_review='pending visual inspection')
    (directory/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(summary,indent=2),flush=True)


if __name__ == '__main__':
    main()
