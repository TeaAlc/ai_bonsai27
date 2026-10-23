#!/usr/bin/env -S python3 -B
"""Validate real REST/MCP codecs, lossless pixels, URLs and source identities."""
import sys
sys.dont_write_bytecode = True
import argparse
import base64
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import time
import urllib.request
from PIL import Image, ImageChops, ImageStat


def post(url, body, mcp=False):
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers={
        'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream' if mcp else 'application/json'})
    with urllib.request.urlopen(request, timeout=240) as response:
        return json.loads(response.read())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:8080')
    parser.add_argument('--mcp-url', default='http://127.0.0.1:8081/mcp')
    parser.add_argument('--output-dir', required=True)
    args = parser.parse_args()
    directory = Path(args.output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    records = []
    prompt = 'A red fox beside a blue ceramic teapot on a wooden table, green forest behind, detailed fur, warm natural light.'
    endpoint = args.base_url + '/v1/images/generations'
    for size in (512, 1024):
        common = dict(prompt=prompt, size=f'{size}x{size}', seed=42, steps=4)
        for _ in range(2):
            post(endpoint, common)
        png = None
        for fmt in ('png', 'jpeg', 'webp'):
            started = time.perf_counter()
            result = post(endpoint, dict(common, output_format=fmt))
            request_seconds = time.perf_counter() - started
            raw = base64.b64decode(result['data'][0]['b64_json'], validate=True)
            metadata = result['bonsai'][0]
            assert metadata['sha256'] == hashlib.sha256(raw).hexdigest()
            assert metadata['output'] is None
            image = Image.open(BytesIO(raw))
            assert image.format.lower() == fmt and image.size == (size, size)
            if fmt == 'png':
                png = raw
                original = image.convert('RGBA')
            assert metadata['source_png_sha256'] == hashlib.sha256(png).hexdigest()
            if fmt == 'webp':
                assert image.convert('RGBA').tobytes() == original.tobytes()
            if fmt == 'jpeg':
                difference = ImageChops.difference(image.convert('RGB'), original.convert('RGB'))
                mse = sum(ImageStat.Stat(difference).sum2) / (size * size * 3)
                metadata['jpeg_psnr_db'] = 10 * math.log10(255**2 / mse) if mse else None
            (directory / f'{size}.{fmt}').write_bytes(raw)
            records.append(dict(size=size, format=fmt, request_seconds=request_seconds,
                                bytes=len(raw), metadata=metadata))
            reply = post(args.mcp_url, dict(jsonrpc='2.0', id=1, method='tools/call', params={
                'name': 'generate_image', 'arguments': dict(prompt=prompt, width=size, height=size,
                                                           seed=42, output_format=fmt)}), True)
            assert not reply['result'].get('isError'), reply
            block = next(x for x in reply['result']['content'] if x['type'] == 'image')
            assert block['mimeType'] == 'image/' + fmt
            assert base64.b64decode(block['data']) == raw
            if size == 512:
                url_result = post(endpoint, dict(common, output_format=fmt, response_format='url'))
                with urllib.request.urlopen(url_result['data'][0]['url'], timeout=30) as response:
                    assert response.headers['Content-Type'] == 'image/' + fmt
                    assert response.read() == raw
        print(f'{size}: PNG/JPEG/WebP REST, MCP and lossless identities passed', flush=True)
    (directory / 'report.json').write_text(json.dumps(dict(records=records, passed=True), indent=2)+'\n')


if __name__ == '__main__':
    main()
