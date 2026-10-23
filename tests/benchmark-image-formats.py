#!/usr/bin/env -S python3 -B
"""Identified rectangular-image screening with per-shape warmups and fixed QA."""
import sys
sys.dont_write_bytecode = True
import argparse
import base64
import datetime
import hashlib
import json
from pathlib import Path
import shutil
import statistics
import subprocess
import threading
import time
import urllib.error
import urllib.request

PROJECT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, data):
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(data, indent=2) + '\n')
    temporary.replace(path)


def request(base, path, body=None):
    raw = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(base + path, data=raw, headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req, timeout=600) as response:
        return response.read()


def build_jobs(plan, cases):
    offsets = plan['protocol'].get('quality_seed_offsets', [0])
    if (not offsets or any(type(n) is not int or not 0 <= n < 2**32 for n in offsets)
            or len(set(offsets)) != len(offsets)):
        raise ValueError('Quality seed offsets must be distinct uint32 integers')
    jobs = [('warmup', f'warmup-{n+1}', cases['performance_prompts'][0], 42) for n in range(2)]
    jobs += [('measurement', f'timing-{n+1}', prompt, 42+n)
             for n, prompt in enumerate(cases['performance_prompts'])]
    for offset in offsets:
        for case in cases['quality_cases']:
            seed = (case['seed'] + offset) % 2**32
            name = 'quality-' + case['id'] + (f'-seed-{seed}' if offset else '')
            jobs.append(('quality', name, case['prompt'], seed))
    if plan['protocol']['quality_per_shape'] != len(offsets) * len(cases['quality_cases']):
        raise ValueError('Declared quality count does not match the seed schedule')
    return jobs


