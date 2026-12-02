#!/usr/bin/env bash
# Compile an allowlisted native backend inside the pinned compiler image.
set -euo pipefail
profile=${1:?Expected ada, blackwell, ada-reasoning or bonsai-inference}
case "$profile" in ada|blackwell|ada-reasoning|bonsai-inference) ;; *) echo 'Error: unknown backend profile.' >&2; exit 2 ;; esac
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends cmake ninja-build g++ git ca-certificates python3
# Check real driver access before compiling. WSL driver paths are injected by
# the host preparation script. Runtime validation must use the real driver.
architecture=$(python3 -B /tools/backend_profile.py "$profile" architecture)
python3 -B /tools/check-build-cuda.py
ui_options=()
if [[ "$profile" == bonsai-inference ]]; then
    ui_options=(-DLLAMA_USE_PREBUILT_UI=OFF)
fi
cmake -S /work/source -B /work/build -G Ninja \
    -DCMAKE_BUILD_TYPE=Release -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES="$architecture" \
    -DGGML_CUDA_FA=ON -DGGML_CUDA_FA_ALL_QUANTS=OFF -DGGML_CUDA_GRAPHS=ON \
    -DLLAMA_CURL=OFF -DLLAMA_BUILD_UI=OFF "${ui_options[@]}" -DGGML_NATIVE=OFF \
    -DGGML_AVX2=ON -DGGML_FMA=ON -DGGML_F16C=ON
cmake --build /work/build --target llama-server test-backend-ops -j "$BONSAI_BUILD_JOBS"
# Experimental controls require executable tests with an actual pinned vocabulary.
# Calling the test without a vocabulary skips the added cases and is insufficient.
if python3 -B - <<'PY_CHECK'
import json
from pathlib import Path
path = Path('/work/applied-patches.json')
patches = json.loads(path.read_text()) if path.exists() else []
raise SystemExit(0 if any(p['name'] == 'reasoning-controls' for p in patches) else 1)
PY_CHECK
then
    cmake --build /work/build --target test-reasoning-budget -j "$BONSAI_BUILD_JOBS"
    LD_LIBRARY_PATH="/work/build/bin:${LD_LIBRARY_PATH:-}" \
        /work/build/bin/test-reasoning-budget /work/source/models/ggml-vocab-qwen35.gguf \
        2>&1 | tee /work/reasoning-controls-tests.log
fi
python3 -B /tools/package-backend.py /work "$profile"
