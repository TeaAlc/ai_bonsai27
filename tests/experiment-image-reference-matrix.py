#!/usr/bin/env -S python3 -B
"""Warmed, multi-seed reference experiment; never exposes a public editing API."""
import sys
sys.dont_write_bytecode = True
import argparse
from dataclasses import replace
import hashlib
import importlib.util
import json
from pathlib import Path
import statistics
import datetime

spec = importlib.util.spec_from_file_location('reference_experiment', Path(__file__).with_name('experiment-image-references.py'))
experiment = importlib.util.module_from_spec(spec)
spec.loader.exec_module(experiment)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', required=True, type=Path)
    parser.add_argument('--sources', required=True, type=Path)
    parser.add_argument('--output-dir', required=True, type=Path)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    paths = [args.sources / f'reference-{i}.png' for i in range(1, 5)]
    # Validate all sources before loading any CUDA component.
    for path in paths:
        with experiment.Image.open(path) as image:
            if image.size != (512, 512):
                raise ValueError('This identified protocol requires 512x512 reference inputs')
            image.verify()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    settings = experiment.Settings.read()
    view = experiment.model_view(settings.model_dir)
    runtime = experiment.ReferenceExperiment(replace(settings, model_dir=Path(view.name)))
    report = dict(protocol='reference-matrix-v2', started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  plan=plan, plan_sha256=digest(args.plan), script_sha256=digest(__file__),
                  integration_sha256=digest(spec.origin), runtime_sha256=digest(Path(__file__).parents[1]/'data/image/runtime.py'),
                  sources=[dict(path=str(p), sha256=digest(p)) for p in paths], records=[])
    cases = list(plan['cases'])
    cases.append(dict(next(c for c in cases if c['name']=='hard-4'), name='hard-4-1024', size=1024))
    for case in cases:
        runtime.references = paths[:case['count']]
        size = case.get('size', plan['width'])
        for index, seed in enumerate(plan['warmup_seeds'] + plan['seeds']):
            row = dict(case=case['name'], phase='warmup' if index<2 else 'measured',
                       seed=seed, size=size, prompt=case['prompt'], count=case['count'])
            try:
                png, metadata = runtime.generate(case['prompt'], size, size, plan['steps'], seed)
                path = args.output_dir / f'{case["name"]}-{seed}.png'
                path.write_bytes(png)
                row.update(success=True, path=str(path), sha256=digest(path), metadata=metadata,
                           reference_encode_seconds=runtime.reference_seconds)
            except Exception as exc:
                row.update(success=False, error=f'{type(exc).__name__}: {exc}', metadata=runtime.metrics())
            report['records'].append(row)
            (args.output_dir/'report.json').write_text(json.dumps(report, indent=2)+'\n')
            print(f'{case["name"]} {row["phase"]} seed={seed}: {row.get("metadata", {}).get("seconds", row.get("error"))}', flush=True)
            if not row['success']:
                break
    report['summary'] = {}
    for case in cases:
        rows = [r for r in report['records'] if r['case']==case['name']]
        measured = [r for r in rows if r['phase']=='measured' and r['success']]
        report['summary'][case['name']] = dict(completed=len(measured),
            seconds_median=statistics.median(r['metadata']['seconds'] for r in measured) if len(measured)==3 else None,
            cuda_peak_reserved_bytes=max(r['metadata']['cuda_peak_reserved_bytes'] for r in rows),
            process_peak_rss_bytes=max(r['metadata']['process_peak_rss_bytes'] for r in rows))
    report['finished_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    (args.output_dir/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report['summary'], indent=2), flush=True)


if __name__ == '__main__':
    main()