def run(args):
    plan_path = args.plan.resolve() if args.plan else PROJECT/'data/research/image/format-plan-20261023.json'
    cases_path = PROJECT/'tests/image-cases.json'
    plan, cases = json.loads(plan_path.read_text()), json.loads(cases_path.read_text())
    jobs = build_jobs(plan, cases)
    root = args.output_dir.resolve()
    root.mkdir(parents=True, exist_ok=False)
    shutil.copy2(Path(__file__), root/'benchmark-image-formats.py')
    shutil.copy2(plan_path, root/'format-plan.json')
    shutil.copy2(cases_path, root/'image-cases.json')
    image = json.loads(subprocess.check_output(['podman','inspect',args.container]))[0]
    environment = dict(x.split('=',1) for x in image['Config']['Env'])
    if environment.get('BONSAI_IMAGE_LLM_ENABLED') != '0':
        raise ValueError('Format screening requires an image-only container')
    write(root/'container.json', [image])
    write(root/'image.json', json.loads(subprocess.check_output(['podman','image','inspect',image['Image']])))
    subprocess.run(['podman','cp',args.container+':/opt/bonsai/image',str(root/'runtime')],check=True,
                   stdout=subprocess.DEVNULL)
    raw = request(args.base_url, '/v1/images/status')
    (root/'status.json').write_bytes(raw)
    status = json.loads(raw)
    for name,value in plan['settings'].items():
        if status[name] != value:
            raise ValueError(f'Unexpected runtime setting {name}: {status[name]}')
    report = dict(schema=1,protocol='format-screen-v1',started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        image_id=image['Image'],container_id=image['Id'],container_name=args.container,base_url=args.base_url,
        status=status,plan_sha256=sha(plan_path),cases_sha256=sha(cases_path),client_sha256=sha(Path(__file__)),
        formats=[],success=False,quality_review='pending visual inspection')
    stop = threading.Event()
    samples = []
    smi = '/usr/lib/wsl/lib/nvidia-smi' if Path('/usr/lib/wsl/lib/nvidia-smi').exists() else shutil.which('nvidia-smi')

    def monitor():
        with (root/'gpu.jsonl').open('w') as stream:
            while not stop.is_set():
                now = time.monotonic()
                result = subprocess.run([smi,'--query-gpu=memory.used,memory.total,utilization.gpu',
                                         '--format=csv,noheader,nounits'], capture_output=True,text=True,timeout=10)
                row = dict(monotonic=now,utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                           exit=result.returncode,reading=result.stdout.strip())
                samples.append(row);stream.write(json.dumps(row)+'\n');stream.flush()
                stop.wait(.5)

    if not smi:
        raise ValueError('NVIDIA telemetry tool is required')
    thread = threading.Thread(target=monitor,daemon=True);thread.start()
    sequence = 0
    try:
        for item in plan['formats']:
            folder=root/item['size'];folder.mkdir()
            records=[]
            for phase,name,prompt,seed in jobs:
                sequence+=1
                body=dict(model='bonsai-image-4b',prompt=prompt,size=item['size'],steps=4,seed=seed)
                write(folder/(name+'-request.json'),body)
                record=dict(name=name,phase=phase,sequence=sequence,arguments=body,
                            utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),success=False)
                begin=time.monotonic()
                try:
                    raw=request(args.base_url,'/v1/images/generations',body)
                    reply=json.loads(raw)
                    end=time.monotonic()  # Exclude local evidence writes and PNG checks.
                    (folder/(name+'-response.json')).write_bytes(raw)
                    if len(reply['data'])!=1 or len(reply['bonsai'])!=1:
                        raise ValueError('Expected exactly one image and metadata record')
                    png=base64.b64decode(reply['data'][0]['b64_json'],validate=True)
                    digest=hashlib.sha256(png).hexdigest();metadata=reply['bonsai'][0]
                    if (png[:8]!=b'\x89PNG\r\n\x1a\n' or int.from_bytes(png[16:20],'big')!=item['width']
                            or int.from_bytes(png[20:24],'big')!=item['height'] or digest!=metadata['sha256']):
                        raise ValueError('PNG dimensions/checksum mismatch')
                    if metadata['status']!=status or not metadata['success'] or metadata['output'] is not None:
                        raise ValueError('Runtime changed, generation failed or service persisted unexpectedly')
                    if not 0 < metadata['cuda_peak_allocated_bytes'] <= metadata['cuda_peak_reserved_bytes'] <= 3_500_000_000:
                        raise ValueError('CUDA memory exceeds the configured budget')
                    (folder/(name+'.png')).write_bytes(png)
                    record.update(success=True,metadata=metadata,png_sha256=digest,png_bytes=len(png))
                except Exception as exc:
                    end=time.monotonic()
                    record.update(error=str(exc))
                    if isinstance(exc,urllib.error.HTTPError):
                        (folder/(name+'-error.json')).write_bytes(exc.read())
                record.update(request_seconds=end-begin,end_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
                readings=[float(row['reading'].split(',')[0]) for row in samples
                          if row['exit']==0 and begin<=row['monotonic']<=end]
                record['sampled_device_peak_mib']=max(readings,default=None)
                records.append(record)
                write(folder/'records.json',records)
                print(item['size'],phase,name,'PASS' if record['success'] else 'FAIL',
                      round(record['request_seconds'],3),flush=True)
                if not record['success']:
                    break
            measured=[r for r in records if r['phase']=='measurement' and r['success']]
            summary=dict(item,records=records,completed=len(records)==len(jobs) and all(r['success'] for r in records))
            if measured:
                summary['summary']=dict(request_seconds_median=statistics.median(r['request_seconds'] for r in measured),
                    request_seconds_min=min(r['request_seconds'] for r in measured),
                    request_seconds_max=max(r['request_seconds'] for r in measured),
                    **{key:max(r['metadata'][key] for r in records if r['success']) for key in
                       ('cuda_peak_allocated_bytes','cuda_peak_reserved_bytes','process_peak_rss_bytes','process_rss_bytes')})
            report['formats'].append(summary)
            write(root/'report.json',report)
            # Rebind container identity after every shape; never inherit evidence
            # across a replaced service while keeping the same public port.
            current=json.loads(subprocess.check_output(['podman','inspect',args.container]))[0]
            if current['Id']!=image['Id'] or current['Image']!=image['Image']:
                raise ValueError('Container identity changed during screening')
        report['success']=len(report['formats'])==len(plan['formats']) and all(r['completed'] for r in report['formats'])
    finally:
        stop.set();thread.join(timeout=12)
        (root/'server.log').write_bytes(subprocess.check_output(['podman','logs',args.container],stderr=subprocess.STDOUT))
        report['ended_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
        write(root/'report.json',report)
        write(root/'checksums.json',{str(p.relative_to(root)):sha(p) for p in sorted(root.rglob('*'))
              if p.is_file() and p.name!='checksums.json'})
    if not report['success']:
        raise SystemExit('One or more formats failed; incomplete formats are not completed measurements')
    print(f"Completed all {len(plan['formats'])} shapes / {len(plan['formats'])*len(jobs)} images:",root,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',type=Path,help='Optional fixed format plan; defaults to the original 25-shape screen')
    parser.add_argument('--base-url',default='http://127.0.0.1:8080')
    parser.add_argument('--container',default='bonsai-image-ready-20261023')
    parser.add_argument('--output-dir',type=Path,required=True)
    run(parser.parse_args())
