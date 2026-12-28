#!/usr/bin/env -S python3 -B
"""Audit one identified live test run and its explicitly related 8k run."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from benchmark_evidence import option, runtime_settings

# Keep archived Bonsai 2 evidence auditable after migrating the runtime pins.
ARCHIVED_MODEL_SHA = {
    'ptq1_0': '1e33c571a5ce7a9a3e42474d66192923d5a6d77da7fb3a22986dc809522b5685',
    'pq2_0': '78df4279d40ebebdccfd2dae0e9d4847afee52e94f48f3542ae9437220dbd847',
}
ARCHIVED_VISION_SHA = 'e287342d92332fa3577ed1d42e921dac9370c08da58ba9337fa450f6cc76cfd7'


def audit(directory):
    root = Path(directory)
    identity = json.loads((root / 'identity.json').read_text())
    small = json.loads((root / 'context-8192/identity.json').read_text())
    def read(name, folder=root, metadata=identity):
        envelope = json.loads((folder / (name + '.json')).read_text())
        if envelope['run_id'] != metadata['run_id'] or envelope['image_id'] != metadata['image_id']:
            raise ValueError('mixed or stale test evidence')
        if envelope['recorded_at'] < metadata['started_at']:
            raise ValueError('evidence predates this test run')
        return envelope['data']
    # Verbose token logs can contain individual bytes of a UTF-8 token.
    # Decode only for ASCII runtime checks; bind evidence to the untouched bytes.
    log_bytes = (root / 'server.log').read_bytes()
    log = log_bytes.decode('utf-8', errors='replace')
    if any(identity[key] != small[key] for key in ('image_id', 'revision', 'suite_id', 'model_hashes')):
        raise ValueError('8k and 16k checks use different images')
    model_variant = identity.get('model_variant', 'ptq1_0')
    if model_variant != small.get('model_variant', 'ptq1_0'):
        raise ValueError('8k and 16k checks use different model variants')
    model_id = identity.get('model_id', 'bonsai2-27b')
    if model_id != small.get('model_id', 'bonsai2-27b'):
        raise ValueError('8k and 16k checks use different models')
    # Use shared pins for the identified variant; never accept an arbitrary hash.
    data = Path(__file__).resolve().parents[1] / 'data'
    observed_hashes = [line.split()[0] for line in identity['model_hashes']]
    if model_id == 'neutrino-2' and model_variant == 'ninfer-v4':
        model_sha = subprocess.check_output([
            'bash', '-ec', 'source "$1"; printf "%s" "$NEUTRINO_MODEL_SHA"',
            'qa-model-pins', str(data / 'neutrino/model.sh'),
        ], text=True)
        expected_hashes = [model_sha]
    elif model_id == 'bonsai2-27b' and model_variant in ARCHIVED_MODEL_SHA:
        model_sha, vision_sha, vision_file = subprocess.check_output([
            'bash', '-ec', 'source "$1"; printf "%s\\n" "$MODEL_SHA" "$VISION_SHA" "$VISION_FILE"',
            'qa-model-pins', str(data / 'models/download.sh'),
        ], env=dict(os.environ, BONSAI_MODEL_VARIANT=model_variant), text=True).splitlines()
        if observed_hashes == [ARCHIVED_MODEL_SHA[model_variant], ARCHIVED_VISION_SHA]:
            model_sha, vision_sha = observed_hashes
            vision_file = 'Ternary-Bonsai-2-27B-mmproj-BF16.gguf'
        expected_hashes = [model_sha, vision_sha]
    else:
        raise ValueError('Unsupported model variant in test evidence')
    image_pin_matches = all(record.get('model_pin_sha256') in (None, model_sha)
                            for record in (identity, small))
    if read('server-log')['sha256'] != hashlib.sha256(log_bytes).hexdigest():
        raise ValueError('server log does not belong to this evidence set')
    models = read('models')
    chat = read('chat')
    vision = read('vision/summary')
    coding = read('coding/summary')
    props8 = read('props', root / 'context-8192', small)
    # The published Ada bundle and newer Prism server report initialization
    # differently. Both forms must identify an actually initialized MTP strategy.
    mtp_initialized = ('speculative decoding enabled: draft-mtp' in log or
                       ("adding speculative implementation 'draft-mtp'" in log and
                        'speculative decoding context initialized' in log))
    checks = {
        'context_16k': identity['context'] == 16384 and read('props')['default_generation_settings']['n_ctx'] == 16384,
        'context_env_8k': small['context'] == 8192 and props8['default_generation_settings']['n_ctx'] == 8192,
        'pinned_models': image_pin_matches and observed_hashes == expected_hashes,
        'api_model': any(item['id'] == model_id for item in models['data']),
        'api_chat': chat['choices'][0]['message']['content'].strip() == '42',
        'api_long_context': read('api-test-summary')['long_context_pass'] and read('context-16k')['usage']['prompt_tokens'] >= 14900,
        'vision_api_pass': len(vision) == 2 and all(item['passed'] for item in vision),
        'coding_all_pass': len(coding) == 3 and all(item['passed'] for item in coding),
    }
    draft_check = 'eagle3_api_drafting' if model_id == 'neutrino-2' else 'mtp_api_drafting'
    checks[draft_check] = any(timing.get('draft_n', 0) > 0
                              and 0 <= timing.get('draft_n_accepted', -1) <= timing['draft_n']
                              for item in coding if (timing := item.get('timings')))
    if model_id == 'neutrino-2':
        checks['ninfer_launch_settings'] = all(
            Path(record['backend']).name == 'ninfer-serve' and '--vision' in record['argv']
            and all(option(record['argv'], flag) == value
                    for flag, value in runtime_settings(model_id, record['context']).items())
            for record in (identity, small))
    else:
        checks.update({
            'all_layers_cuda': 'offloaded 66/66 layers to GPU' in log,
            'all_model_buffers_cuda': bool(re.search(r'CUDA0 model buffer size', log)) and not re.search(r'(?:CPU|CPU_Mapped|CUDA_Host)\s+model buffer size', log),
            'flash_attention_main_and_mtp': log.count('flash_attn            = enabled') >= 2,
            'q8_main_and_mtp': len(re.findall(r'K \(q8_0\).*V \(q8_0\)', log)) >= 2,
            'mtp_n2': 'n_max=2,' in log and mtp_initialized,
            'gpu_draft': 'devices=[CUDA0]' in log,
            'no_cuda_init_error': 'failed to initialize CUDA' not in log,
            'vision_cpu_backend': 'CLIP using CPU backend' in log,
            'vision_bf16_projector': vision_file in log,
        })
    (root / 'qa-summary.json').write_text(json.dumps(checks, indent=2) + '\n')
    if not all(checks.values()): raise AssertionError(checks)
    return checks


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_directory')
    print(json.dumps(audit(parser.parse_args().run_directory), indent=2))
