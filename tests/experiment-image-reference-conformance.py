#!/usr/bin/env -S python3 -B
"""Compare staged reference denoising with Diffusers' complete Klein pipeline."""
import sys
sys.dont_write_bytecode = True
import argparse
from dataclasses import replace
import hashlib
import importlib.util
import json
from pathlib import Path
import types

spec = importlib.util.spec_from_file_location('reference_experiment', Path(__file__).with_name('experiment-image-references.py'))
experiment = importlib.util.module_from_spec(spec)
spec.loader.exec_module(experiment)
torch = experiment.torch
Flux = experiment.Flux2Pipeline


class DevicePipeline(experiment.Flux2KleinPipeline):
    @property
    def _execution_device(self):
        return torch.device('cuda:0')


@torch.inference_mode()
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sources', type=Path, required=True)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    settings = experiment.Settings.read()
    view = experiment.model_view(settings.model_dir)
    runtime = experiment.ReferenceExperiment(replace(settings, model_dir=Path(view.name)))
    rows = []
    for count in (1, 4):
        refs = [args.sources/f'reference-{i}.png' for i in range(1, count+1)]
        runtime.references = refs
        case = next(c for c in json.loads(args.plan.read_text())['cases'] if c['name']==f'easy-{count}')
        embeds = runtime.encode(case['prompt']).to('cuda:0', dtype=torch.float16)
        # Independently check the official full image-preparation helper, then
        # retain VAE reconstructions to distinguish lost inputs from denoising.
        vae = runtime.activate('vae', lambda: experiment.upstream._load_vae(runtime.root/'vae', device='cuda:0'))
        helper = experiment.Flux2KleinPipeline(scheduler=__import__('runtime').forward._build_default_scheduler(),
            vae=vae, text_encoder=None, tokenizer=None, transformer=None, is_distilled=True)
        inputs = []
        for path in refs:
            with experiment.Image.open(path) as source:
                inputs.append(helper.image_processor.preprocess(source.convert('RGB'),height=512,width=512))
        official_tokens, official_ids = helper.prepare_image_latents(images=inputs,batch_size=1,
            generator=None,device='cuda:0',dtype=torch.bfloat16)
        preparation_equal = torch.equal(official_tokens.cpu(),runtime.cpu_tokens) and torch.equal(official_ids.cpu(),runtime.cpu_ids)
        token_delta = (official_tokens.float().cpu()-runtime.cpu_tokens.float()).abs()
        preparation = dict(bit_identical=preparation_equal,
            ids_identical=torch.equal(official_ids.cpu(),runtime.cpu_ids),
            max_absolute_error=token_delta.max().item(),mean_absolute_error=token_delta.mean().item(),
            changed_values=(token_delta!=0).sum().item(), total_values=token_delta.numel())
        print(json.dumps(dict(count=count,preparation=preparation)),flush=True)
        official_cpu_tokens = official_tokens.cpu()
        if count==4:
            for index in range(4):
                latent = official_tokens[:,index*1024:(index+1)*1024].reshape(1,32,32,128).permute(0,3,1,2)
                mean = vae.bn.running_mean.view(1,-1,1,1)
                std = torch.sqrt(vae.bn.running_var.view(1,-1,1,1)+vae.config.batch_norm_eps)
                decoded = vae.decode(Flux._unpatchify_latents(latent*std+mean),return_dict=False)[0]
                pixels = ((decoded[0].clamp(-1,1).float()+1)*127.5).round().to(torch.uint8)
                experiment.Image.fromarray(pixels.permute(1,2,0).cpu().numpy()).save(args.output.parent/f'vae-roundtrip-{index+1}.png')
            del latent, mean, std, decoded, pixels
        del helper, vae, inputs, official_tokens, official_ids
        runtime.deactivate('vae')
        transformer = runtime.activate('transformer', lambda: __import__('runtime').load_transformer(runtime.root/'transformer-gemlite-int2'))
        noise = torch.randn((1,128,32,32), generator=torch.Generator().manual_seed(42)).to('cuda:0', dtype=torch.float16)
        latents = Flux._pack_latents(noise)
        ids = Flux._prepare_latent_ids(noise).to('cuda:0')
        text_ids = Flux._prepare_text_ids(embeds).to('cuda:0')
        forward = __import__('runtime').forward
        scheduler = forward._build_default_scheduler()
        timesteps, _ = forward.retrieve_timesteps(scheduler, 4, 'cuda:0', sigmas=experiment.np.linspace(1.,.25,4), mu=forward._mflux_empirical_mu(1024,4))
        scheduler.set_begin_index(0)
        for timestep in timesteps:
            prediction = transformer(hidden_states=latents, timestep=timestep.expand(1).to(latents.dtype)/1000,
                guidance=torch.ones(1,device='cuda:0'), encoder_hidden_states=embeds,
                txt_ids=text_ids, img_ids=ids, return_dict=False)[0]
            latents = scheduler.step(prediction,timestep,latents,return_dict=False)[0].to(torch.float16)
        staged = latents.cpu()
        for hook in runtime.hooks:
            hook.remove()
        runtime.hooks = []
        pipeline = DevicePipeline(scheduler=forward._build_default_scheduler(),
            vae=runtime.components['vae'].module, text_encoder=None, tokenizer=None,
            transformer=transformer, is_distilled=True)
        def prepared(self, **kwargs):
            return runtime.reference_tokens, runtime.reference_ids
        pipeline.prepare_image_latents = types.MethodType(prepared, pipeline)
        captured = {}
        def capture(self, step, timestep, kwargs):
            captured['latents'] = kwargs['latents'].detach().cpu()
            return kwargs
        images = [experiment.Image.open(p).convert('RGB') for p in refs]
        pipeline(image=images,prompt_embeds=embeds,width=512,height=512,
                 num_inference_steps=4,guidance_scale=1,latents=noise,
                 output_type='latent',callback_on_step_end=capture,return_dict=False)
        delta = (staged.float()-captured['latents'].float()).abs()
        row = dict(count=count, reference_preparation_bit_identical=preparation_equal,
                   reference_preparation=preparation,
                   bit_identical=torch.equal(staged,captured['latents']),
                   max_absolute_error=delta.max().item(), mean_absolute_error=delta.mean().item())
        rows.append(row)
        print(json.dumps(row),flush=True)
        del pipeline, transformer, embeds, noise, latents, prediction, images
        runtime.deactivate('transformer')
    args.output.write_text(json.dumps(dict(script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        scope='Denoising conformance with identical precomputed reference tokens; not an independent VAE-quality test',results=rows),indent=2)+'\n')
    if not all(r['bit_identical'] and r['reference_preparation_bit_identical'] for r in rows):
        raise SystemExit('Reference denoising differs; inspect errors before attributing quality to the model')


if __name__ == '__main__':
    main()
