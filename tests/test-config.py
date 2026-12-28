#!/usr/bin/env -S python3 -B
"""Check explicit Desktop image defaults against the shared shell policy."""
import sys
sys.dont_write_bytecode = True
import re
import subprocess
from pathlib import Path
root = Path(__file__).resolve().parents[1]
values = subprocess.check_output([
    'bash', '-c', 'source data/config.sh; printf "%s %s %s" '
    '"$BONSAI_DEFAULT_CTX_SIZE" "$BONSAI_DEFAULT_REASONING_EFFORT" "$BONSAI_DEFAULT_LLM_MODEL"',
], cwd=root, text=True).split()
image = (root / 'Containerfile').read_text()
assert re.search(r'BONSAI_CTX_SIZE=' + values[0] + r'\b', image)
assert re.search(r'BONSAI_REASONING_EFFORT=' + values[1] + r'\b', image)
assert re.search(r'BONSAI_LLM_MODEL=' + values[2] + r'\b', image)
assert '!data/config.sh' in (root / '.containerignore').read_text()
assert 'COPY data/config.sh /opt/bonsai/config.sh' in image
assert values == ['32000', 'medium', 'bonsai2-27b']
assert 'ARG BONSAI_MODEL_VARIANT=ptq1_0' in image
assert 'ARG BONSAI_MODEL_FILE=Ternary-Bonsai-2.5-27B-PTQ1_0-mtp.gguf' in image
assert 'BONSAI_MODEL_VARIANT=${BONSAI_MODEL_VARIANT}' in image
assert 'BONSAI_MODEL=/models/${BONSAI_MODEL_FILE}' in image
print('Shared and image defaults agree.')
sys.path.insert(0, str(root / 'data/image'))
from settings import Settings
from unittest.mock import patch
import os
with patch.dict(os.environ, {}, clear=True):
    settings = Settings.read()
assert settings.enabled and settings.llm_enabled
assert settings.profile == 'staged' and settings.encoder == 'native'
assert settings.cuda_budget_mb == 3500
assert settings.engine == 'host-cache-hidden'
for declaration in ('BONSAI_IMAGE_ENABLED=1', 'BONSAI_IMAGE_LLM_ENABLED=1',
                    'BONSAI_IMAGE_PROFILE=staged', 'BONSAI_IMAGE_ENCODER=native'):
    assert declaration in image
print('Image service defaults agree.')
with patch.dict(os.environ, {'BONSAI_LLM_MODEL': 'neutrino-2', 'BONSAI_IMAGE_ENABLED': '0'}, clear=True):
    settings = Settings.read()
assert settings.llm_enabled and settings.llm_model == 'neutrino-2' and not settings.enabled
print('Neutrino-2 supports an LLM-only gateway.')
