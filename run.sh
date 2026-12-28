#!/usr/bin/env bash
set -euo pipefail

# Startup settings are validated before the explicit container command below.
project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
source "$project_dir/data/logging.sh"

gpu_device=
wsl_driver_mount=
image_output_mount=
image_mcp_binding=
mcp_enabled=0

prepare_model_cache() {
    # The writable cache holds downloaded models across container restarts.
    # Resolve relative paths against the caller's directory before changing directories.
    caller_dir=$PWD
    BONSAI_MODEL_DIR=${BONSAI_MODEL_DIR:-"$PWD/models"}
    mkdir -p -- "$BONSAI_MODEL_DIR"
    BONSAI_MODEL_DIR=$(cd -- "$BONSAI_MODEL_DIR" && pwd)
    cd -- "$project_dir"
}

validate_startup_settings() {
    # Context size must be an integer >= 512. Bonsai 2.5 supports medium and
    # xhigh, with xhigh as the model default. Startup also accepts low for
    # compatibility, which behaves close to xhigh. Startup rejects high.
    source data/config.sh
    BONSAI_CTX_SIZE=${BONSAI_CTX_SIZE:-$BONSAI_DEFAULT_CTX_SIZE}
    BONSAI_REASONING_EFFORT=${BONSAI_REASONING_EFFORT:-$BONSAI_DEFAULT_REASONING_EFFORT}
    # latest points to the last successful local build; use a versioned tag to pin it.
    BONSAI_IMAGE=${BONSAI_IMAGE:-localhost/bonsai2-27b:latest}
    source data/gpu/settings.sh
    validate_bonsai_settings
    python3 -B data/image/settings.py
    validate_decimal BONSAI_PORT "${BONSAI_PORT:-8080}" 1 65535
    # "all" publishes both address families. An explicit IP limits host access.
    BONSAI_BIND_ADDRESS=${BONSAI_BIND_ADDRESS:-all}
    host_publish_prefix=$(python3 -B tools/network.py binding "$BONSAI_BIND_ADDRESS") || exit 2
    BONSAI_CTX_SIZE=$((10#$BONSAI_CTX_SIZE))
    BONSAI_PORT=$((10#${BONSAI_PORT:-8080}))
    BONSAI_IMAGE_MCP_PORT=$((10#${BONSAI_IMAGE_MCP_PORT:-8081}))
    if [[ ${BONSAI_IMAGE_ENABLED:-1} == 1 || ( ${BONSAI_IMAGE_LLM_ENABLED:-1} == 1 && ${BONSAI_LLM_MODEL:-} == neutrino-2 ) ]]; then
        mcp_enabled=1
    fi
    if [[ "$mcp_enabled" == 1 ]] && (( BONSAI_PORT == BONSAI_IMAGE_MCP_PORT )); then
        bonsai_log ERROR 'API and MCP host ports must differ.'
        exit 2
    fi
}

select_container_image() {
    local image_status remote_image
    local remote_default=ghcr.io/teaalc/ai_bonsai27:latest
    bonsai_step image-selection "Checking the local image: $BONSAI_IMAGE"
    # Ask before downloading; an empty answer accepts the public project image.
    # Exit on engine errors or closed stdin rather than silently downloading.
    if podman image exists "$BONSAI_IMAGE"; then
        bonsai_log INFO "Using the locally available image: $BONSAI_IMAGE"
    else
        image_status=$?
        if [[ "$image_status" != 1 ]]; then
            bonsai_log ERROR "Cannot check local images (exit=$image_status). Check the Podman engine connection."
            exit "$image_status"
        fi
        printf 'Local image %s is missing.\nRemote image to download [%s]: ' "$BONSAI_IMAGE" "$remote_default" >&2
        if ! IFS= read -r remote_image; then
            bonsai_log ERROR "No download address confirmed. Enter an image reference or press Enter to accept the default."
            exit 2
        fi
        BONSAI_IMAGE=${remote_image:-$remote_default}
        if [[ "$BONSAI_IMAGE" == -* || "$BONSAI_IMAGE" == *[[:space:]]* ]]; then
            bonsai_log ERROR "The image reference must not start with '-' or contain whitespace."
            exit 2
        fi
        bonsai_step image-download "Pulling the confirmed image: $BONSAI_IMAGE"
        podman pull "$BONSAI_IMAGE"
    fi
}

configure_gpu_access() {
    bonsai_step gpu-routing "Choosing host GPU access for the container."
    # WSL2 provides CUDA through /dev/dxg and Windows driver libraries;
    # native Linux uses the already configured NVIDIA CDI device.
    if [[ -e /dev/dxg ]]; then
        if [[ ! -d /usr/lib/wsl/lib ]]; then
            echo 'Error: WSL driver directory is missing.' >&2
            exit 2
        fi
        bonsai_log INFO "Using WSL /dev/dxg and read-only /usr/lib/wsl driver mount."
        gpu_device=/dev/dxg
        wsl_driver_mount=/usr/lib/wsl:/usr/lib/wsl:ro
    else
        bonsai_log INFO "Using NVIDIA CDI; the selected engine must already have a GPU specification."
        gpu_device=nvidia.com/gpu=all
    fi
}

configure_service_arguments() {
    local output_dir container_output_dir
    # Empty optional mounts/bindings mean that Podman receives no such option.
    # Actual CUDA detection runs in the container before model downloads.
    if [[ "$mcp_enabled" == 1 ]]; then
        image_mcp_binding="$host_publish_prefix$BONSAI_IMAGE_MCP_PORT:$BONSAI_IMAGE_MCP_PORT"
    fi
    if [[ ${BONSAI_IMAGE_ENABLED:-1} == 1 ]]; then
        output_dir=${BONSAI_IMAGE_HOST_OUTPUT_DIR:-"$caller_dir/outputs"}
        [[ "$output_dir" == /* ]] || output_dir="$caller_dir/$output_dir"
        mkdir -p -- "$output_dir"
        output_dir=$(cd -- "$output_dir" && pwd)
        container_output_dir=${BONSAI_IMAGE_OUTPUT_DIR:-/outputs}
        if [[ "$container_output_dir" != /* || "$container_output_dir" == / || "$container_output_dir" == /models || "$container_output_dir" == /models/* ]]; then
            bonsai_log ERROR 'BONSAI_IMAGE_OUTPUT_DIR must be an absolute path outside /models.'
            exit 2
        fi
        image_output_mount="$output_dir:$container_output_dir:rw"
    fi
}

start_container() {
    local enabled_status=enabled disabled_status=disabled
    # Color only the status words on a terminal; redirected logs stay plain.
    if [[ -t 2 && -z ${NO_COLOR:-} ]]; then
        enabled_status=$'\033[32menabled\033[0m'
        disabled_status=$'\033[31mdisabled\033[0m'
    fi
    if [[ ${BONSAI_IMAGE_LLM_ENABLED:-1} == 1 ]]; then
        bonsai_log INFO "LLM: $enabled_status."
    else
        bonsai_log INFO "LLM: $disabled_status."
    fi
    if [[ ${BONSAI_IMAGE_ENABLED:-1} == 1 ]]; then
        bonsai_log INFO "Image model: $enabled_status."
    else
        bonsai_log INFO "Image model: $disabled_status."
    fi
    bonsai_step container-create "Creating ${BONSAI_CONTAINER_NAME:-bonsai2-27b}: image=$BONSAI_IMAGE; cache=$BONSAI_MODEL_DIR; API bind=$BONSAI_BIND_ADDRESS; port=$BONSAI_PORT; LLM=${BONSAI_IMAGE_LLM_ENABLED:-1}; image-generation=${BONSAI_IMAGE_ENABLED:-1}; context=$BONSAI_CTX_SIZE; reasoning=$BONSAI_REASONING_EFFORT."
    # Every forwarded setting is visible here. Empty optional image settings
    # select the container defaults; flags use 0/1. Conditional expansions below
    # each produce one complete option, or no argument when their value is empty.
    # Caller arguments follow the image unchanged, including spaces. The
    # entrypoint consumes a leading --experimental before forwarding the rest.
    podman run \
        -d \
        --pull=never \
        --name "${BONSAI_CONTAINER_NAME:-bonsai2-27b}" \
        --device "$gpu_device" \
        ${wsl_driver_mount:+"--volume=$wsl_driver_mount"} \
        ${image_output_mount:+"--volume=$image_output_mount"} \
        ${image_mcp_binding:+"--publish=$image_mcp_binding"} \
        --publish "$host_publish_prefix$BONSAI_PORT:8080" \
        -v "$BONSAI_MODEL_DIR:/models:rw" \
        -e "BONSAI_CTX_SIZE=$BONSAI_CTX_SIZE" \
        -e "BONSAI_LLM_MODEL=${BONSAI_LLM_MODEL:-$BONSAI_DEFAULT_LLM_MODEL}" \
        -e "BONSAI_GPU_BACKEND=${BONSAI_GPU_BACKEND:-}" \
        -e "BONSAI_REASONING_EFFORT=$BONSAI_REASONING_EFFORT" \
        -e "BONSAI_DOWNLOAD_WAIT_SECONDS=${BONSAI_DOWNLOAD_WAIT_SECONDS:-600}" \
        -e "BONSAI_DOWNLOAD_TIMEOUT=${BONSAI_DOWNLOAD_TIMEOUT:-3600}" \
        -e "BONSAI_IMAGE_ENABLED=${BONSAI_IMAGE_ENABLED:-1}" \
        -e "BONSAI_IMAGE_LLM_ENABLED=${BONSAI_IMAGE_LLM_ENABLED:-1}" \
        -e "BONSAI_IMAGE_ENGINE=${BONSAI_IMAGE_ENGINE:-}" \
        -e "BONSAI_IMAGE_PROFILE=${BONSAI_IMAGE_PROFILE:-}" \
        -e "BONSAI_IMAGE_ENCODER=${BONSAI_IMAGE_ENCODER:-}" \
        -e "BONSAI_IMAGE_WIDTH=${BONSAI_IMAGE_WIDTH:-}" \
        -e "BONSAI_IMAGE_HEIGHT=${BONSAI_IMAGE_HEIGHT:-}" \
        -e "BONSAI_IMAGE_STEPS=${BONSAI_IMAGE_STEPS:-}" \
        -e "BONSAI_IMAGE_SEED=${BONSAI_IMAGE_SEED:-}" \
        -e "BONSAI_IMAGE_GUIDANCE=${BONSAI_IMAGE_GUIDANCE:-}" \
        -e "BONSAI_IMAGE_MAX_SEQUENCE_LENGTH=${BONSAI_IMAGE_MAX_SEQUENCE_LENGTH:-}" \
        -e "BONSAI_IMAGE_VAE_TILING=${BONSAI_IMAGE_VAE_TILING:-0}" \
        -e "BONSAI_IMAGE_VAE_TILE_SIZE=${BONSAI_IMAGE_VAE_TILE_SIZE:-}" \
        -e "BONSAI_IMAGE_CPU_THREADS=${BONSAI_IMAGE_CPU_THREADS:-}" \
        -e "BONSAI_IMAGE_CUDA_BUDGET_MB=${BONSAI_IMAGE_CUDA_BUDGET_MB:-}" \
        -e "BONSAI_IMAGE_DOWNLOAD_WAIT_SECONDS=${BONSAI_IMAGE_DOWNLOAD_WAIT_SECONDS:-}" \
        -e "BONSAI_IMAGE_DOWNLOAD_TIMEOUT=${BONSAI_IMAGE_DOWNLOAD_TIMEOUT:-}" \
        -e "BONSAI_IMAGE_MCP_PORT=${BONSAI_IMAGE_MCP_PORT:-8081}" \
        -e "BONSAI_IMAGE_LLM_PORT=${BONSAI_IMAGE_LLM_PORT:-8082}" \
        -e "BONSAI_IMAGE_REQUEST_TIMEOUT=${BONSAI_IMAGE_REQUEST_TIMEOUT:-}" \
        -e "BONSAI_IMAGE_MODEL_DIR=${BONSAI_IMAGE_MODEL_DIR:-/models}" \
        -e "BONSAI_IMAGE_SAVE_OUTPUTS=${BONSAI_IMAGE_SAVE_OUTPUTS:-0}" \
        -e "BONSAI_IMAGE_OUTPUT_DIR=${BONSAI_IMAGE_OUTPUT_DIR:-/outputs}" \
        --security-opt label=disable \
        "$BONSAI_IMAGE" \
        "$@"

    python3 -B tools/network.py urls "$BONSAI_BIND_ADDRESS" "$BONSAI_PORT" "$mcp_enabled" "$BONSAI_IMAGE_MCP_PORT"
    bonsai_log INFO "Container created. Follow startup with: podman logs -f ${BONSAI_CONTAINER_NAME:-bonsai2-27b}"
}

main() {
    if [[ ${1:-} == --help || ${1:-} == -h ]]; then
        cat <<'EOF'
Usage: ./run.sh [--experimental] [server arguments...]

  --experimental  Use Bonsai-Inference P01.1 on Blackwell (SM120).
                  Put this flag before any server arguments.
                  Ampere and Ada use their standard server.
  -h, --help      Show this help and exit.

Set BONSAI_LLM_MODEL=neutrino-2 to select Neutrino-2.
Run ./run.sh without options to start the standard Bonsai server. The container's
startup log reports the selected mode and engine.
EOF
        return
    fi

    bonsai_init_logging run
    bonsai_step configuration "Reading options and validating prerequisites."
    prepare_model_cache
    validate_startup_settings
    select_container_image
    configure_gpu_access
    configure_service_arguments
    start_container "$@"
}

main "$@"
