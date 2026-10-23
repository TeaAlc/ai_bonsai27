#!/usr/bin/env -S python3 -B
"""Audit saved MCP benchmark evidence; this does not run a fresh generation."""
import sys
sys.dont_write_bytecode = True
import base64
import hashlib
import json
import math
import os
import statistics
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_warmups(report):
    """Reject claimed warm timings without successful preceding shape warmups."""
    if report.get('protocol', 1) != 2:
        return False
    count = report.get('warmup_count_per_resolution', 0)
    require(type(count) is int and count >= 2, 'At least two warmups per resolution are required')
    warmups = report.get('warmups', [])
    require(len(warmups) == 2 * count, 'Missing warmup records')
    require(len({r['name'] for r in warmups}) == len(warmups), 'Duplicate warmup records')
    all_records = warmups + report['records'] + report.get('quality_records', [])
    sequence = [r['sequence'] for r in all_records]
    require(sorted(sequence) == list(range(1, len(sequence)+1)), 'Invalid request ordering')
    for record in report['records'] + report.get('quality_records', []):
        size = record['arguments']['width']
        preceding = [r for r in warmups if r['arguments']['width'] == size
                     and r['success'] and r['phase'] == 'warmup' and r['sequence'] < record['sequence']]
        require(len(preceding) >= count, f'Measured request was not warmed: {record["name"]}')
        require(all(r['end_utc'] <= record['utc'] for r in preceding), 'Warmup ended after measured request began')
    return True


