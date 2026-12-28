#!/usr/bin/env -S python3 -B
"""A real Git snapshot must remain stable when the checkout changes mid-build."""
import sys
sys.dont_write_bytecode = True
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

PROJECT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(dir='/tmp/bonsai27',prefix='snapshot-test.') as directory:
    root=Path(directory);repo=root/'repo';repo.mkdir()
    for name in ('data/logging.sh','image_build.sh','tools/project.sh','tools/backend-artifacts.sh','tools/verify-backend.py','tools/verify-ada-source.py','tools/verify-blackwell-source.py','tools/verify-source.py','tools/backend_profile.py','tools/backend-profiles.json','tools/build-receipt.py','tools/semrel/artifacts.sh','data/models/download.sh',
                 'data/neutrino/model.sh','data/neutrino/runtime-archive.sh','data/neutrino/install-runtime.sh'):
        destination=repo/name;destination.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(PROJECT/name,destination)
    (repo/'tools/version.sh').write_text('#!/bin/sh\necho 1.0.0\n');(repo/'tools/version.sh').chmod(0o755)
    (repo/'Containerfile').write_text('FROM fixture\n')
    (repo/'entrypoint.sh').write_text('original committed content\n')
    pins=(repo/'tools/backend-artifacts.sh').read_text()
    import re
    for backend,prefix in [('blackwell','BLACKWELL'),('ampere-ada','AMPERE_ADA')]:
        runtime=repo/'data/backends'/backend/'runtime';runtime.mkdir(parents=True)
        (runtime/'payload').write_text('fixture')
        manifest=hashlib.sha256(b'fixture').hexdigest()+'  ./payload\n'
        (runtime/'SHA256SUMS').write_text(manifest)
        pins=re.sub(r'readonly '+prefix+r'_MANIFEST_SHA=[a-f0-9]+','readonly '+prefix+'_MANIFEST_SHA='+hashlib.sha256(manifest.encode()).hexdigest(),pins)
    # Prepared architecture-specific builds must survive ordinary image rebuilds.
    import importlib.util
    for backend, architecture in [('ada', '89-real'), ('blackwell', '120-real')]:
        spec=importlib.util.spec_from_file_location(backend, PROJECT/f'tools/verify-{backend}-source.py')
        verifier=importlib.util.module_from_spec(spec);spec.loader.exec_module(verifier)
        runtime=repo/'data/backends'/f'{backend}-source'/'runtime';runtime.mkdir(parents=True)
        for name in ('bin/llama-server','lib/libggml-cuda.so.0','lib/libnccl.so.2',
                     'LICENSES/llama.cpp-LICENSE.txt','LICENSES/NCCL-copyright.txt'):
            path=runtime/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('fixture')
        record={'source_revision':verifier.SOURCE_REVISION,'source_sha256':verifier.SOURCE_SHA256,
                'compiler_image':verifier.COMPILER_IMAGE,'architectures':[architecture], 'cmake_cache':f'CMAKE_CUDA_ARCHITECTURES:STRING={architecture}\nGGML_CUDA:BOOL=ON\nGGML_CUDA_FA:BOOL=ON\nGGML_CUDA_GRAPHS:BOOL=ON\n'}
        record['cmake_cache'] = ''.join(f'{key}:STRING={value}\n' for key,value in verifier.PROFILE['cmake_options'].items())
        for license_name in verifier.PROFILE['licenses']:
            (runtime/'LICENSES'/license_name).write_text('fixture')
        (runtime/'build.json').write_text(json.dumps(record))
        entries=[hashlib.sha256(path.read_bytes()).hexdigest()+'  '+str(path.relative_to(runtime))
                 for path in sorted(runtime.rglob('*')) if path.is_file()]
        (runtime/'SHA256SUMS').write_text('\n'.join(entries)+'\n')
    (repo/'tools/backend-artifacts.sh').write_text(pins)
    (repo/'.gitignore').write_text('data/backends/\nresults/\n')
    def git(*args):return subprocess.check_output(['git','-C',str(repo),*args],text=True).strip()
    git('init','--quiet','--initial-branch=main');git('config','user.name','Test');git('config','user.email','test@example.invalid');git('add','.');git('commit','--quiet','-m','feat: fixture');original=git('rev-parse','HEAD')
    binaries=root/'bin';binaries.mkdir();stub=binaries/'podman'
    stub.write_text('''#!/usr/bin/env python3
import json, os, pathlib, subprocess, sys
args=sys.argv[1:]
if args[0]=='build':
    stage=pathlib.Path(args[-1])
    assert stage.parent == pathlib.Path(os.environ['TMPDIR'])
    if os.environ.get('FIXTURE_FALLBACK') == '1':
        assert stage.parent == pathlib.Path.cwd() / 'results/build-tmp'
        assert pathlib.Path(os.environ['BONSAI_PROJECT_LOCK']).parent == pathlib.Path('/tmp/bonsai27')
    assert (stage/'entrypoint.sh').read_text()=='original committed content\\n'
    labels={}
    for index,arg in enumerate(args):
        if arg=='--label':
            key,value=args[index+1].split('=',1);labels[key]=value
    variant=os.environ.get('FIXTURE_VARIANT','ptq1_0')
    assert labels['io.bonsai.model.variant']==variant
    assert labels['io.bonsai.backend.ada-profile']==os.environ.get('FIXTURE_ADA_PROFILE','ada')
    has_sm120 = os.environ.get('FIXTURE_EXPERIMENTAL_SM120') == '1'
    assert labels.get('io.bonsai.backend.experimental.sm120') == ('p01.1' if has_sm120 else None)
    assert (stage/'data/backends/bonsai-inference-source/runtime/SHA256SUMS').is_file() == has_sm120
    repository='localhost/bonsai2-27b-pq2-0' if variant=='pq2_0' else 'localhost/bonsai2-27b'
    assert [args[i+1] for i,arg in enumerate(args) if arg=='--tag']==[repository+':1.0.0',repository+':latest']
    model_file='Ternary-Bonsai-2.5-27B-PQ2_0-mtp.gguf' if variant=='pq2_0' else 'Ternary-Bonsai-2.5-27B-PTQ1_0-mtp.gguf'
    assert [args[i+1] for i,arg in enumerate(args) if arg=='--build-arg']==['BONSAI_MODEL_VARIANT='+variant,'BONSAI_MODEL_FILE='+model_file]
    assert labels['io.bonsai.model.file']==model_file
    assert labels['io.bonsai.neutrino.file']=='Neutrino-2-ninferall-v4.ninfer'
    assert len(labels['io.bonsai.neutrino.sha256'])==64
    pathlib.Path(os.environ['FIXTURE_IMAGE']).write_text(json.dumps([{'Id':'a'*64,'Config':{'Labels':labels}}]))
    original_profile=(stage/'tools/backend-profiles.json').read_bytes()
    pathlib.Path('tools/backend-profiles.json').write_text('{}')
    assert (stage/'tools/backend-profiles.json').read_bytes()==original_profile
    pathlib.Path('entrypoint.sh').write_text('changed during build\\n')
    subprocess.run(['git','add','entrypoint.sh'],check=True)
    subprocess.run(['git','commit','--quiet','-m','fix: concurrent edit'],check=True)
    assert (stage/'entrypoint.sh').read_text()=='original committed content\\n'
elif args[:2]==['image','inspect']:print(pathlib.Path(os.environ['FIXTURE_IMAGE']).read_text())
elif args[0]=='run':print('fixture-package\\t1.0')
else:sys.exit(2)
''');stub.chmod(0o755)
    env=dict(os.environ,PATH=str(binaries)+':'+os.environ['PATH'],TMPDIR=str(root/'tmp'),FIXTURE_IMAGE=str(root/'image.json'),PYTHONDONTWRITEBYTECODE='1')
    # Simulate a full default filesystem without depending on the host's free space.
    (root/'sitecustomize.py').write_text("""import shutil
from pathlib import Path

real_disk_usage = shutil.disk_usage

def disk_usage(path):
    if Path(path) == Path('/tmp/bonsai27') or Path(path).name == 'full':
        return real_disk_usage(path)._replace(free=0)
    return real_disk_usage(path)

shutil.disk_usage = disk_usage
""")
    low_space_env = dict(env, PYTHONPATH=str(root), TMPDIR=str(root/'full'))
    result = subprocess.run([str(repo/'image_build.sh')], env=low_space_env, capture_output=True, text=True)
    assert result.returncode == 1, result.stderr
    assert f"{root/'full'} requires approximately" in result.stderr
    assert not (repo/'results/build-tmp').exists()
    low_space_env.pop('TMPDIR')
    low_space_env['FIXTURE_FALLBACK'] = '1'
    result=subprocess.run([str(repo/'image_build.sh')],env=low_space_env,capture_output=True,text=True)
    assert result.returncode==0,result.stderr
    assert f"trying {repo/'results/build-tmp'}" in result.stderr
    assert not list((repo/'results/build-tmp').glob('build.*'))
    receipt=json.loads((repo/'results/last-build.json').read_text())
    assert receipt['revision']==original and receipt['dirty'] is False
    assert git('rev-parse','HEAD')!=original
    assert receipt['image_id']=='sha256:'+'a'*64
    assert receipt['source_verifier_inputs']['tools/backend-profiles.json'] != hashlib.sha256((repo/'tools/backend-profiles.json').read_bytes()).hexdigest()
    assert set(receipt['inputs'])=={'blackwell','ampere-ada','ada-source','blackwell-source'}
    assert receipt['ada_source_build']['architectures']==['89-real']
    assert receipt['blackwell_source_build']['architectures']==['120-real']
    assert receipt['model_variant']=='ptq1_0'
    assert receipt['model_revision']=='28a7093cc25bc151cc2b284c5570f12ce343fdcf'
    assert receipt['model_sha256']=='e0fc5f3d47b9c926d52677d303b19df356a2376614b3e1cb9973865fc04ca431'
    # PQ2 uses separate image tags and pins without losing prepared runtimes.
    shutil.copy2(PROJECT/'tools/backend-profiles.json',repo/'tools/backend-profiles.json')
    (repo/'entrypoint.sh').write_text('original committed content\n')
    git('add','entrypoint.sh');git('commit','--quiet','-m','fix: restore fixture source')
    env['FIXTURE_VARIANT']='pq2_0'
    result=subprocess.run([str(repo/'image_build.sh'),'--pq2'],env=env,capture_output=True,text=True)
    assert result.returncode==0,result.stderr
    variant_receipt=json.loads((repo/'results/last-build.json').read_text())
    assert variant_receipt['model_variant']=='pq2_0'
    assert variant_receipt['model_file']=='Ternary-Bonsai-2.5-27B-PQ2_0-mtp.gguf'
    assert variant_receipt['model_revision']=='28a7093cc25bc151cc2b284c5570f12ce343fdcf'
    assert variant_receipt['model_sha256']=='ededc9fc0a8a6a8dd30914d107b2d2ce7674d789f1d05a1a481f240609aa6c23'
    assert set(variant_receipt['inputs'])==set(receipt['inputs'])
    # The experimental runtime is opt-in and keeps its exact source/profile receipt.
    shutil.copy2(PROJECT/'tools/backend-profiles.json', repo/'tools/backend-profiles.json')
    (repo/'entrypoint.sh').write_text('original committed content\n')
    git('add', 'entrypoint.sh'); git('commit', '--quiet', '-m', 'fix: restore before experimental build')
    sys.path.insert(0, str(PROJECT/'tools'))
    from backend_profile import load
    profile = load('ada-reasoning')
    experimental = repo/'data/backends/ada-reasoning-source/runtime'
    shutil.copytree(repo/'data/backends/ada-source/runtime', experimental)
    tests = experimental/'TESTS'
    tests.mkdir()
    (tests/'test-reasoning-budget').write_text('fixture native test binary')
    (tests/'reasoning-controls.log').write_text('Experimental control vocabulary, phase, margin, clone/copy/replay tests passed')
    record = json.loads((experimental/'build.json').read_text())
    record.update({key: profile[key] for key in ('source_revision', 'source_sha256', 'compiler_image', 'architectures')})
    record['profile'] = 'ada-reasoning'
    record['source_patches'] = [{'name': 'reasoning-controls', **profile['optional_source_patches']['reasoning-controls']}]
    record['reasoning_controls_tests'] = {
        'executable': 'TESTS/test-reasoning-budget',
        'executable_sha256': hashlib.sha256((tests/'test-reasoning-budget').read_bytes()).hexdigest(),
        'vocabulary': 'models/ggml-vocab-qwen35.gguf',
        'vocabulary_sha256': '63ed952ff338996cf0bdf24a7b10015124273f75c6dc9bb427356aa3f67ec62c',
        'log': 'TESTS/reasoning-controls.log',
        'log_sha256': hashlib.sha256((tests/'reasoning-controls.log').read_bytes()).hexdigest()}
    (experimental/'build.json').write_text(json.dumps(record))
    entries = [hashlib.sha256(path.read_bytes()).hexdigest()+'  '+str(path.relative_to(experimental))
               for path in sorted(experimental.rglob('*')) if path.is_file() and path.name != 'SHA256SUMS']
    (experimental/'SHA256SUMS').write_text('\n'.join(entries)+'\n')
    env['FIXTURE_VARIANT'] = 'ptq1_0'
    env['FIXTURE_ADA_PROFILE'] = 'ada-reasoning'
    result = subprocess.run([str(repo/'image_build.sh'), '--ada-reasoning-source'], env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    experimental_receipt = json.loads((repo/'results/last-build.json').read_text())
    assert experimental_receipt['ada_profile'] == 'ada-reasoning'
    assert experimental_receipt['ada_source_build']['profile'] == 'ada-reasoning'
    assert experimental_receipt['ada_source_build']['architectures'] == ['89-real']
    assert experimental_receipt['ada_source_build']['source_revision'] == profile['source_revision']
    assert json.loads((repo/'data/backends/ada-source/runtime/build.json').read_text())['source_revision'] != profile['source_revision']
    # P01.1 goes beside the ordinary Blackwell backend in the standard image.
    profile = load('bonsai-inference')
    sm120 = repo/'data/backends/bonsai-inference-source/runtime'
    shutil.copytree(experimental, sm120)
    for license_name in profile['licenses']:
        (sm120/'LICENSES'/license_name).write_text('fixture')
    record.update({key: profile[key] for key in ('source_revision', 'source_sha256', 'compiler_image', 'architectures')})
    record['profile'] = 'bonsai-inference'
    record['cmake_cache'] = ''.join(f'{key}:STRING={value}\n' for key, value in profile['cmake_options'].items())
    record['source_patches'] = [{'name': name, **profile['optional_source_patches'][name]}
                                for name in profile['required_source_patches']]
    (sm120/'build.json').write_text(json.dumps(record))
    entries = [hashlib.sha256(path.read_bytes()).hexdigest()+'  '+str(path.relative_to(sm120))
               for path in sorted(sm120.rglob('*')) if path.is_file() and path.name != 'SHA256SUMS']
    (sm120/'SHA256SUMS').write_text('\n'.join(entries)+'\n')
    shutil.copy2(PROJECT/'tools/backend-profiles.json', repo/'tools/backend-profiles.json')
    (repo/'entrypoint.sh').write_text('original committed content\n')
    git('add', 'entrypoint.sh'); git('commit', '--quiet', '-m', 'fix: restore before P01.1 packaging')
    env['FIXTURE_ADA_PROFILE'] = 'ada'
    env['FIXTURE_EXPERIMENTAL_SM120'] = '1'
    result = subprocess.run([str(repo/'image_build.sh')], env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    integrated = json.loads((repo/'results/last-build.json').read_text())
    assert integrated['blackwell_source_build'] == receipt['blackwell_source_build']
    assert integrated['experimental_engines'] == {'sm120': {'version': 'p01.1', 'build': record}}
    assert set(integrated['inputs']) == {*receipt['inputs'], 'bonsai-inference-source'}
    env.pop('FIXTURE_EXPERIMENTAL_SM120')
    # Disabling source runtimes must remove even an earlier experimental label.
    shutil.copy2(PROJECT/'tools/backend-profiles.json', repo/'tools/backend-profiles.json')
    (repo/'entrypoint.sh').write_text('original committed content\n')
    git('add', 'entrypoint.sh'); git('commit', '--quiet', '-m', 'fix: restore before published-only build')
    env['FIXTURE_ADA_PROFILE'] = 'none'
    result = subprocess.run([str(repo/'image_build.sh'), '--ada-reasoning-source', '--published-only'],
                            env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    published_receipt = json.loads((repo/'results/last-build.json').read_text())
    assert published_receipt['ada_profile'] == 'none'
    assert published_receipt['ada_source_build'] is None
    assert published_receipt['experimental_engines'] == {}
    # The same project lock is honored by independent processes.
    command=['bash','-c','cd "$1"; source tools/project.sh; lock_project; echo start >> "$2"; sleep .2; echo end >> "$2"','test',str(repo),str(root/'events')]
    one=subprocess.Popen(command,env=env);two=subprocess.Popen(command,env=env)
    assert one.wait(timeout=10)==0 and two.wait(timeout=10)==0
    assert (root/'events').read_text().splitlines()==['start','end','start','end']
print('Passed temporary-space fallback, immutable committed snapshot, original revision receipt, and shared operation lock.')
