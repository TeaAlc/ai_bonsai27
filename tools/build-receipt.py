#!/usr/bin/env -S python3 -B
"""Record an inspected build and its actual dependency inventory atomically."""
import sys
sys.dont_write_bytecode = True
import datetime
import hashlib
import json
import os
from pathlib import Path

staging, version, revision, dirty, destination = sys.argv[1:]
root = Path(staging)
image = json.loads((root / 'image.json').read_text())[0]
labels = image['Config']['Labels']
expected = {'org.opencontainers.image.version': version,
            'org.opencontainers.image.revision': revision,
            'io.bonsai.git.dirty': dirty,
            'org.opencontainers.image.source': 'https://github.com/TeaAlc/ai_bonsai27'}
if any(labels.get(key) != value for key, value in expected.items()):
    raise ValueError('built image labels do not match intended source')
inputs = {}
for backend in ('blackwell', 'ampere-ada'):
    manifest = root / 'data/backends' / backend / 'runtime/SHA256SUMS'
    inputs[backend] = hashlib.sha256(manifest.read_bytes()).hexdigest()
optional_backend = root / 'data/backends/ada-source/runtime'
optional_build = None
if (optional_backend / 'SHA256SUMS').is_file():
    inputs['ada-source'] = hashlib.sha256((optional_backend / 'SHA256SUMS').read_bytes()).hexdigest()
    optional_build = json.loads((optional_backend / 'build.json').read_text())
ada_profile = optional_build.get('profile', 'ada') if optional_build is not None else 'none'
if labels.get('io.bonsai.backend.ada-profile') != ada_profile:
    raise ValueError('Image Ada profile label differs from packaged backend provenance')
blackwell_backend = root / 'data/backends/blackwell-source/runtime'
blackwell_build = None
if (blackwell_backend / 'SHA256SUMS').is_file():
    inputs['blackwell-source'] = hashlib.sha256((blackwell_backend / 'SHA256SUMS').read_bytes()).hexdigest()
    blackwell_build = json.loads((blackwell_backend / 'build.json').read_text())
blackwell_profile = blackwell_build.get('profile', 'blackwell') if blackwell_build else 'blackwell'
if labels.get('io.bonsai.backend.blackwell-profile', 'blackwell') != blackwell_profile:
    raise ValueError('Image Blackwell profile label differs from packaged backend provenance')
experimental_engines = {}
experimental_backend = root / 'data/backends/bonsai-inference-source/runtime'
experimental_manifest = experimental_backend / 'SHA256SUMS'
if experimental_manifest.is_file():
    inputs['bonsai-inference-source'] = hashlib.sha256(experimental_manifest.read_bytes()).hexdigest()
    experimental_engines['sm120'] = {
        'version': 'p01.1',
        'build': json.loads((experimental_backend / 'build.json').read_text()),
    }
experimental_prefix = 'io.bonsai.backend.experimental.'
if {name.removeprefix(experimental_prefix): value for name, value in labels.items()
        if name.startswith(experimental_prefix)} != {arch: engine['version'] for arch, engine in experimental_engines.items()}:
    raise ValueError('Image experimental engine labels differ from packaged backends')
record = {'schema': 1, 'image_id': 'sha256:' + image['Id'].removeprefix('sha256:'), 'engine': 'podman',
          'version': version, 'revision': revision, 'dirty': dirty == 'true',
          'model_variant': labels.get('io.bonsai.model.variant', 'ptq1_0'),
          'model_file': labels.get('io.bonsai.model.file'),
          'model_revision': labels.get('io.bonsai.model.revision'),
          'model_sha256': labels.get('io.bonsai.model.sha256'),
          'source': expected['org.opencontainers.image.source'],
          'built_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'ada_profile': ada_profile, 'blackwell_profile': blackwell_profile, 'inputs': inputs,
          'experimental_engines': experimental_engines,
          'ada_source_build': optional_build, 'blackwell_source_build': blackwell_build, 'containerfile': (root / 'Containerfile').read_text(),
          'backend_pins': (root / 'tools/backend-artifacts.sh').read_text(),
          'model_pins': (root / 'data/models/download.sh').read_text().split('# A directory lock')[0],
          'semrel_pins': (root / 'tools/semrel/artifacts.sh').read_text(),
          'packages': (root / 'packages.txt').read_text().splitlines(),
          'image_python_packages': (root / 'image-python-packages.txt').read_text().splitlines()
              if (root / 'image-python-packages.txt').is_file() else [],
          'image_runtime_inputs': {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
              for path in sorted((root / 'data/image').rglob('*')) if path.is_file()},
          'repo_digests': image.get('RepoDigests', []),
          'source_verifier_inputs': {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
              for name in ('tools/backend-profiles.json', 'tools/backend_profile.py', 'tools/verify-source.py',
                           'tools/verify-backend.py', 'tools/verify-ada-source.py', 'tools/verify-blackwell-source.py')
              if (root / name).is_file()},
          'runtime_inputs': {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
              for name in ('entrypoint.sh', 'data/config.sh', 'data/logging.sh', 'data/models/download.sh',
                           'data/gpu/settings.sh', 'data/gpu/detect.sh', 'data/gpu/check-runtime.sh',
                           'data/gpu/compute-capability.c', 'tools/deduplicate-runtime.py') if (root / name).is_file()}}
neutrino_pin = root / 'data/neutrino/model.sh'
if neutrino_pin.is_file():
    record['neutrino_model'] = {field: labels['io.bonsai.neutrino.' + field]
                                for field in ('file', 'revision', 'sha256')}
    record['neutrino_model']['pins'] = neutrino_pin.read_text()
    record['neutrino_runtime_archive'] = (root / 'data/neutrino/runtime-archive.sh').read_text()
    record['neutrino_runtime_install'] = (root / 'data/neutrino/install-runtime.sh').read_text()
path = Path(destination)
temporary = path.with_suffix('.tmp')
temporary.write_text(json.dumps(record, indent=2) + '\n')
os.replace(temporary, path)
