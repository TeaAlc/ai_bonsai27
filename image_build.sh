#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/data/logging.sh"
bonsai_init_logging build
bonsai_step configuration "Reading options and validating prerequisites."
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
requested_tmpdir=${TMPDIR:-}
export TMPDIR=${requested_tmpdir:-/tmp/bonsai27}
source tools/project.sh
source tools/backend-artifacts.sh
# Preserve prepared source runtimes by default. Explicit flags require them;
# --published-only intentionally builds only the two original bundles.
ada_source=auto
ada_profile=ada
blackwell_source=auto
blackwell_profile=blackwell
published_only=false
model_variant=ptq1_0
for option in "$@"; do
    case "$option" in
        --ada-source) ada_source=true; ada_profile=ada ;;
        --ada-reasoning-source) ada_source=true; ada_profile=ada-reasoning ;;
        --blackwell-source) blackwell_source=true ;;
        --bonsai-inference) blackwell_source=true; blackwell_profile=bonsai-inference ;;
        --published-only) published_only=true ;;
        --pq2) model_variant=pq2_0 ;;
        *) echo 'Usage: image_build.sh [--ada-source | --ada-reasoning-source] [--blackwell-source | --bonsai-inference] [--published-only] [--pq2]' >&2; exit 2 ;;
    esac
done
if [[ "$published_only" == true ]]; then
    ada_source=false
    blackwell_source=false
fi
if [[ "$blackwell_profile" == bonsai-inference && ( "$published_only" == true || "$model_variant" != ptq1_0 ) ]]; then
    echo 'Error: Bonsai-Inference requires the SM120 source runtime and PTQ1_0 model.' >&2
    exit 2
fi
bonsai_step project-lock "Waiting for the checkout lock."
lock_project
# Resolve automatic inclusion only after preparation/build operations finish.
# Recover a complete previous tree when an interrupted replacement left none.
for backend in ada-source ada-reasoning-source blackwell-source bonsai-inference-source blackwell ampere-ada; do
    source_dir="data/backends/$backend/runtime"
    if [[ ! -d "$source_dir" && -d "$source_dir.previous" ]]; then
        mv -- "$source_dir.previous" "$source_dir"
    fi
done
if [[ "$ada_source" == auto ]]; then
    ada_source=false
    [[ ! -d data/backends/ada-source/runtime ]] || ada_source=true
fi
if [[ "$blackwell_source" == auto ]]; then
    blackwell_source=false
    [[ ! -d data/backends/blackwell-source/runtime ]] || blackwell_source=true
fi
experimental_sm120=false
if [[ "$published_only" == false && "$blackwell_profile" == blackwell && "$model_variant" == ptq1_0
      && -d data/backends/bonsai-inference-source/runtime ]]; then
    experimental_sm120=true
fi
bonsai_step version "Calculating the image version with semrel."
version=$(./tools/version.sh)
revision=$(git rev-parse HEAD)
dirty=false
[[ -z $(git status --porcelain --untracked-files=normal) ]] || dirty=true
if [[ -n ${BONSAI_RELEASE_REVISION:-} ]]; then
    [[ "$revision" == "$BONSAI_RELEASE_REVISION" && "$version" == "$BONSAI_RELEASE_VERSION" && "$dirty" == false ]] \
        || { echo 'Error: release source/version changed before the build.' >&2; exit 2; }
fi

# The snapshot and one image-layer spool must fit together in TMPDIR. This
# matters on WSL hosts where /tmp is a small RAM filesystem. Keep the checkout
# lock acquired above when the build's temporary files move to another filesystem.
bonsai_step temporary-space "Checking space for backend snapshots and image-layer temporary files."
fallback_tmpdir=
if [[ -z "$requested_tmpdir" ]]; then
    fallback_tmpdir="$PWD/results/build-tmp"
