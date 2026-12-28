#!/usr/bin/env bash
set -euo pipefail

# Send the project image to an OpenAI-compatible vision endpoint.
# An explicit hostname[:port] or [IPv6][:port] overrides BONSAI_BASE_URL. Without either, use localhost:8080.
if (( $# > 1 )); then
    echo 'Usage: ./simple_request.sh [hostname[:port] or [IPv6][:port]]' >&2
    exit 2
fi

if (( $# == 1 )); then
    # IPv6 literals use brackets, just as they do in HTTP URLs.
    if [[ "$1" =~ ^\[([[:xdigit:]:.]+)\](:([0-9]+))?$ ]]; then
        hostname="[${BASH_REMATCH[1]}]"
        port=${BASH_REMATCH[3]:-8080}
    elif [[ "$1" =~ ^([[:alnum:]_.-]+)(:([0-9]+))?$ ]]; then
        hostname=${BASH_REMATCH[1]}
        port=${BASH_REMATCH[3]:-8080}
    else
        echo 'Error: expected hostname[:port] or [IPv6][:port].' >&2
        exit 2
    fi
    if (( ${#port} > 5 )) || (( 10#$port < 1 || 10#$port > 65535 )); then
        echo 'Error: port must be between 1 and 65535.' >&2
        exit 2
    fi
    BONSAI_BASE_URL="http://$hostname:$port"
fi

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
export BONSAI_IMAGE_PATH="$script_dir/assets/fairyland-unicorns-1080p.png"
export BONSAI_BASE_URL="${BONSAI_BASE_URL:-http://localhost:8080}"

if [[ ! -r "$BONSAI_IMAGE_PATH" ]]; then
    echo "Image is missing: $BONSAI_IMAGE_PATH" >&2
    exit 2
fi

# Disable Python bytecode caches for this request and its imports.
python3 -B - "$script_dir/tests" <<'PY'
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
from api_http import api_root, select_llm, urlopen
import base64
import json
import os
import urllib.request
import urllib.error
from pathlib import Path

image = base64.b64encode(Path(os.environ['BONSAI_IMAGE_PATH']).read_bytes()).decode('ascii')
base = api_root(os.environ['BONSAI_BASE_URL'])
payload = {
    'messages': [{'role': 'user', 'content': [
        {'type': 'text', 'text': 'What is visible in this image?'},
        {'type': 'image_url', 'image_url': {
            'url': 'data:image/png;base64,' + image
        }},
    ]}],
    'temperature': 0,
    'max_tokens': 512,
    'chat_template_kwargs': {'enable_thinking': False},
}
try:
    with urlopen(base + '/v1/models', timeout=30) as response:
        payload['model'] = select_llm(json.load(response))
    request = urllib.request.Request(
        base + '/v1/chat/completions',
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
    )
    with urlopen(request, timeout=300) as response:
        result = json.load(response)
except (urllib.error.URLError, OSError, ValueError) as error:
    print(f'Vision request failed ({os.environ["BONSAI_BASE_URL"]}): {error}', file=sys.stderr)
    sys.exit(1)
print(json.dumps(result, ensure_ascii=False, indent=2))
PY
