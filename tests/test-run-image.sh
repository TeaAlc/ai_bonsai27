#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
mkdir -p /tmp/bonsai27
work=$(mktemp -d /tmp/bonsai27/run-image-test.XXXXXX)
trap 'rm -rf -- "$work"' EXIT
mkdir -p "$work/bin" "$work/models"

# Mock only the container engine; exercise the real startup script and stdin.
cat > "$work/bin/podman" <<'MOCK'
#!/usr/bin/env bash
set -euo pipefail
printf '%s\n' "$@" >> "$RUN_TEST_TRACE"
case "$1" in
    image) exit "${RUN_TEST_EXISTS:-0}" ;;
    pull) exit "${RUN_TEST_PULL:-0}" ;;
    run) printf 'fixture-container-id\n'; exit "${RUN_TEST_RUN:-0}" ;;
    *) exit 99 ;;
esac
MOCK
chmod +x "$work/bin/podman"
export PATH="$work/bin:$PATH" BONSAI_MODEL_DIR="$work/models"
export RUN_TEST_TRACE="$work/trace"
unset BONSAI_IMAGE BONSAI_BIND_ADDRESS BONSAI_PORT

run_case() {
    local expected=$1 input=$2
    : > "$RUN_TEST_TRACE"
    local status=0
    bash ./run.sh --log-verbose <<< "$input" > "$work/out" 2> "$work/err" || status=$?
    [[ "$status" == "$expected" ]]
}

# Cached images start without prompting or pulling and preserve server arguments.
export RUN_TEST_EXISTS=0
run_case 0 ''
rg -q 'LLM: enabled\.' "$work/err"
rg -q 'Image model: enabled\.' "$work/err"
! rg -q '^pull$' "$RUN_TEST_TRACE"
! rg -q 'Remote image to download' "$work/err"
rg -q '^--pull=never$' "$RUN_TEST_TRACE"
rg -q '^--log-verbose$' "$RUN_TEST_TRACE"

# The image entrypoint consumes the leading mode flag. Server arguments keep
# their order and boundaries in both the direct and supervised service modes.
: > "$RUN_TEST_TRACE"
bash ./run.sh --experimental --alias 'model name with spaces' > "$work/out" 2> "$work/err"
mapfile -t image_args < <(tail -n 4 "$RUN_TEST_TRACE")
[[ ${image_args[0]} == localhost/bonsai2-27b:latest && ${image_args[1]} == --experimental && ${image_args[2]} == --alias ]]
[[ ${image_args[3]} == 'model name with spaces' ]]

# Explicit opt-out preserves the direct LLM-only mode.
export BONSAI_IMAGE_ENABLED=0
run_case 0 ''
rg -q 'LLM: enabled\.' "$work/err"
rg -q 'Image model: disabled\.' "$work/err"
! rg -q '^--publish=' "$RUN_TEST_TRACE"
export BONSAI_LLM_MODEL=neutrino-2
run_case 0 ''
rg -q '^BONSAI_LLM_MODEL=neutrino-2$' "$RUN_TEST_TRACE"
rg -q '^--publish=8081:8081$' "$RUN_TEST_TRACE"
rg -q -F 'http://[::1]:8081/mcp' "$work/out"
! rg -q ':/outputs:rw$' "$RUN_TEST_TRACE"
export BONSAI_CTX_SIZE=131073
run_case 2 ''
! rg -q '^run$' "$RUN_TEST_TRACE"
unset BONSAI_CTX_SIZE BONSAI_LLM_MODEL
unset BONSAI_IMAGE_ENABLED

# Default LAN access, explicit local-only binding, and a selected interface.
run_case 0 ''
rg -q '^8080:8080$' "$RUN_TEST_TRACE"
export BONSAI_BIND_ADDRESS=127.0.0.1 BONSAI_PORT=18080
run_case 0 ''
rg -q '^127\.0\.0\.1:18080:8080$' "$RUN_TEST_TRACE"
export BONSAI_BIND_ADDRESS=192.168.178.35
run_case 0 ''
rg -q '^192\.168\.178\.35:18080:8080$' "$RUN_TEST_TRACE"
export BONSAI_BIND_ADDRESS=:: BONSAI_PORT=18080
run_case 0 ''
rg -q '^\[::\]:18080:8080$' "$RUN_TEST_TRACE"
rg -q -F 'http://[::1]:18080/v1' "$work/out"
export BONSAI_BIND_ADDRESS=2001:db8::1
run_case 0 ''
rg -q -F 'http://[2001:db8::1]:18080/v1' "$work/out"
for invalid in 'host' '0.0.0.0:8080' '256.1.1.1' '1.2.3' '1.2.3.4 extra'; do
    export BONSAI_BIND_ADDRESS="$invalid"
    run_case 2 ''
    ! rg -q '^run$|^pull$' "$RUN_TEST_TRACE"
