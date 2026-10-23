#!/usr/bin/env bash
# Generate PNGs through the shared OpenAI-compatible REST API.
set -euo pipefail
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
exec python3 -B "$script_dir/tests/image-rest-client.py" request "$@"
