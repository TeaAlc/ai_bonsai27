#!/usr/bin/env -S python3 -B
"""Warmed MCP timings and complex 512-square quality cases with bound evidence."""
import sys
sys.dont_write_bytecode = True
import base64
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time
import urllib.request

CASES_PATH = Path(__file__).with_name('image-cases.json')
CASES = json.loads(CASES_PATH.read_text())
PROMPTS = CASES['performance_prompts']
WARMUP_COUNT = 2
PROTOCOL = 2


def request_plan():
    """Warm each resolution before measuring it; quality uses the warm 512 path."""
    for size in (512, 1024):
        for index in range(WARMUP_COUNT):
            yield 'warmup', f'warmup-{size}-{index+1}', dict(
                prompt=PROMPTS[0], width=size, height=size, steps=4, seed=42)
        for index, prompt in enumerate(PROMPTS):
            yield 'measurement', f'{size}-{index+1}', dict(
                prompt=prompt, width=size, height=size, steps=4, seed=42+index)
        if size == 512:
            for case in CASES['quality_cases']:
                yield 'quality', 'quality-' + case['id'], dict(
                    prompt=case['prompt'], width=512, height=512, steps=4, seed=case['seed'])


def summarize(records):
    import statistics
    summary = {}
    for size in (512, 1024):
        measured = [r for r in records if r['arguments']['width'] == size and r['success']]
        if not measured:
            continue
        times = [r['request_seconds'] for r in measured]
        summary[str(size)] = {
            'completed': len(measured), 'request_seconds_median': statistics.median(times),
            'request_seconds_min': min(times), 'request_seconds_max': max(times),
            'cuda_peak_allocated_bytes': max(r['metadata']['cuda_peak_allocated_bytes'] for r in measured),
            'cuda_peak_reserved_bytes': max(r['metadata']['cuda_peak_reserved_bytes'] for r in measured),
            'sampled_device_peak_mib': max(r['sampled_device_peak_mib'] for r in measured
                                            if r['sampled_device_peak_mib'] is not None),
        }
    return summary


def rpc(url, method, params, identity):
    payload = {'jsonrpc':'2.0','id':identity,'method':method,'params':params}
    request = urllib.request.Request(url, data=json.dumps(payload).encode(),
        headers={'Content-Type':'application/json','Accept':'application/json, text/event-stream',
                 'MCP-Protocol-Version':'2025-11-25'})
    with urllib.request.urlopen(request, timeout=1200) as response:
        raw = response.read()
    return payload, raw, json.loads(raw)


def png_info(data):
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('Not a PNG')
    return {'width':int.from_bytes(data[16:20], 'big'), 'height':int.from_bytes(data[20:24], 'big'),
            'sha256':hashlib.sha256(data).hexdigest(), 'bytes':len(data)}


