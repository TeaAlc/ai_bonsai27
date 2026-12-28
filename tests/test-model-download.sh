#!/usr/bin/env bash
set -euo pipefail
repo_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
source "$repo_dir/data/models/download.sh"

# Model selection must preserve the default pins and independent bundle origin.
[[ "$MODEL_FILE" == Ternary-Bonsai-2.5-27B-PTQ1_0-mtp.gguf ]]
BONSAI_MODEL_VARIANT=pq2_0 bash -c '
    set -euo pipefail
    source "$1/data/models/download.sh"
    [[ "$MODEL_FILE" == Ternary-Bonsai-2.5-27B-PQ2_0-mtp.gguf ]]
    [[ "$MODEL_REVISION" == 28a7093cc25bc151cc2b284c5570f12ce343fdcf ]]
    [[ "$MODEL_SHA" == ededc9fc0a8a6a8dd30914d107b2d2ce7674d789f1d05a1a481f240609aa6c23 ]]
    [[ "$MODEL_REPO" == https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF/* ]]
    [[ "$BACKEND_REPO" == https://huggingface.co/sudoingx/* ]]
' test "$repo_dir"
if BONSAI_MODEL_VARIANT=invalid bash -c 'set -e; source "$1/data/models/download.sh"' test "$repo_dir"; then
    echo 'Error: invalid model variant was accepted.' >&2
    exit 1
fi

# Small fixtures exercise the real locking, checksum, and atomic rename logic
# without downloading multi-gigabyte models. Only the HTTP transfer is mocked.
mkdir -p /tmp/bonsai27
work_dir=$(mktemp -d /tmp/bonsai27/model-test.XXXXXX)
trap 'rm -rf -- "$work_dir"' EXIT
printf 'model fixture\n' > "$work_dir/source"
expected_sha=$(sha256sum "$work_dir/source")
expected_sha=${expected_sha%% *}
export fixture_source="$work_dir/source" fixture_calls="$work_dir/calls"
mkdir "$work_dir/bin"
# Simulate the reported filesystem failure. Downloads must not invoke flock.
cat > "$work_dir/bin/flock" <<'SH'
#!/usr/bin/env bash
echo 'flock: 9: Function not implemented' >&2
exit 1
SH
cat > "$work_dir/bin/curl" <<'SH'
#!/usr/bin/env bash
set -euo pipefail
echo called >> "$fixture_calls"
while (( $# )); do
    if [[ "$1" == --output ]]; then
        cp "$fixture_source" "$2"
        exit 0
    fi
    shift
done
exit 2
SH
chmod +x "$work_dir/bin/curl" "$work_dir/bin/flock"
export PATH="$work_dir/bin:$PATH"

destination="$work_dir/cache/model.gguf"
download_missing_model fixture "$destination" "$expected_sha"
cmp "$fixture_source" "$destination"
[[ ! -e "$destination.part" ]]
[[ ! -d "$destination.lock.d" ]]
download_missing_model fixture "$destination" "$expected_sha"
[[ $(wc -l < "$fixture_calls") == 1 ]]

# Failed integrity checks must not publish an invalid model or leave bad data.
if download_missing_model fixture "$work_dir/bad.gguf" "${expected_sha//?/0}"; then
    echo 'Error: invalid checksum was accepted.' >&2
    exit 1
fi
[[ ! -e "$work_dir/bad.gguf" && ! -e "$work_dir/bad.gguf.part" ]]
[[ ! -d "$work_dir/bad.gguf.lock.d" ]]

# Concurrent starts must share a single completed download.
download_missing_model fixture "$work_dir/shared.gguf" "$expected_sha" &
first_pid=$!
download_missing_model fixture "$work_dir/shared.gguf" "$expected_sha" &
second_pid=$!
wait "$first_pid"
wait "$second_pid"
[[ $(wc -l < "$fixture_calls") == 3 ]]
cmp "$fixture_source" "$work_dir/shared.gguf"
[[ ! -d "$work_dir/shared.gguf.lock.d" ]]

# An existing lock must prevent transfer until its owner releases it.
mkdir "$work_dir/wait.gguf.lock.d"
(sleep 1; rmdir "$work_dir/wait.gguf.lock.d") &
lock_owner=$!
download_missing_model fixture "$work_dir/wait.gguf" "$expected_sha"
wait "$lock_owner"
[[ $(wc -l < "$fixture_calls") == 4 ]]

# Host LLM-only downloads must find an existing cache relative to the caller's directory.
export BONSAI_IMAGE_ENABLED=0
mkdir "$work_dir/existing"
printf cached > "$work_dir/existing/$MODEL_FILE"
printf cached > "$work_dir/existing/$VISION_FILE"
printf cached > "$work_dir/existing/Ternary-Bonsai-2.5-27B-PQ2_0-mtp.gguf"
(cd "$work_dir/existing" && BONSAI_MODEL_DIR=. "$repo_dir/download_models.sh")
(cd "$work_dir" && BONSAI_MODEL_DIR=existing "$repo_dir/download_models.sh")
(cd "$work_dir" && BONSAI_MODEL_VARIANT=pq2_0 BONSAI_MODEL_DIR=existing "$repo_dir/download_models.sh")
mkdir "$work_dir/models"
cp "$work_dir/existing/$MODEL_FILE" "$work_dir/existing/$VISION_FILE" "$work_dir/models/"
(cd "$work_dir" && unset BONSAI_MODEL_DIR && "$repo_dir/download_models.sh")
[[ $(wc -l < "$fixture_calls") == 4 ]]
unset BONSAI_IMAGE_ENABLED
echo 'Passed model download, reuse, integrity, concurrency, and directory checks.'

# A disappearing lock after EEXIST is retried, not reported as a permission error.
mkdir() {
    if [[ "$*" == *race.gguf.lock.d* && ! -e "$work_dir/race-injected" ]]; then
        touch "$work_dir/race-injected"
        return 1
    fi
    command mkdir "$@"
}
download_missing_model fixture "$work_dir/race.gguf" "$expected_sha"
unset -f mkdir

# Verify never modifies corrupted existing files; repair publishes only valid data.
printf damaged > "$work_dir/repair.gguf"
if download_missing_model fixture "$work_dir/repair.gguf" "$expected_sha" verify; then exit 1; fi
[[ $(cat "$work_dir/repair.gguf") == damaged ]]
download_missing_model fixture "$work_dir/repair.gguf" "$expected_sha" repair
cmp "$fixture_source" "$work_dir/repair.gguf"
download_missing_model fixture "$work_dir/repair.gguf" "$expected_sha" verify

# Complete partial downloads are published without HTTP, even offline.
cp "$fixture_source" "$work_dir/complete.gguf.part"
calls_before=$(wc -l < "$fixture_calls")
download_missing_model fixture "$work_dir/complete.gguf" "$expected_sha"
[[ $(wc -l < "$fixture_calls") == "$calls_before" ]]

# A crashed owner's lock is never stolen, and an active owner can time out safely.
mkdir "$work_dir/stale.gguf.lock.d"
if BONSAI_DOWNLOAD_WAIT_SECONDS=1 download_missing_model fixture "$work_dir/stale.gguf" "$expected_sha"; then exit 1; fi
[[ -d "$work_dir/stale.gguf.lock.d" ]]
rmdir "$work_dir/stale.gguf.lock.d"
echo 'Passed release race, explicit cache verification/repair, complete partial reuse, and conservative lock timeout.'

# Exercise the host image workflow using the real shared helper and a tiny
# isolated manifest. Only curl is mocked; no production pins are changed.
fixture_repo="$work_dir/image-host"
mkdir -p "$fixture_repo/data/models" "$fixture_repo/data/image" "$fixture_repo/data/gpu" \
    "$fixture_repo/data/neutrino" "$fixture_repo/models"
cp "$repo_dir/download_models.sh" "$fixture_repo/"
cp "$repo_dir/data/logging.sh" "$repo_dir/data/config.sh" "$fixture_repo/data/"
cp "$repo_dir/data/gpu/settings.sh" "$fixture_repo/data/gpu/"
cp "$repo_dir/data/neutrino/model.sh" "$fixture_repo/data/neutrino/"
cp "$repo_dir/data/models/download.sh" "$fixture_repo/data/models/"
cp "$repo_dir/data/image/model_cache.py" "$fixture_repo/data/image/"
cp "$work_dir/existing/$MODEL_FILE" "$work_dir/existing/$VISION_FILE" "$fixture_repo/models/"
python3 -B - "$fixture_repo" "$expected_sha" <<'PY'
import json, sys
from pathlib import Path
root = Path(sys.argv[1])
items = [('native', 'native/LICENSE'),
         ('native', 'native/text_encoder-hqq-4bit/qmodel.pt'),
         ('native', 'native/transformer-gemlite-int2/state_dict.pt'),
         ('native', 'native/vae/diffusion_pytorch_model.safetensors'),
         ('small', 'small/encoder.safetensors'),
         ('adapter', 'adapter/adapter.safetensors')]
(root / 'data/image/models.json').write_text(json.dumps([
    dict(group=group, path=path, sha256=sys.argv[2], url='https://fixture.invalid/' + path)
    for group, path in items]))
PY
calls_before=$(wc -l < "$fixture_calls")
(cd "$fixture_repo" && unset BONSAI_MODEL_DIR BONSAI_IMAGE_ENABLED BONSAI_IMAGE_LLM_ENABLED && ./download_models.sh)
[[ $(wc -l < "$fixture_calls") == $((calls_before + 4)) ]]
[[ -s "$fixture_repo/models/Bonsai-Image-4B-native--text_encoder-hqq-4bit--qmodel.pt" ]]
[[ -s "$fixture_repo/models/Bonsai-Image-4B-native--vae--diffusion_pytorch_model.safetensors" ]]
(cd "$fixture_repo" && BONSAI_IMAGE_LLM_ENABLED=0 ./download_models.sh --verify)
[[ $(wc -l < "$fixture_calls") == $((calls_before + 4)) ]]
printf damaged > "$fixture_repo/models/Bonsai-Image-4B-native--vae--diffusion_pytorch_model.safetensors"
if (cd "$fixture_repo" && BONSAI_IMAGE_LLM_ENABLED=0 ./download_models.sh --verify); then
    echo 'Error: image cache verification accepted corruption.' >&2
    exit 1
fi
(cd "$fixture_repo" && BONSAI_IMAGE_LLM_ENABLED=0 ./download_models.sh --repair)
[[ $(wc -l < "$fixture_calls") == $((calls_before + 5)) ]]
(cd "$fixture_repo" && BONSAI_MODEL_DIR='small cache' BONSAI_IMAGE_LLM_ENABLED=0 BONSAI_IMAGE_ENCODER=small-cpu ./download_models.sh)
[[ $(wc -l < "$fixture_calls") == $((calls_before + 10)) ]]
[[ -s "$fixture_repo/small cache/Bonsai-Image-4B-small--encoder.safetensors" ]]
[[ -s "$fixture_repo/small cache/Bonsai-Image-4B-adapter--adapter.safetensors" ]]
[[ ! -e "$fixture_repo/small cache/Bonsai-Image-4B-native--text_encoder-hqq-4bit--qmodel.pt" ]]
[[ ! -e "$fixture_repo/small cache/$MODEL_FILE" ]]
if (cd "$fixture_repo" && BONSAI_IMAGE_ENCODER=invalid ./download_models.sh); then exit 1; fi
if (cd "$fixture_repo" && BONSAI_IMAGE_ENABLED=0 BONSAI_IMAGE_LLM_ENABLED=0 ./download_models.sh); then exit 1; fi
[[ $(wc -l < "$fixture_calls") == $((calls_before + 10)) ]]
echo 'Passed combined/image-only downloads, shared manifests, encoder selection, verification and repair.'

# The prefetch selector reuses the four Neutrino artifacts independently of
# the Bonsai and image files. Explicit verification still checks their pins.
neutrino_cache="$fixture_repo/neutrino cache"
mkdir "$neutrino_cache"
for filename in Neutrino-2-ninferall-v4.ninfer Neutrino-2-LICENSE.md \
    Neutrino-2-NOTICE Neutrino-2-LICENSE-APACHE-2.0.txt; do
    printf fixture > "$neutrino_cache/$filename"
done
(cd "$fixture_repo" && BONSAI_MODEL_DIR='neutrino cache' BONSAI_LLM_MODEL=neutrino-2 \
    BONSAI_IMAGE_ENABLED=0 ./download_models.sh)
if (cd "$fixture_repo" && BONSAI_MODEL_DIR='neutrino cache' BONSAI_LLM_MODEL=neutrino-2 \
    BONSAI_IMAGE_ENABLED=0 ./download_models.sh --verify); then exit 1; fi
[[ $(wc -l < "$fixture_calls") == $((calls_before + 10)) ]]
echo 'Passed Neutrino-2 cache selection and pin verification.'
