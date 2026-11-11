#!/usr/bin/env bash
# A hard wall-time ceiling supplements the client's request-level deadlines.
set -euo pipefail
project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
source "$project_dir/tests/benchmark-worker.sh"
trap 'stop_worker; exit 130' INT
trap 'stop_worker; exit 143' TERM
# Stop at 19m50s and kill the owned group five seconds later if necessary.
# The normal client deadline leaves ten seconds for final evidence capture.
run_worker timeout --signal=TERM --kill-after=5s 1190s \
    python3 -B "$project_dir/tests/reasoning_benchmark.py" --deadline-seconds 1180 "$@"