def main():
    if len(sys.argv) != 4:
        raise SystemExit('Usage: benchmark-image.py MCP_URL CONTAINER OUTPUT_DIRECTORY')
    url, container, destination = sys.argv[1:]
    root = Path(destination)
    root.mkdir(parents=True, exist_ok=False)
    inspect = subprocess.check_output(['podman','inspect',container])
    (root / 'container.json').write_bytes(inspect)
    info = json.loads(inspect)[0]
    image_id = info['Image']
    (root / 'image.json').write_bytes(subprocess.check_output(['podman','image','inspect',image_id]))
    (root / 'runtime-sha256.txt').write_bytes(subprocess.check_output(
        ['podman','exec',container,'bash','-c',
         'find /opt/bonsai/image -type f -print0 | sort -z | xargs -0 sha256sum']))
    (root / 'python-packages.txt').write_bytes(subprocess.check_output(
        ['podman','exec',container,'/opt/bonsai/image-env/bin/python','-B','-m','pip','freeze']))
    shutil.copytree('data/image',root / 'sources/data/image')
    (root / 'sources/tests').mkdir(parents=True)
    shutil.copy2(__file__,root / 'sources/tests/benchmark-image.py')
    shutil.copy2(CASES_PATH,root / 'sources/tests/image-cases.json')
    shutil.copy2(Path(__file__).with_name('run-image-benchmarks.sh'),root / 'sources/tests/run-image-benchmarks.sh')
    shutil.copy2(Path(__file__).with_name('run-image-optimizations.sh'),root / 'sources/tests/run-image-optimizations.sh')
    subprocess.run(['podman','cp',container+':/opt/bonsai/image',str(root / 'container-runtime')],check=True)
    _, status_raw, status = rpc(url, 'tools/call', {'name':'image_status','arguments':{}}, 'status')
    (root / 'status.json').write_bytes(status_raw)
    (root / 'tools.json').write_bytes(rpc(url,'tools/list',{},'tools')[1])
    samples = []
    stop = threading.Event()
    smi = '/usr/lib/wsl/lib/nvidia-smi' if Path('/usr/lib/wsl/lib/nvidia-smi').exists() else 'nvidia-smi'

    def sample():
        with (root / 'gpu.jsonl').open('w') as stream:
            while not stop.is_set():
                result = subprocess.run([smi,'--query-gpu=memory.used,memory.total,utilization.gpu,power.draw',
                                         '--format=csv,noheader,nounits'], capture_output=True, text=True, timeout=10)
                row = {'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
                       'monotonic':time.monotonic(), 'sample':result.stdout.strip(), 'exit':result.returncode}
                samples.append(row)
                stream.write(json.dumps(row)+'\n')
                stream.flush()
                stop.wait(0.2)
    monitor = threading.Thread(target=sample, daemon=True)
    monitor.start()
    records, warmups, quality_records = [], [], []
    sequence = 0
    try:
        for phase, name, args in request_plan():
            sequence += 1
            size = args['width']
            request_payload = {'jsonrpc':'2.0','id':name,'method':'tools/call',
                               'params':{'name':'generate_image','arguments':args}}
            (root / (name+'-request.json')).write_text(json.dumps(request_payload,indent=2)+'\n')
            begin = time.monotonic()
            record = {'name':name, 'phase':phase, 'sequence':sequence, 'arguments':args,
                      'utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
            try:
                payload, raw, reply = rpc(url,'tools/call',{'name':'generate_image','arguments':args},name)
                # Stop the request timer before writing/validating local evidence.
                end = time.monotonic()
                (root / (name+'-response.json')).write_bytes(raw)
                if reply.get('error') or reply.get('result',{}).get('isError'):
                    raise ValueError(str(reply)[:2000])
                content = reply['result']['content']
                images = [x for x in content if x['type']=='image']
                texts = [json.loads(x['text']) for x in content if x['type']=='text']
                if len(images)!=1 or len(texts)!=1:
                    raise ValueError('Expected exactly one MCP image and metadata block')
                png = base64.b64decode(images[0]['data'], validate=True)
                check = png_info(png)
                if check['width']!=size or check['height']!=size or check['sha256']!=texts[0]['sha256']:
                    raise ValueError('Image size/checksum mismatch')
                (root / (name+'.png')).write_bytes(png)
                record.update(success=True, metadata=texts[0], png=check)
            except Exception as error:
                end = time.monotonic()
                record.update(success=False,error=str(error))
            record['request_seconds'] = end-begin
            record['end_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
            relevant = [r for r in samples if begin<=r['monotonic']<=end and r['exit']==0]
            readings = [float(r['sample'].split(',')[0]) for r in relevant]
            record['sampled_device_peak_mib'] = max(readings) if readings else None
            record['sample_count'] = len(readings)
            target = warmups if phase == 'warmup' else quality_records if phase == 'quality' else records
            target.append(record)
            report = {'protocol':PROTOCOL, 'image_id':image_id,
                      'warmup_count_per_resolution':WARMUP_COUNT, 'warmups':warmups,
                      'records':records, 'quality_records':quality_records,
                      'summary':summarize(records), 'quality_review':'pending visual review',
                      'cases_sha256':hashlib.sha256(CASES_PATH.read_bytes()).hexdigest()}
            (root / 'report.json').write_text(json.dumps(report,indent=2)+'\n')
            print(phase, name, 'PASS' if record['success'] else 'FAIL', round(end-begin,2), flush=True)
            if not record['success']:
                # A failed warmup cannot authorize measured requests.
                return 1
    finally:
        stop.set()
        monitor.join(timeout=12)
        (root / 'server.log').write_bytes(subprocess.check_output(['podman','logs',container],stderr=subprocess.STDOUT))
        hashes = {str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}
        (root / 'checksums.json').write_text(json.dumps(hashes,indent=2)+'\n')
    return 0 if len(records)==6 and len(warmups)==4 and len(quality_records)==len(CASES['quality_cases']) else 1


if __name__=='__main__':
    raise SystemExit(main())