fi
TMPDIR=$(python3 -B - "$TMPDIR" "$fallback_tmpdir" "$ada_source" "$blackwell_source" "$ada_profile" "$blackwell_profile" "$experimental_sm120" <<'PYSPACE'
import sys
from pathlib import Path
import shutil

tmpdir, fallback, ada, blackwell, ada_profile, blackwell_profile, experimental = sys.argv[1:]
names = ['blackwell', 'ampere-ada']
if ada == 'true':
    names.append(ada_profile + '-source')
if blackwell == 'true':
    names.append(blackwell_profile + '-source')
if experimental == 'true':
    names.append('bonsai-inference-source')
sizes = []
for name in names:
    runtime = Path('data/backends') / name / 'runtime'
    sizes.append(sum(path.stat().st_size for path in runtime.rglob('*') if path.is_file()))
required = sum(sizes) + max(sizes, default=0) + 256 * 1024 * 1024
available = shutil.disk_usage(tmpdir).free
if available < required and fallback:
    print(f'Temporary space: {tmpdir} has only {available / 2**30:.2f} GiB free; trying {fallback}.', file=sys.stderr)
    Path(fallback).mkdir(parents=True, exist_ok=True)
    tmpdir = fallback
    available = shutil.disk_usage(tmpdir).free
if available < required:
    raise SystemExit(f'Error: {tmpdir} requires approximately {required / 2**30:.2f} GiB free; only {available / 2**30:.2f} GiB available. Free up space or set TMPDIR to a larger filesystem.')
print(f'Temporary space: {tmpdir} has {available / 2**30:.2f} GiB free; approximately {required / 2**30:.2f} GiB required.', file=sys.stderr)
print(tmpdir)
PYSPACE
)

# Build an immutable snapshot. Clean builds use committed files; development
# builds overlay local files and are recorded as dirty, publishable with their dirty label.
bonsai_step source-snapshot "Snapshotting project sources."
staging=$(mktemp -d "$TMPDIR/build.XXXXXX")
trap 'rm -rf -- "$staging"' EXIT
git archive "$revision" | tar -x -C "$staging"
if [[ "$dirty" == true ]]; then
    python3 -B - "$staging" <<'PY'
import pathlib, shutil, subprocess, sys
root = pathlib.Path(sys.argv[1])
files = subprocess.check_output(['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard']).split(b'\0')
for name in files:
    if not name: continue
    path = pathlib.Path(name.decode())
    target = root / path
    if path.is_file():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    elif target.exists(): target.unlink()
PY
fi

# Snapshot and verify all backend files against the pinned manifest identity.
bonsai_step backend-verification "Snapshotting and verifying both pinned backends."
for backend in blackwell ampere-ada; do
    source_dir="data/backends/$backend/runtime"
    [[ -d "$source_dir" ]] || { echo "Error: missing $backend; run prepare.sh." >&2; exit 2; }
    mkdir -p "$staging/data/backends/$backend"
    cp -a --reflink=auto "$source_dir" "$staging/data/backends/$backend/runtime"
    actual=$(python3 -B "$staging/tools/verify-backend.py" "$staging/data/backends/$backend/runtime")
    expected=$BLACKWELL_MANIFEST_SHA
    [[ "$backend" != ampere-ada ]] || expected=$AMPERE_ADA_MANIFEST_SHA
    [[ "$actual" == "$expected" ]] || { echo "Error: unpinned $backend manifest." >&2; exit 2; }
done
# Verify each architecture-specific runtime without modifying published bundles.
for backend in ada blackwell; do
    destination="$staging/data/backends/$backend-source/runtime"
    mkdir -p "$destination"
    enabled=$ada_source
    [[ "$backend" != blackwell ]] || enabled=$blackwell_source
    if [[ "$enabled" == true ]]; then
        selected_profile=$blackwell_profile
        [[ "$backend" != ada ]] || selected_profile=$ada_profile
        source_dir="data/backends/$selected_profile-source/runtime"
        [[ -f "$source_dir/SHA256SUMS" ]] \
            || { echo "Error: missing $backend source backend; run tools/build-$selected_profile-backend.sh." >&2; exit 2; }
        bonsai_log INFO "Including the specialized $backend runtime."
        python3 -B "$staging/tools/verify-source.py" "$source_dir" "$selected_profile"
        cp -a --reflink=auto "$source_dir/." "$destination/"
        python3 -B "$staging/tools/verify-source.py" "$destination" "$selected_profile"
    fi
