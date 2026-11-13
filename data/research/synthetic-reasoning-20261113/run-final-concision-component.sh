#!/usr/bin/env bash
# Owned worker; every arm has a frozen twenty-minute suite ceiling.
set -euo pipefail
project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)
source "$project_dir/tests/benchmark-worker.sh"
trap 'stop_worker; exit 130' INT
trap 'stop_worker; exit 143' TERM
run_worker timeout --signal=TERM --kill-after=5s 1210s \
    python3 -B "$project_dir/data/research/synthetic-reasoning-20261113/run-final-concision-component.py" "$@"
