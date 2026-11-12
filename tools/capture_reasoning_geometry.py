#!/usr/bin/env -S python3 -B
"""Bounded teacher-trace geometry capture; restores the sole original GPU owner."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
import shutil
import subprocess
import time
from pathlib import Path
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
OWNER='bonsai-reasoning-controls-dev'
CAPTURE='bonsai-independent-geometry-capture'


def execute(arguments,timeout=30):
    result=subprocess.run(arguments,capture_output=True,timeout=timeout)
    if result.returncode:
        raise RuntimeError(f'{arguments[0]} exited {result.returncode}: '+result.stderr.decode(errors='replace')[-2000:])
    return result.stdout


def get(route):
    with urllib.request.urlopen('http://127.0.0.1:8090'+route,timeout=10) as response:
        return json.load(response)


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--helper',type=Path,default=Path('/tmp/bonsai27/extract-reasoning-geometry'))
    parser.add_argument('--prepared',type=Path,required=True)
    args=parser.parse_args()
    if not Path('/dev/dxg').exists():raise RuntimeError('This experiment launcher requires WSL2 /dev/dxg')
    slots=get('/slots')
    if not isinstance(slots,list) or not slots or any(slot.get('is_processing') is not False for slot in slots):
        raise RuntimeError('Owned server must have nonempty idle slots')
    existing=subprocess.run(['podman','container','exists',CAPTURE],capture_output=True)
    if existing.returncode != 1:
        raise RuntimeError('Capture owner already exists or container engine query failed')
    owner=json.loads(execute(['podman','inspect',OWNER]))[0]
    image=owner['Image'].removeprefix('sha256:')
    expected='0cdcf389527b92782825c555ca45ce2e04a4e3e447c23c23c832d8a48c23013a'
    if image!=expected:raise RuntimeError('Research image identity changed; re-review required')
    output=args.output.resolve();output.mkdir(parents=True,exist_ok=False)
    inputs=args.prepared.resolve()
    preparation=json.loads((inputs/'preparation.json').read_text())
    if not preparation['passed']:raise ValueError('Prepared geometry contract failed')
    for name,digest in preparation['sha256'].items():
        if sha(inputs/name)!=digest:raise ValueError('Prepared geometry input changed')
    names=['prefixes.jsonl','endpoint-metadata.json','cases.json','preparation.json','template-evidence.json']
    for name in names:shutil.copyfile(inputs/name,output/name)
    shutil.copyfile(args.helper,output/'extractor')
    (output/'extractor').chmod(0o755)
    shutil.copyfile(ROOT/'tools/extract-reasoning-geometry.cpp',output/'extractor.cpp')
    metadata={'owner_container_id':owner['Id'],'image_id':image,'initial_slots':slots,
              'inputs_sha256':{name:sha(output/name) for name in names},
              'helper_sha256':sha(output/'extractor'),'source_sha256':sha(output/'extractor.cpp'),
              'fixed_layer_zero_based':24,'method':'independent-teacher-trace-paragraph-endpoints',
              'weight_training':False,'capture_inference_tokens_are_not_benchmark_tokens':True}
    command=['podman','run','--pull=never','--cidfile',str(output/'capture.cid'),'--name',CAPTURE,'--device','/dev/dxg',
        '--volume=/usr/lib/wsl:/usr/lib/wsl:ro','-v',str(ROOT/'models')+':/models:ro',
        '-v',str(output)+':/experiment:rw','--security-opt','label=disable',
        '-e','NVIDIA_DRIVER_CAPABILITIES=compute,utility',
        '-e','LD_LIBRARY_PATH=/opt/bonsai/blackwell-source/lib:/usr/local/cuda/lib64:/usr/lib/wsl/lib',
        '--entrypoint','/experiment/extractor',image,
        '-m','/models/Ternary-Bonsai-2-27B-PTQ1_0-mtp-lean.gguf',
        '--positive-file','/experiment/prefixes.jsonl',
        '-o','/experiment/activations.jsonl']
    metadata['command']=command
    stopped=False;status='failed';error=None;started=time.monotonic()
    try:
        execute(['podman','stop','--time','30',OWNER],timeout=45);stopped=True
        (output/'cuda-preflight.txt').write_bytes(execute(['/usr/lib/wsl/lib/nvidia-smi','--query-gpu=name,compute_cap,memory.used','--format=csv,noheader']))
        try:
            result=subprocess.run(command,capture_output=True,timeout=600)
        except subprocess.TimeoutExpired as exc:
            (output/'capture.stdout').write_bytes(exc.stdout or b'')
            (output/'capture.stderr').write_bytes(exc.stderr or b'')
            raise
        (output/'capture.stdout').write_bytes(result.stdout);(output/'capture.stderr').write_bytes(result.stderr)
        metadata['exit_status']=result.returncode
        if result.returncode:raise RuntimeError('Auxiliary extraction failed; inspect retained stderr')
        metadata['capture']=json.loads(result.stdout.decode().strip().splitlines()[-1])
        metadata['activations_sha256']=sha(output/'activations.jsonl')
        captured=[json.loads(line) for line in (output/'activations.jsonl').read_text().splitlines()]
        endpoints=json.loads((output/'endpoint-metadata.json').read_text())
        if len(captured)!=144 or any(row['row']!=i or row['prefix_tokens']!=endpoints[i]['prefix_tokens'] for i,row in enumerate(captured)):
            raise RuntimeError('Capture/tokenizer endpoint count mismatch')
        status='completed'
    except Exception as exc:error=type(exc).__name__+': '+str(exc)
    finally:
        # Remove only this launcher's capture owner; never touch unrelated workloads.
        receipt=output/'capture.cid'
        capture_removed=True
        if receipt.exists():
            identifier=receipt.read_text().strip()
            if len(identifier)==64 and all(c in '0123456789abcdef' for c in identifier):
                try:
                    removed=subprocess.run(['podman','rm','--force',identifier],capture_output=True,timeout=30)
                    metadata['capture_remove_exit']=removed.returncode
                    absent=subprocess.run(['podman','container','exists',identifier],capture_output=True,timeout=10)
                    capture_removed=absent.returncode==1
                except Exception as exc:
                    capture_removed=False
                    metadata['capture_remove_error']=str(exc)
            else:
                capture_removed=False
        if not receipt.exists():
            try:
                absent=subprocess.run(['podman','container','exists',CAPTURE],capture_output=True,timeout=10)
                capture_removed=absent.returncode==1
            except Exception as exc:
                capture_removed=False
                metadata['capture_remove_error']=str(exc)
        if not capture_removed:
            metadata['restore_error']='Capture removal not confirmed; original server remains stopped to avoid a second GPU owner'
            status='failed'
        if stopped and capture_removed:
            try:
                execute(['podman','start',OWNER],timeout=30)
                ready=time.monotonic()+90
                while True:
                    try:
                        state=get('/slots')
                        if state and all(slot.get('is_processing') is False for slot in state):break
                    except Exception:pass
                    if time.monotonic()>ready:raise RuntimeError('Original server did not restore healthy idle slots')
                    time.sleep(1)
                metadata['restored_slots']=state
            except Exception as exc:
                metadata['restore_error']=str(exc);status='failed'
        metadata.update(status=status,error=error,elapsed_seconds=time.monotonic()-started)
        (output/'report.json').write_text(json.dumps(metadata,indent=2)+'\n')
        print(json.dumps(metadata,indent=2),flush=True)
    return 0 if status=='completed' else 1

if __name__=='__main__':raise SystemExit(main())
