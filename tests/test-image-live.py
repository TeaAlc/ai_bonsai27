#!/usr/bin/env -S python3 -B
"""Live OpenAI SDK / MCP compatibility checks against an already warmed service."""
import sys
sys.dont_write_bytecode = True
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import time
import urllib.request
from openai import BadRequestError, OpenAI


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--mcp-url', required=True)
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--reference-report', required=True)
    args = parser.parse_args()
    directory = Path(args.output_dir); directory.mkdir(parents=True, exist_ok=True)
    client = OpenAI(base_url=args.base_url.rstrip('/') + '/v1', api_key='local-unused', timeout=180, max_retries=0)
    checks = []

    def mcp(name, arguments=None):
        body = dict(jsonrpc='2.0', id=1, method='tools/call', params=dict(name=name, arguments=arguments or {}))
        request = urllib.request.Request(args.mcp_url, data=json.dumps(body).encode(),
            headers={'Content-Type':'application/json','Accept':'application/json, text/event-stream'})
        with urllib.request.urlopen(request, timeout=180) as response:
            result = json.loads(response.read())
        assert not result.get('error') and not result['result'].get('isError'), result
        return result

    report = json.loads(Path(args.reference_report).read_text())
    reference = report['records'][0]
    prompt = reference['arguments']['prompt']
    models = client.models.list()
    assert 'bonsai-image-4b' in [item.id for item in models.data]
    sdk = client.images.generate(model='gpt-image-1', prompt=prompt, size='512x512',
        quality='high', output_format='jpeg', extra_body={'seed':42, 'steps':4})
    png = base64.b64decode(sdk.data[0].b64_json)
    assert hashlib.sha256(png).hexdigest() == reference['images'][0]['sha256']
    (directory/'sdk.png').write_bytes(png)
    assert sdk.model_extra['bonsai'][0]['output'] is None
    checks.append('OpenAI SDK generates identical PNG; unsupported output/quality fields ignored; response-only default')
    reply = mcp('generate_image', dict(prompt=prompt, width=512, height=512, seed=42))
    (directory/'mcp-response.json').write_text(json.dumps(reply, indent=2)+'\n')
    image = next(item for item in reply['result']['content'] if item['type']=='image')
    assert base64.b64decode(image['data']) == png
    checks.append('MCP and REST return byte-identical pixels through one REST runtime')
    url_response = client.images.generate(model='bonsai-image-4b', prompt='A blue ceramic owl',
        size='256x256', n=2, response_format='url', extra_body={'seed':123})
    for index, item in enumerate(url_response.data):
        assert item.url.startswith(args.base_url.rstrip('/')+'/v1/images/')
        with urllib.request.urlopen(item.url, timeout=10) as response:
            data = response.read()
            assert response.headers['Content-Type']=='image/png'
        assert hashlib.sha256(data).hexdigest() == url_response.model_extra['bonsai'][index]['sha256']
        (directory/f'url-{index}.png').write_bytes(data)
    checks.append('Two-image URL response resolves on the public API with matching SHA256')
    try:
        client.images.generate(model='gpt-image-1', prompt='invalid count', n=0)
        raise AssertionError('Invalid image count was accepted')
    except BadRequestError as error:
        assert error.status_code==400 and error.body['param']=='n'
    checks.append('SDK receives OpenAI-style 400 with parameter identification')

    def rest_image(seed):
        result = client.images.generate(model='bonsai-image-4b', prompt='A blue ceramic owl',
            size='256x256', extra_body={'seed':seed})
        return result.model_extra['bonsai'][0]

    def mcp_image(seed):
        result = mcp('generate_image', dict(prompt='A blue ceramic owl', width=256, height=256, seed=seed))
        return json.loads(next(x['text'] for x in result['result']['content'] if x['type']=='text'))

    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(rest_image, 77), pool.submit(mcp_image, 77),
                pool.submit(rest_image, 78), pool.submit(mcp_image, 78)]
        records = [job.result() for job in jobs]
    assert records[0]['sha256']==records[1]['sha256'] and records[2]['sha256']==records[3]['sha256']
    assert all(record['success'] and record['cuda_peak_reserved_bytes']<=3_500_000_000 for record in records)
    assert len({record['cuda_allocated_bytes'] for record in records})==1
    checks.append('Four concurrent mixed REST/MCP calls succeed with stable post-request allocation and matching paired outputs')
    # A finite sequence checks recovery/reuse, not long-duration stability.
    stress = [rest_image(200+index) for index in range(10)]
    assert all(record['success'] and record['cuda_peak_reserved_bytes']<=3_500_000_000 for record in stress)
    assert len({record['cuda_allocated_bytes'] for record in stress})==1
    checks.append('Ten sequential reuse requests succeed without growing retained CUDA allocation')
    output = dict(checks=checks, image_count=18, stress=stress, concurrent=records,
                  sdk_version=__import__('openai').__version__, base_url=args.base_url,
                  script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), passed=True)
    (directory/'report.json').write_text(json.dumps(output, indent=2)+'\n')
    print(json.dumps(dict(passed=True, checks=checks, directory=str(directory)), indent=2))


if __name__=='__main__':
    main()