done
unset BONSAI_BIND_ADDRESS BONSAI_PORT

# Enter accepts GHCR, while a supplied address selects another registry/tag.
export RUN_TEST_EXISTS=1
run_case 0 ''
rg -q 'Remote image to download \[ghcr.io/teaalc/ai_bonsai27:latest\]' "$work/err"
[[ $(rg -c '^ghcr.io/teaalc/ai_bonsai27:latest$' "$RUN_TEST_TRACE") == 2 ]]
run_case 0 'registry.example.org/team/bonsai:2.0.0'
[[ $(rg -c '^registry.example.org/team/bonsai:2.0.0$' "$RUN_TEST_TRACE") == 2 ]]

# A failed pull must prevent creation; engine failures must not trigger a pull.
export RUN_TEST_PULL=17
run_case 17 ''
! rg -q '^run$' "$RUN_TEST_TRACE"
rg -q '\[image-download\].*exit=17' "$work/err"
unset RUN_TEST_PULL
export RUN_TEST_EXISTS=125
run_case 125 ''
! rg -q '^pull$|^run$' "$RUN_TEST_TRACE"

# EOF and malformed references cannot authorize or initiate a download.
export RUN_TEST_EXISTS=1
: > "$RUN_TEST_TRACE"
status=0
bash ./run.sh < /dev/null > "$work/out" 2> "$work/err" || status=$?
[[ "$status" == 2 ]]
! rg -q '^pull$|^run$' "$RUN_TEST_TRACE"
for invalid in '--all-tags' 'registry.example.org/image extra'; do
    run_case 2 "$invalid"
    ! rg -q '^pull$|^run$' "$RUN_TEST_TRACE"
done

# Image-only mode forwards values as one argument and publishes REST and MCP.
export RUN_TEST_EXISTS=0 BONSAI_IMAGE_ENABLED=1 BONSAI_IMAGE_LLM_ENABLED=0
export BONSAI_IMAGE_MCP_PORT=18081 BONSAI_IMAGE_OUTPUT_DIR='/outputs with spaces' BONSAI_IMAGE_HOST_OUTPUT_DIR="$work/output with spaces"
run_case 0 ''
rg -q 'LLM: disabled\.' "$work/err"
rg -q 'Image model: enabled\.' "$work/err"
rg -q '^BONSAI_IMAGE_OUTPUT_DIR=/outputs with spaces$' "$RUN_TEST_TRACE"
rg -q -F -- "$work/output with spaces:/outputs with spaces:rw" "$RUN_TEST_TRACE"
rg -q '^--publish=18081:18081$' "$RUN_TEST_TRACE"
rg -q '^8080:8080$' "$RUN_TEST_TRACE"
export BONSAI_IMAGE_LLM_ENABLED=1
run_case 0 ''
rg -q 'LLM: enabled\.' "$work/err"
rg -q 'Image model: enabled\.' "$work/err"
export BONSAI_PORT=18081
run_case 2 ''
! rg -q '^run$' "$RUN_TEST_TRACE"
unset BONSAI_PORT
export BONSAI_IMAGE_MCP_PORT=8080
run_case 2 ''
! rg -q '^run$' "$RUN_TEST_TRACE"
export BONSAI_IMAGE_MCP_PORT=8081 BONSAI_IMAGE_ENABLED=0 BONSAI_IMAGE_LLM_ENABLED=0
run_case 2 ''
! rg -q '^run$' "$RUN_TEST_TRACE"
unset BONSAI_IMAGE_ENABLED BONSAI_IMAGE_LLM_ENABLED BONSAI_IMAGE_MCP_PORT BONSAI_IMAGE_OUTPUT_DIR BONSAI_IMAGE_HOST_OUTPUT_DIR