done
# Keep the experimental runtime alongside the normal Blackwell runtime.
experimental_path=data/backends/bonsai-inference-source/runtime
mkdir -p "$staging/$experimental_path"
experimental_image_args=()
if [[ "$experimental_sm120" == true ]]; then
    bonsai_log INFO 'Including experimental Bonsai-Inference P01.1 for SM120.'
    cp -a --reflink=auto "$experimental_path/." "$staging/$experimental_path/"
    python3 -B "$staging/tools/verify-source.py" "$staging/$experimental_path" bonsai-inference --required-patches-only
    experimental_image_args+=(--label 'io.bonsai.backend.experimental.sm120=p01.1')
fi
# Resolve model pins from the same frozen sources that go into the image.
BONSAI_MODEL_VARIANT=$model_variant source "$staging/data/models/download.sh"
image_repository=localhost/bonsai2-27b
[[ "$model_variant" != pq2_0 ]] || image_repository=localhost/bonsai2-27b-pq2-0
receipt=results/last-build.json
if [[ "$blackwell_profile" == bonsai-inference ]]; then
    image_repository=localhost/bonsai-inference
    receipt=results/last-bonsai-inference-build.json
fi
ada_image_profile=none
[[ "$ada_source" != true ]] || ada_image_profile=$ada_profile
blackwell_image_args=()
if [[ "$blackwell_profile" == bonsai-inference ]]; then
    blackwell_image_args+=(
        --build-arg "BONSAI_BLACKWELL_PROFILE=$blackwell_profile"
        --label "io.bonsai.backend.blackwell-profile=$blackwell_profile"
    )
fi
image="$image_repository:$version"
source "$staging/data/neutrino/model.sh"
echo "Building $image from Git revision $revision (dirty=$dirty)"
bonsai_step image-build "Building $image and latest (revision=$revision; dirty=$dirty)."
podman build --tag "$image" --tag "$image_repository:latest" \
    --build-arg "BONSAI_MODEL_VARIANT=$model_variant" \
    --build-arg "BONSAI_MODEL_FILE=$MODEL_FILE" \
    "${blackwell_image_args[@]}" \
    "${experimental_image_args[@]}" \
    --label "io.bonsai.model.variant=$model_variant" \
    --label "io.bonsai.model.file=$MODEL_FILE" \
    --label "io.bonsai.model.revision=$MODEL_REVISION" \
    --label "io.bonsai.model.sha256=$MODEL_SHA" \
    --label "io.bonsai.neutrino.file=$NEUTRINO_MODEL_FILE" \
    --label "io.bonsai.neutrino.revision=$NEUTRINO_MODEL_REVISION" \
    --label "io.bonsai.neutrino.sha256=$NEUTRINO_MODEL_SHA" \
    --label "org.opencontainers.image.version=$version" \
    --label "org.opencontainers.image.revision=$revision" \
    --label "io.bonsai.git.dirty=$dirty" \
    --label "io.bonsai.backend.ada-profile=$ada_image_profile" \
    --label 'org.opencontainers.image.source=https://github.com/TeaAlc/ai_bonsai27' \
    --file "$staging/Containerfile" "$staging"
bonsai_step build-receipt "Inspecting the built image and recording package inventory."
podman image inspect "$image" > "$staging/image.json"
image_id=$(python3 -B -c 'import json,sys; print(json.load(open(sys.argv[1]))[0]["Id"])' "$staging/image.json")
podman run --rm --entrypoint dpkg-query "$image_id" -W > "$staging/packages.txt"
podman run --rm --entrypoint /opt/bonsai/image-env/bin/python "$image_id" -B -m pip freeze > "$staging/image-python-packages.txt"
mkdir -p results
python3 -B "$staging/tools/build-receipt.py" "$staging" "$version" "$revision" "$dirty" "$receipt"
printf 'Built %s and latest; receipt: %s\n' "$image" "$receipt"
