#!/usr/bin/env bash
# Synthetic hard proofs have their own ceiling; original benchmark limits stay unchanged.
set -euo pipefail
project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
source "$project_dir/tests/benchmark-worker.sh"
trap 'stop_worker; exit 130' INT
trap 'stop_worker; exit 143' TERM
run_worker timeout --signal=TERM --kill-after=5s 7210s \
    python3 -B "$project_dir/tests/synthetic_reasoning_benchmark.py" "$@"
