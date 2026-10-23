#!/usr/bin/env -S python3 -B
"""Live LLM JSON/SSE plus image generation on one public API and CUDA device."""
import sys
sys.dont_write_bytecode = True
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import time
import hashlib
import json
from pathlib import Path
import urllib.request
from openai import OpenAI


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', required=True)
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--context', type=int, required=True)
    args = parser.parse_args()
    directory = Path(args.output_dir); directory.mkdir(parents=True, exist_ok=True)
    client = OpenAI(base_url=args.base_url.rstrip('/')+'/v1', api_key='local-unused', timeout=300, max_retries=0)
    models = [x.id for x in client.models.list().data]
    assert 'bonsai2-27b' in models and 'bonsai-image-4b' in models
    with urllib.request.urlopen(args.base_url+'/props', timeout=10) as response:
        props = json.load(response)
    assert props['default_generation_settings']['n_ctx']==args.context
    before = client.chat.completions.create(model='bonsai2-27b',
        messages=[dict(role='user', content='What is 2 + 2? Answer with just the number.')],
        max_tokens=256, temperature=0, extra_body={'chat_template_kwargs':{'enable_thinking':False}})
    assert '4' in before.choices[0].message.content and before.choices[0].finish_reason=='stop'
    records = []
    for size in ('512x512','1024x1024'):
        result = client.images.generate(model='bonsai-image-4b', prompt='A red fox in a snowy forest',
            size=size, extra_body={'seed':42})
        png = base64.b64decode(result.data[0].b64_json)
        record = result.model_extra['bonsai'][0]
        assert hashlib.sha256(png).hexdigest()==record['sha256']
        assert record['cuda_peak_reserved_bytes']<=3_500_000_000
        (directory/(size+'.png')).write_bytes(png)
        records.append(record)
    chunks, contents = [], []
    with client.chat.completions.create(model='bonsai2-27b',
        messages=[dict(role='user', content='What is 3 + 4? Answer with just the number.')],
        max_tokens=256, temperature=0, stream=True,
        extra_body={'chat_template_kwargs':{'enable_thinking':False}}) as stream:
        for chunk in stream:
            chunks.append(chunk.model_dump())
            if chunk.choices and chunk.choices[0].delta.content:
                contents.append(chunk.choices[0].delta.content)
    assert '7' in ''.join(contents) and len(chunks)>=2
    with ThreadPoolExecutor(max_workers=1) as pool:
        image_future = pool.submit(client.images.generate, model='bonsai-image-4b',
            prompt='A blue ceramic owl', size='1024x1024', extra_body={'seed':77})
        time.sleep(.25)
        concurrent_chat = client.chat.completions.create(model='bonsai2-27b',
            messages=[dict(role='user', content='What is 2 + 2? Answer with just the number.')],
            max_tokens=256, temperature=0,
            extra_body={'chat_template_kwargs':{'enable_thinking':False}})
        assert '4' in concurrent_chat.choices[0].message.content
        image_still_running = not image_future.done()
        concurrent_image = image_future.result()
        image_record = concurrent_image.model_extra['bonsai'][0]
        assert image_record['success'] and image_record['cuda_peak_reserved_bytes']<=3_500_000_000
        (directory/'concurrent-1024.png').write_bytes(base64.b64decode(concurrent_image.data[0].b64_json))
    report = dict(passed=True, context=args.context, models=models,
                  concurrent_chat=concurrent_chat.model_dump(), concurrent_image=image_record,
                  llm_replied_before_image_finished=image_still_running,
                  before=before.model_dump(), image_records=records, after_sse_chunks=chunks,
                  source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (directory/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({'passed':True, 'context':args.context, 'sizes':['512x512','1024x1024'],
                      'stream_chunks':len(chunks), 'output_dir':str(directory)}, indent=2))


if __name__=='__main__':
    main()
