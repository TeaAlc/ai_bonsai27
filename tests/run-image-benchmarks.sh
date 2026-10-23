#!/usr/bin/env bash
# Fresh, isolated image-only containers; every measured shape is warmed first.
set -euo pipefail
model_dir=${BONSAI_MODEL_DIR:-$PWD}
model_dir=$(cd -- "$model_dir" && pwd)
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
source tests/benchmark-worker.sh
run_id=$(date -u +%Y%m%dT%H%M%SZ)-$$
result_dir=${BONSAI_IMAGE_BENCHMARK_DIR:-"$PWD/results/image-warm-$run_id"}
[[ ! -e "$result_dir" ]] || { echo 'Error: benchmark destination must be new.' >&2; exit 2; }
mkdir -p -- "$result_dir"
result_dir=$(cd -- "$result_dir" && pwd)
image_id=$(podman image inspect --format '{{.Id}}' "${BONSAI_IMAGE:-localhost/bonsai2-27b:latest}")
container=''
cleanup() {
    stop_worker
    if [[ -n "$container" ]] && podman container exists "$container"; then
        podman logs "$container" > "$result_dir/$container-final.log" 2>&1 || true
        podman rm --force "$container" >/dev/null 2>&1 || true
    fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
python3 -B - "$result_dir" "$image_id" "$run_id" <<'PY'
import datetime,hashlib,json,pathlib,sys
root=pathlib.Path(sys.argv[1])
(root/'suite.json').write_text(json.dumps({'protocol':2,'image_id':sys.argv[2],'run_id':sys.argv[3],
    'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'cases_sha256':hashlib.sha256(pathlib.Path('tests/image-cases.json').read_bytes()).hexdigest(),
    'variants':['baseline','native','native-tiled','small-cpu'],
    'warmups_per_resolution':2,'measured_per_resolution':3,'quality_resolution':512},indent=2)+'\n')
PY
for variant in baseline native native-tiled small-cpu; do
    profile=staged
    encoder=native
    tiling=0
    budget=3500
    [[ "$variant" != baseline ]] || { profile=baseline; budget=0; }
    [[ "$variant" != native-tiled ]] || tiling=1
    [[ "$variant" != small-cpu ]] || encoder=small-cpu
    sequence_length=512
    [[ "$encoder" != small-cpu ]] || sequence_length=256
    container="image-warm-$run_id-$variant"
    export BONSAI_IMAGE="$image_id" BONSAI_MODEL_DIR="$model_dir"
    export BONSAI_IMAGE_ENABLED=1 BONSAI_IMAGE_LLM_ENABLED=0
    export BONSAI_IMAGE_PROFILE="$profile" BONSAI_IMAGE_ENCODER="$encoder"
    export BONSAI_IMAGE_ENGINE=reference-v1
    export BONSAI_IMAGE_VAE_TILING="$tiling" BONSAI_IMAGE_CUDA_BUDGET_MB="$budget"
    export BONSAI_IMAGE_CPU_THREADS=4 BONSAI_IMAGE_MAX_SEQUENCE_LENGTH="$sequence_length"
    export BONSAI_IMAGE_VAE_TILE_SIZE=256 BONSAI_IMAGE_WIDTH=512 BONSAI_IMAGE_HEIGHT=512
    export BONSAI_IMAGE_STEPS=4 BONSAI_IMAGE_SEED=42 BONSAI_IMAGE_GUIDANCE=1.0
    export BONSAI_CONTAINER_NAME="$container" BONSAI_BIND_ADDRESS=127.0.0.1
    export BONSAI_IMAGE_MCP_PORT=${BONSAI_IMAGE_MCP_PORT:-18081}
    export BONSAI_PORT=${BONSAI_PORT:-18080}
    ./run.sh > "$result_dir/$variant-startup.log" 2>&1
    run_worker timeout --signal=TERM --kill-after=20s 120 python3 -B - "$BONSAI_IMAGE_MCP_PORT" <<'PY'
import json,sys,time,urllib.request
url='http://127.0.0.1:'+sys.argv[1]+'/mcp'
for _ in range(110):
    try:
        request=urllib.request.Request(url,data=b'{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}',
            headers={'Content-Type':'application/json','Accept':'application/json, text/event-stream'})
        with urllib.request.urlopen(request,timeout=2) as response:
            reply=json.loads(response.read())
        if 'result' in reply:break
    except (OSError,ValueError):pass
    time.sleep(1)
else:raise SystemExit('Image MCP readiness timed out')
PY
    run_worker timeout --signal=TERM --kill-after=20s 900 python3 -B tests/benchmark-image.py \
        "http://127.0.0.1:$BONSAI_IMAGE_MCP_PORT/mcp" "$container" "$result_dir/$variant" \
        > "$result_dir/$variant-progress.log" 2>&1
    python3 -B tests/audit-image.py --require-warm "$result_dir/$variant" \
        > "$result_dir/$variant-audit.json"
    podman logs "$container" > "$result_dir/$variant-server-final.log" 2>&1
    podman rm --force "$container" >/dev/null
    container=''
    printf 'Completed warmed image timings and quality renders: %s\n' "$variant"
done
printf 'Warmed image evidence: %s\n' "$result_dir"
