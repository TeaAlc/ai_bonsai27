#!/usr/bin/env bash
# Two excluded warmups per shape, three timed images and complex quality renders.
set -euo pipefail
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
exec python3 -B "$script_dir/tests/image-rest-client.py" benchmark "$@"
