#!/usr/bin/env bash
# The doubled suite has its own forty-minute ceiling; the 60-task wrapper stays unchanged.
set -euo pipefail
project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
source "$project_dir/tests/benchmark-worker.sh"
trap 'stop_worker; exit 130' INT
trap 'stop_worker; exit 143' TERM
run_worker timeout --signal=TERM --kill-after=5s 2390s \
    python3 -B "$project_dir/tests/reasoning_benchmark.py" \
    --fixtures "$project_dir/tests/reasoning-data/stratified120.json" \
    --deadline-seconds 2380 "$@"
