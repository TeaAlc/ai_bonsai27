#!/usr/bin/env -S python3 -B
"""Audit saved MCP benchmark evidence; this does not run a fresh generation."""
import sys
sys.dont_write_bytecode = True
import base64
import hashlib
import json
import math
import os
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def audit(root):
    hashes = json.loads((root/'checksums.json').read_text())
    prefix = Path(os.path.commonpath(list(hashes)))
    covered = set()
    for name, expected in hashes.items():
        relative = Path(name).relative_to(prefix)
        require('..' not in relative.parts, 'Unsafe evidence path')
        file = root/relative
        require(hashlib.sha256(file.read_bytes()).hexdigest()==expected, f'Checksum mismatch: {relative}')
        covered.add(str(relative))
    for name in ('report.json','container.json','image.json','status.json','server.log','gpu.jsonl','runtime-sha256.txt','container-runtime/models.json'):
        require(name in covered, f'Unbound required evidence: {name}')
    report=json.loads((root/'report.json').read_text())
    container=json.loads((root/'container.json').read_text())[0]
    image=json.loads((root/'image.json').read_text())[0]
    normalize=lambda value:value.removeprefix('sha256:')
    require(normalize(container['Image'])==normalize(report['image_id'])==normalize(image['Id']), 'Image identity mismatch')
    status_reply=json.loads((root/'status.json').read_text())['result']
    require(not status_reply.get('isError'), 'Failed status request')
    status=json.loads(status_reply['content'][0]['text'])
    require(status['model']=='prism-ml/bonsai-image-ternary-4B-gemlite-2bit', 'Wrong image model')
    manifest_hash=hashlib.sha256((root/'container-runtime/models.json').read_bytes()).hexdigest()
    require(status['model_manifest_sha256']==manifest_hash, 'Model pin manifest mismatch')
    records=report['records']
    require(len(records)==6, 'Expected six completed samples')
    require({r['name'] for r in records}=={f'{size}-{index}' for size in (512,1024) for index in (1,2,3)}, 'Wrong sample identities')
    peaks_allocated=[status['startup']['cuda_peak_allocated_bytes']]
    peaks_reserved=[status['startup']['cuda_peak_reserved_bytes']]
    for record in records:
        name=record['name']
        require(record['success'] is True, f'Failed sample: {name}')
        for suffix in ('-request.json','-response.json','.png'):
            require(name+suffix in covered, f'Unbound sample evidence: {name+suffix}')
        request=json.loads((root/(name+'-request.json')).read_text())
        require(request['method']=='tools/call' and request['params']['name']=='generate_image', 'Wrong MCP tool')
        require(request['params']['arguments']==record['arguments'], 'Request/report mismatch')
        reply=json.loads((root/(name+'-response.json')).read_text())['result']
        require(not reply.get('isError'), 'MCP tool returned an error')
        images=[c for c in reply['content'] if c['type']=='image']
        texts=[c for c in reply['content'] if c['type']=='text']
        require(len(images)==len(texts)==1, 'Missing image or metadata')
        metadata=json.loads(texts[0]['text'])
        require(metadata==record['metadata'], 'Raw/summary metadata mismatch')
        require(metadata['status']==status, 'Configuration changed within the series')
        data=base64.b64decode(images[0]['data'],validate=True)
        require(images[0]['mimeType']=='image/png' and data[:8]==b'\x89PNG\r\n\x1a\n', 'Not a PNG image')
        require(data==(root/(name+'.png')).read_bytes(), 'Raw/saved PNG mismatch')
        require(hashlib.sha256(data).hexdigest()==metadata['sha256']==record['png']['sha256'], 'PNG identity mismatch')
        size=int(name.split('-')[0])
        require(int.from_bytes(data[16:20],'big')==int.from_bytes(data[20:24],'big')==size, 'Wrong PNG dimensions')
        require(metadata['width']==metadata['height']==size and metadata['steps']==4, 'Wrong render settings')
        require(math.isfinite(record['request_seconds']) and record['request_seconds']>0, 'Invalid duration')
        require(record['sample_count']>0 and record['sampled_device_peak_mib']>0, 'Missing GPU telemetry')
        allocated=metadata['cuda_peak_allocated_bytes']
        reserved=metadata['cuda_peak_reserved_bytes']
        require(0<allocated<=reserved, 'Invalid CUDA peaks')
        budget=status.get('cuda_budget_mb',0)*1_000_000
        require(not budget or reserved<=budget, 'CUDA allocator exceeded its configured budget')
        peaks_allocated.append(allocated)
        peaks_reserved.append(reserved)
    return {'directory':str(root),'audit_pass':True,'completed_images':6,
            'image_id':report['image_id'],'profile':status['profile'],'encoder':status['encoder'],
            'peak_allocated_bytes':max(peaks_allocated),'peak_reserved_bytes':max(peaks_reserved),
            'within_4gb_allocator':max(peaks_reserved)<=4_000_000_000,
            'note':'Saved evidence audit only; whole-device/physical 4 GB and semantic image quality are separate checks.'}


if __name__=='__main__':
    if len(sys.argv)<2:
        raise SystemExit('Usage: audit-image.py RUN_DIRECTORY [...]')
    for directory in sys.argv[1:]:
        print(json.dumps(audit(Path(directory))))