def audit(root, require_warm=False, require_quality=False):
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
    warmed = verify_warmups(report)
    require(not require_warm or warmed, 'Historical mixed cold/warm evidence is not a warmed benchmark')
    cases = None
    if warmed:
        require('sources/tests/image-cases.json' in covered, 'Unbound quality cases')
        cases_path = root/'sources/tests/image-cases.json'
        require(hashlib.sha256(cases_path.read_bytes()).hexdigest() == report['cases_sha256'], 'Wrong quality rubric')
        cases = json.loads(cases_path.read_text())
        require({r['name'] for r in report['quality_records']} ==
                {'quality-'+c['id'] for c in cases['quality_cases']}, 'Missing quality images')
    peaks_allocated, peaks_reserved = [], []
    all_records = records + report.get('warmups', []) + report.get('quality_records', [])
    for record in all_records:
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
        size=record['arguments']['width']
        if record in records:
            require(size == int(name.split('-')[0]), 'Measured resolution/name mismatch')
            if warmed:
                index = int(name.split('-')[1]) - 1
                require(record['phase'] == 'measurement', 'Wrong measured request phase')
                require(record['arguments']['prompt'] == cases['performance_prompts'][index]
                        and record['arguments']['seed'] == 42 + index, 'Measured prompt/seed mismatch')
        require(int.from_bytes(data[16:20],'big')==int.from_bytes(data[20:24],'big')==size, 'Wrong PNG dimensions')
        require(metadata['width']==metadata['height']==size and metadata['steps']==4, 'Wrong render settings')
        require(math.isfinite(record['request_seconds']) and record['request_seconds']>0, 'Invalid duration')
        require(record['sample_count']>0 and record['sampled_device_peak_mib']>0, 'Missing GPU telemetry')
        allocated=metadata['cuda_peak_allocated_bytes']
        reserved=metadata['cuda_peak_reserved_bytes']
        require(0<allocated<=reserved, 'Invalid CUDA peaks')
        budget=status.get('cuda_budget_mb',0)*1_000_000
        require(not budget or reserved<=budget, 'CUDA allocator exceeded its configured budget')
        if record in records:
            peaks_allocated.append(allocated)
            peaks_reserved.append(reserved)
    if warmed:
        for size in (512, 1024):
            measured = [r for r in records if r['arguments']['width'] == size]
            times = [r['request_seconds'] for r in measured]
            expected = {
                'completed':len(measured), 'request_seconds_median':statistics.median(times),
                'request_seconds_min':min(times), 'request_seconds_max':max(times),
                'cuda_peak_allocated_bytes':max(r['metadata']['cuda_peak_allocated_bytes'] for r in measured),
                'cuda_peak_reserved_bytes':max(r['metadata']['cuda_peak_reserved_bytes'] for r in measured),
                'sampled_device_peak_mib':max(r['sampled_device_peak_mib'] for r in measured),
            }
            require(report['summary'][str(size)] == expected, 'Warm timing/memory summary mismatch')
    quality_reviewed = False
    quality_score = None
    if warmed:
        for case, record in zip(cases['quality_cases'], report['quality_records']):
            require(record['name'] == 'quality-'+case['id'], 'Quality case order mismatch')
            require(record['phase'] == 'quality' and record['arguments']['width'] == 512, 'Quality must use warmed 512 images')
            require(record['arguments']['prompt'] == case['prompt'] and record['arguments']['seed'] == case['seed'], 'Quality prompt/seed mismatch')
        if (root/'quality-review.json').exists():
            require('quality-review.json' in covered, 'Unbound visual quality review')
            review_path = root/'quality-review.json'
            review = json.loads(review_path.read_text())
            pointer = report.get('quality_review', {})
            require(isinstance(pointer, dict) and pointer.get('path') == 'quality-review.json', 'Missing quality review binding')
            require(pointer['sha256'] == hashlib.sha256(review_path.read_bytes()).hexdigest(), 'Visual review pointer mismatch')
            require(review['rubric_sha256'] == report['cases_sha256'], 'Visual review rubric mismatch')
            require(review['method'] == 'manual_visual_checklist', 'Unknown quality assessment method')
            require(len(review['cases']) == len(cases['quality_cases']), 'Incomplete visual review')
            passed = total = unclear = 0
            for expected, rendered, assessed in zip(cases['quality_cases'], report['quality_records'], review['cases']):
                require(assessed['id'] == expected['id'] and assessed['png_sha256'] == rendered['png']['sha256'], 'Review/image mismatch')
                require([c['criterion'] for c in assessed['checks']] == expected['criteria'], 'Visual rubric changed')
                for check in assessed['checks']:
                    require(check['verdict'] in ('pass', 'fail', 'unclear') and bool(check['observation'].strip()), 'Missing visual observations')
                    passed += check['verdict'] == 'pass'
                    unclear += check['verdict'] == 'unclear'
                    total += 1
            require(review['passed'] == passed and review['possible'] == total and review['unclear'] == unclear, 'Quality score mismatch')
            require(all(pointer[key] == review[key] for key in ('passed','possible','unclear')), 'Review/report score mismatch')
            quality_score = {'passed': passed, 'possible': total, 'unclear': unclear}
            quality_reviewed = True
    require(not require_quality or quality_reviewed, 'A bound visual quality review is required')
    return {'directory':str(root),'audit_pass':True,'completed_images':6,
            'image_id':report['image_id'],'profile':status['profile'],'encoder':status['encoder'],
            'warmed':warmed,'quality_reviewed':quality_reviewed,'quality_score':quality_score,
            'peak_allocated_bytes':max(peaks_allocated),'peak_reserved_bytes':max(peaks_reserved),
            'within_4gb_allocator':max(peaks_reserved)<=4_000_000_000,
            'startup_peak_reserved_bytes':status['startup']['cuda_peak_reserved_bytes'],
            'peak_scope':'measured requests only; startup and warmups excluded',
            'note':'Saved evidence audit only; whole-device/physical 4 GB and semantic image quality are separate checks.'}


if __name__=='__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--require-warm', action='store_true')
    parser.add_argument('--require-quality', action='store_true')
    parser.add_argument('directories', nargs='+')
    arguments = parser.parse_args()
    for directory in arguments.directories:
        print(json.dumps(audit(Path(directory), arguments.require_warm, arguments.require_quality)))