# Unset optional settings are explicitly empty; internal control variables must
# never leak through an automatic environment-prefix forwarding mechanism.
export BONSAI_IMAGE_SUPERVISED=1 BONSAI_IMAGE_STEPS='' BONSAI_IMAGE_CUDA_BUDGET_MB=0
run_case 0 ''
rg -q '^BONSAI_IMAGE_STEPS=$' "$RUN_TEST_TRACE"
rg -q '^BONSAI_IMAGE_ENGINE=$' "$RUN_TEST_TRACE"
rg -q '^BONSAI_IMAGE_CUDA_BUDGET_MB=0$' "$RUN_TEST_TRACE"
rg -q '^BONSAI_IMAGE_ENABLED=1$' "$RUN_TEST_TRACE"
! rg -q '^BONSAI_IMAGE_SUPERVISED=' "$RUN_TEST_TRACE"
unset BONSAI_IMAGE_SUPERVISED BONSAI_IMAGE_STEPS BONSAI_IMAGE_CUDA_BUDGET_MB

# Refactoring must preserve caller-relative mounts and argument boundaries.
repository=$PWD
: > "$RUN_TEST_TRACE"
(
    cd -- "$work"
    BONSAI_MODEL_DIR='relative models' BONSAI_IMAGE_ENABLED=1 \
    BONSAI_IMAGE_LLM_ENABLED=0 BONSAI_IMAGE_HOST_OUTPUT_DIR='relative outputs' \
    bash "$repository/run.sh" --alias 'model name with spaces' > "$work/out" 2> "$work/err"
)
rg -q -F -- "$work/relative models:/models:rw" "$RUN_TEST_TRACE"
rg -q -F -- "$work/relative outputs:/outputs:rw" "$RUN_TEST_TRACE"
rg -q '^model name with spaces$' "$RUN_TEST_TRACE"
[[ -d "$work/relative models" && -d "$work/relative outputs" ]]

# With no override, the default cache is models/ in the caller directory.
: > "$RUN_TEST_TRACE"
(
    cd -- "$work"
    unset BONSAI_MODEL_DIR
    bash "$repository/run.sh" > "$work/out" 2> "$work/err"
)
rg -q -F -- "$work/models:/models:rw" "$RUN_TEST_TRACE"

# A failed container creation preserves the engine status and cannot log success.
export RUN_TEST_RUN=23
run_case 23 ''
! rg -q 'Container created' "$work/err"
! rg -q 'Published endpoints' "$work/out"
unset RUN_TEST_RUN

# Exercise the native Linux and WSL device branches regardless of this host.
# Only device filesystem probes are substituted; startup and publish arguments
# remain the production code. Both branches must publish identical host ports.
mkdir -p "$work/platform" "$work/wsl/lib"
ln -s "$repository/data" "$work/platform/data"
ln -s "$repository/tools" "$work/platform/tools"
sed -e "s|/dev/dxg|$work/dxg|g" \
    -e "s|/usr/lib/wsl|$work/wsl|g" "$repository/run.sh" > "$work/platform/run.sh"
for platform in linux wsl; do
    rm -f "$work/dxg"
    [[ "$platform" != wsl ]] || touch "$work/dxg"
    : > "$RUN_TEST_TRACE"
    bash "$work/platform/run.sh" > "$work/out" 2> "$work/err"
    rg -q '^8080:8080$' "$RUN_TEST_TRACE"
    rg -q '^--publish=8081:8081$' "$RUN_TEST_TRACE"
    rg -q -F 'http://[::1]:8080/v1' "$work/out"
    rg -q -F 'http://[::1]:8081/mcp' "$work/out"
    if [[ "$platform" == linux ]]; then
        rg -q '^nvidia.com/gpu=all$' "$RUN_TEST_TRACE"
        ! rg -q -F "$work/wsl:$work/wsl:ro" "$RUN_TEST_TRACE"
    else
        rg -q -F "$work/dxg" "$RUN_TEST_TRACE"
        rg -q -F -- "--volume=$work/wsl:$work/wsl:ro" "$RUN_TEST_TRACE"
    fi
done

echo 'Passed local/remote image selection, service modes, port validation, argument forwarding, and failure handling.'
