#!/usr/bin/env -S python3 -B
"""Dependency-free REST image request and explicitly warmed benchmark clients."""
import sys
sys.dont_write_bytecode = True
import argparse
import base64
import datetime
import hashlib
import json
import os
from pathlib import Path
import statistics
import time
import urllib.error
import urllib.request
import uuid
from api_http import urlopen


def call(base, path, body=None):
    request = urllib.request.Request(base + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={'Content-Type': 'application/json', 'Accept': 'application/json'})
    try:
        with urlopen(request, timeout=int(os.environ.get('BONSAI_IMAGE_REQUEST_TIMEOUT', '600'))) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f'HTTP {exc.code}: {exc.read().decode(errors="replace")}') from exc


def render(base, directory, name, arguments):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / (name + '-request.json')).write_text(json.dumps(arguments, indent=2) + '\n')
    start = time.perf_counter()
    response = call(base, '/v1/images/generations', arguments)
    elapsed = time.perf_counter() - start
    if not isinstance(response.get('data'), list) or len(response['data']) != arguments.get('n', 1):
        raise ValueError('Unexpected image count in REST response')
    images = []
    for index, item in enumerate(response['data']):
        png = base64.b64decode(item['b64_json'], validate=True)
        fmt = response.get('output_format', 'png')
        signatures = {'png': b'\x89PNG\r\n\x1a\n', 'jpeg': b'\xff\xd8\xff', 'webp': b'RIFF'}
        if fmt not in signatures or not png.startswith(signatures[fmt]) or (fmt == 'webp' and png[8:12] != b'WEBP'):
            raise ValueError('REST response did not contain the requested image format')
        if fmt != arguments.get('output_format', 'png'):
            raise ValueError('REST returned a different output format')
        path = directory / f'{name}-{index + 1}.{fmt}'
        path.write_bytes(png)
        images.append({'path': str(path), 'sha256': hashlib.sha256(png).hexdigest()})
    (directory / (name + '-response.json')).write_text(json.dumps(response, indent=2) + '\n')
    return dict(name=name, arguments=arguments, request_seconds=elapsed, images=images,
                metadata=response.get('bonsai', []))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['request', 'benchmark'])
    parser.add_argument('--base-url', default=os.environ.get('BONSAI_BASE_URL', 'http://127.0.0.1:8080'))
    parser.add_argument('--prompt', default='A photorealistic red fox walking through a snowy pine forest at dusk, detailed red fur, blue shadows, natural lighting.')
    parser.add_argument('--output-format', choices=['png', 'jpeg', 'webp'], default='png')
    parser.add_argument('--size', default='512x512')
    parser.add_argument('--n', type=int, default=1)
    parser.add_argument('--seed', type=int, default=int(os.environ.get('BONSAI_IMAGE_SEED', '42')))
    parser.add_argument('--steps', type=int, default=int(os.environ.get('BONSAI_IMAGE_STEPS', '4')))
    parser.add_argument('--output-dir', default=os.environ.get('BONSAI_IMAGE_HOST_OUTPUT_DIR', 'outputs'))
    parser.add_argument('--result', default=os.environ.get('BONSAI_IMAGE_BENCHMARK_RESULT'))
    args = parser.parse_args()
    base = args.base_url.rstrip('/')
    if base.endswith('/v1'):
        base = base[:-3]
    run_id = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:8]
    directory = Path(args.output_dir).resolve() / ('image-' + args.mode + '-' + run_id)
    common = dict(output_format=args.output_format, model='bonsai-image-4b', prompt=args.prompt, steps=args.steps, seed=args.seed)
    if args.mode == 'request':
        result = render(base, directory, 'request', dict(common, size=args.size, n=args.n))
        print(json.dumps(result, indent=2))
        return
    warmups, records, quality = [], [], []
    cases = json.loads(Path(__file__).with_name('image-cases.json').read_text())
    for size in (512, 1024):
        for index in range(2):
            warmups.append(render(base, directory, f'{size}-warmup-{index+1}', dict(common, size=f'{size}x{size}')))
        for index in range(3):
            records.append(render(base, directory, f'{size}-{index+1}',
                                  dict(common, prompt=cases['performance_prompts'][index], size=f'{size}x{size}', seed=(args.seed + index) % 2**32)))
        if size == 512:
            for case in cases['quality_cases']:
                quality.append(render(base, directory, 'quality-' + case['id'],
                    dict(common, size='512x512', prompt=case['prompt'], seed=case['seed'])))
    summary = {}
    for size in (512, 1024):
        selected = [r for r in records if r['arguments']['size'] == f'{size}x{size}']
        metadata = [m for r in selected for m in r['metadata']]
        summary[str(size)] = dict(completed=len(selected),
            request_seconds_median=statistics.median(r['request_seconds'] for r in selected),
            request_seconds_min=min(r['request_seconds'] for r in selected),
            request_seconds_max=max(r['request_seconds'] for r in selected))
        for key in ('cuda_peak_allocated_bytes', 'cuda_peak_reserved_bytes', 'process_peak_rss_bytes', 'process_rss_bytes'):
            # Preserve missing counters as null rather than inventing zero use.
            summary[str(size)][key] = max((m[key] for m in metadata if key in m), default=None)
    report = dict(protocol=1, transport='REST', base_url=base, utc=run_id,
                  warmup_count_per_resolution=2, warmups=warmups, records=records,
                  quality_records=quality, quality_review='pending manual inspection', summary=summary,
                  client_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  status=call(base, '/v1/images/status'))
    path = Path(args.result) if args.result else Path('results') / ('image-rest-' + run_id + '.json')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(report=str(path.resolve()), outputs=str(directory), summary=summary), indent=2))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, RuntimeError) as error:
        print(f'Image request failed: {error}', file=sys.stderr)
        raise SystemExit(1)
