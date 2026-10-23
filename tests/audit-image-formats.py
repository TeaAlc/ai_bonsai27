#!/usr/bin/env -S python3 -B
"""Audit identified per-shape image evidence and optional bound visual reviews."""
import sys
sys.dont_write_bytecode = True
import argparse
import base64
import hashlib
import json
from pathlib import Path
import statistics


def require(condition,message):
    if not condition:raise ValueError(message)


def warm_shape(shape):
    records=shape['records']
    warmups=[r for r in records if r['phase']=='warmup']
    require(len(warmups)==2 and all(r['success'] for r in warmups),'Two successful shape warmups are required')
    require(len({r['sequence'] for r in records})==len(records),'Duplicate sequence')
    for r in records:
        require(r['arguments']['size']==shape['size'],'Wrong warmup/measurement shape')
        if r['phase']!='warmup':
            require(all(w['sequence']<r['sequence'] and w['end_utc']<=r['utc'] for w in warmups),
                    'Measurement precedes completed shape warmups')


def audit(root,quality=False):
    checksums=json.loads((root/'checksums.json').read_text())
    for name,expected in checksums.items():
        path=Path(name)
        require(not path.is_absolute() and '..' not in path.parts,'Unsafe evidence path')
        require(hashlib.sha256((root/path).read_bytes()).hexdigest()==expected,'Checksum mismatch: '+name)
    report=json.loads((root/'report.json').read_text())
    plan=json.loads((root/'format-plan.json').read_text())
    cases=json.loads((root/'image-cases.json').read_text())
    status=json.loads((root/'status.json').read_text())
    require(report['success'],'Incomplete run')
    require(report['status']==status,'Status changed')
    for filename,key in (('format-plan.json','plan_sha256'),('image-cases.json','cases_sha256'),
                         ('benchmark-image-formats.py','client_sha256')):
        require(hashlib.sha256((root/filename).read_bytes()).hexdigest()==report[key],'Input hash mismatch')
    for name in ('report.json','format-plan.json','image-cases.json','container.json','image.json','server.log',
                 'gpu.jsonl','status.json','benchmark-image-formats.py','runtime/runtime.py','runtime/api.py'):
        require(name in checksums,'Unbound required evidence: '+name)
    container=json.loads((root/'container.json').read_text())[0]
    image=json.loads((root/'image.json').read_text())[0]
    normal=lambda s:s.removeprefix('sha256:')
    require(normal(container['Image'])==normal(report['image_id'])==normal(image['Id']),'Image mismatch')
    require(container['Id']==report['container_id'],'Container mismatch')
    require([s['size'] for s in report['formats']]==[s['size'] for s in plan['formats']],'Shape coverage/order mismatch')
    sequence=[]
    offsets=plan['protocol'].get('quality_seed_offsets',[0])
    require(bool(offsets) and len(set(offsets))==len(offsets)
            and all(type(n) is int and 0<=n<2**32 for n in offsets),'Invalid quality seed offsets')
    require(plan['protocol']['quality_per_shape']==len(offsets)*len(cases['quality_cases']),
            'Declared quality count mismatch')
    quality_jobs=[]
    for offset in offsets:
        for case in cases['quality_cases']:
            seed=(case['seed']+offset)%2**32
            name='quality-'+case['id']+(f'-seed-{seed}' if offset else '')
            quality_jobs.append((case,seed,name))
    count=5+len(quality_jobs)
    for shape,expected in zip(report['formats'],plan['formats']):
        for key in ('width','height','role','aspect'):require(shape[key]==expected[key],'Shape definition mismatch')
        require(shape['completed'] and len(shape['records'])==count,'Incomplete shape')
        warm_shape(shape)
        records=shape['records']
        jobs=[('warmup',f'warmup-{n+1}',cases['performance_prompts'][0],42) for n in range(2)]
        jobs += [('measurement',f'timing-{n+1}',p,42+n) for n,p in enumerate(cases['performance_prompts'])]
        jobs += [('quality',name,case['prompt'],seed) for case,seed,name in quality_jobs]
        for r,(phase,name,prompt,seed) in zip(records,jobs):
            require(r['success'] and r['phase']==phase and r['name']==name,'Wrong request phase/order')
            sequence.append(r['sequence'])
            prefix=shape['size']+'/'+name
            for suffix in ('-request.json','-response.json','.png'):require(prefix+suffix in checksums,'Unbound render')
            request=json.loads((root/(prefix+'-request.json')).read_text())
            require(request==r['arguments'] and request['prompt']==prompt and request['seed']==seed
                    and request['steps']==4,'Request mismatch')
            reply=json.loads((root/(prefix+'-response.json')).read_text())
            require(reply['bonsai']==[r['metadata']] and len(reply['data'])==1,'Raw metadata mismatch')
            png=(root/(prefix+'.png')).read_bytes()
            require(base64.b64decode(reply['data'][0]['b64_json'],validate=True)==png,'Raw PNG mismatch')
            require(hashlib.sha256(png).hexdigest()==r['png_sha256']==r['metadata']['sha256'],'PNG checksum mismatch')
            require(png[:8]==b'\x89PNG\r\n\x1a\n' and int.from_bytes(png[16:20],'big')==shape['width']
                    and int.from_bytes(png[20:24],'big')==shape['height'],'Wrong dimensions')
            m=r['metadata']
            require(m['status']==status and m['width']==shape['width'] and m['height']==shape['height']
                    and m['steps']==4 and m['seed']==seed and m['success'],'Metadata setting mismatch')
            require(0<m['cuda_peak_allocated_bytes']<=m['cuda_peak_reserved_bytes']<=3_500_000_000,'CUDA budget exceeded')
        timed=[r for r in records if r['phase']=='measurement']
        times=[r['request_seconds'] for r in timed]
        for key,val in dict(request_seconds_median=statistics.median(times),request_seconds_min=min(times),
                            request_seconds_max=max(times)).items():
            require(abs(shape['summary'][key]-val)<1e-9,'Timing summary mismatch')
        for key in ('cuda_peak_allocated_bytes','cuda_peak_reserved_bytes','process_peak_rss_bytes','process_rss_bytes'):
            require(shape['summary'][key]==max(r['metadata'][key] for r in records),'Memory summary mismatch')
    require(sequence==list(range(1,len(plan['formats'])*count+1)),'Incomplete global sequence')
    if quality:
        require('quality-review.json' in checksums,'Unbound quality review')
        review=json.loads((root/'quality-review.json').read_text())
        require(review['cases_sha256']==report['cases_sha256'],'Quality rubric mismatch')
        require([s['size'] for s in review['formats']]==[s['size'] for s in plan['formats']],'Incomplete visual review')
        for shape,visual in zip(report['formats'],review['formats']):
            total=0
            for (case,seed,name),check in zip(quality_jobs,visual['cases']):
                r=next(r for r in shape['records'] if r['name']==name)
                require(check['id']==case['id'] and check.get('seed',case['seed'])==seed
                        and check['png_sha256']==r['png_sha256'],'Quality image mismatch')
                require(len(check['verdicts'])==10 and all(v in ('pass','fail','unclear') for v in check['verdicts'])
                        and bool(check['observations']),'Incomplete visual observations')
                total+=check['verdicts'].count('pass')
            require(len(visual['cases'])==len(quality_jobs) and visual['passed']==total
                    and visual['possible']==len(quality_jobs)*10,'Quality score mismatch')
    return dict(audit_pass=True,formats=len(plan['formats']),
                new_formats=sum(s['role']=='new' for s in plan['formats']),images=len(sequence),
                quality_reviewed=quality,image_id=report['image_id'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('directory',type=Path)
    p.add_argument('--require-quality',action='store_true');a=p.parse_args()
    print(json.dumps(audit(a.directory,a.require_quality)))
