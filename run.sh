#!/usr/bin/env bash
set -euo pipefail

# Shared state is assembled by main in startup order. Arrays preserve each
# engine argument, including environment values and paths containing spaces.
project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
source "$project_dir/data/logging.sh"

declare -a gpu_args=() image_environment_args=() image_storage_args=()
declare -a port_args=() service_endpoints=()

prepare_model_cache() {
    # The writable cache holds downloaded models across container restarts.
    # Resolve relative paths against the caller's directory before changing directories.
    caller_dir=$PWD
    model_dir=${BONSAI_MODEL_DIR:-"$PWD"}
    mkdir -p -- "$model_dir"
    model_dir=$(cd -- "$model_dir" && pwd)
    cd -- "$project_dir"
}

validate_startup_settings() {
    local octet
    local -a address_octets
    # Context size must be an integer >= 512. Reasoning values accepted by the
    # official Bonsai 2 chat template: low, medium, xhigh. xhigh is the model
    # default; medium gives shorter reasoning. low is accepted but may behave
    # much like xhigh. high is not accepted by this model.
    source data/config.sh
    ctx_size=${BONSAI_CTX_SIZE:-$BONSAI_DEFAULT_CTX_SIZE}
    reasoning_effort=${BONSAI_REASONING_EFFORT:-$BONSAI_DEFAULT_REASONING_EFFORT}
    # latest points to the last successful local build; use a versioned tag to pin it.
    image=${BONSAI_IMAGE:-localhost/bonsai2-27b:latest}
    source data/gpu/settings.sh
    validate_bonsai_settings
    python3 -B data/image/settings.py
    validate_decimal BONSAI_PORT "${BONSAI_PORT:-8080}" 1 65535
    # Publish on all IPv4 interfaces by default. Set 127.0.0.1 for local-only
    # access, or a specific host IPv4 address to select one network interface.
    bind_address=${BONSAI_BIND_ADDRESS:-0.0.0.0}
    if [[ ! "$bind_address" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]]; then
        bonsai_log ERROR "BONSAI_BIND_ADDRESS must be an IPv4 address."
        exit 2
    fi
    IFS=. read -r -a address_octets <<< "$bind_address"
    for octet in "${address_octets[@]}"; do
        validate_decimal BONSAI_BIND_ADDRESS "$octet" 0 255
    done
    ctx_size=$((10#$ctx_size))
    port=$((10#${BONSAI_PORT:-8080}))
    image_port=$((10#${BONSAI_IMAGE_MCP_PORT:-8081}))
    if [[ ${BONSAI_IMAGE_ENABLED:-0} == 1 ]] && (( port == image_port )); then
        bonsai_log ERROR 'API and image MCP host ports must differ.'
        exit 2
    fi
}

select_container_image() {
    local image_status remote_image
    local remote_default=ghcr.io/teaalc/ai_bonsai27:latest
    bonsai_step image-selection "Checking the local image: $image"
    # Ask before downloading; an empty answer accepts the public project image.
    # Exit on engine errors or closed stdin rather than silently downloading.
    if podman image exists "$image"; then
        bonsai_log INFO "Using the locally available image: $image"
    else
        image_status=$?
        if [[ "$image_status" != 1 ]]; then
            bonsai_log ERROR "Cannot check local images (exit=$image_status). Check the Podman engine connection."
            exit "$image_status"
        fi
        printf 'Local image %s is missing.\nRemote image to download [%s]: ' "$image" "$remote_default" >&2
        if ! IFS= read -r remote_image; then
            bonsai_log ERROR "No download address confirmed. Enter an image reference or press Enter to accept the default."
            exit 2
        fi
        image=${remote_image:-$remote_default}
        if [[ "$image" == -* || "$image" == *[[:space:]]* ]]; then
            bonsai_log ERROR "The image reference must not start with '-' or contain whitespace."
            exit 2
        fi
        bonsai_step image-download "Pulling the confirmed image: $image"
        podman pull "$image"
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
        gpu_args=(--device /dev/dxg -v /usr/lib/wsl:/usr/lib/wsl:ro)
    else
        bonsai_log INFO "Using NVIDIA CDI; the selected engine must already have a GPU specification."
        gpu_args=(--device nvidia.com/gpu=all)
    fi
}

configure_service_arguments() {
    local image_variable output_dir container_output_dir
    # Publish service endpoints and forward image settings as literal values.
    # Actual CUDA detection runs in the container before model downloads.
    image_environment_args=()
    image_storage_args=()
    port_args=()
    service_endpoints=()
    if [[ ${BONSAI_IMAGE_LLM_ENABLED:-1} == 1 || ${BONSAI_IMAGE_ENABLED:-0} == 1 ]]; then
        port_args+=(-p "$bind_address:$port:8080")
        service_endpoints+=("API=http://$bind_address:$port")
    fi
    while IFS= read -r image_variable; do
        image_environment_args+=(-e "$image_variable=${!image_variable}")
    done < <(compgen -e BONSAI_IMAGE_ || true)
    if [[ ${BONSAI_IMAGE_ENABLED:-0} == 1 ]]; then
        validate_decimal BONSAI_IMAGE_MCP_PORT "${BONSAI_IMAGE_MCP_PORT:-8081}" 1 65535
        output_dir=${BONSAI_IMAGE_HOST_OUTPUT_DIR:-"$caller_dir/outputs"}
        [[ "$output_dir" == /* ]] || output_dir="$caller_dir/$output_dir"
        mkdir -p -- "$output_dir"
        output_dir=$(cd -- "$output_dir" && pwd)
        container_output_dir=${BONSAI_IMAGE_OUTPUT_DIR:-/outputs}
        if [[ "$container_output_dir" != /* || "$container_output_dir" == / || "$container_output_dir" == /models || "$container_output_dir" == /models/* ]]; then
            bonsai_log ERROR 'BONSAI_IMAGE_OUTPUT_DIR must be an absolute path outside /models.'
            exit 2
        fi
        port_args+=(-p "$bind_address:$image_port:$image_port")
        image_storage_args+=(-v "$output_dir:$container_output_dir:rw")
        service_endpoints+=("MCP=http://$bind_address:$image_port/mcp")
    fi
}

start_container() {
    bonsai_step container-create "Creating ${BONSAI_CONTAINER_NAME:-bonsai2-27b}: image=$image; cache=$model_dir; ${service_endpoints[*]}; LLM=${BONSAI_IMAGE_LLM_ENABLED:-1}; image-generation=${BONSAI_IMAGE_ENABLED:-0}; context=$ctx_size; reasoning=$reasoning_effort."
    # Engine options precede the image; caller arguments follow it unchanged.
    podman run \
        -d \
        --pull=never \
        --name "${BONSAI_CONTAINER_NAME:-bonsai2-27b}" \
        "${gpu_args[@]}" \
        "${image_environment_args[@]}" \
        "${image_storage_args[@]}" \
        "${port_args[@]}" \
        -v "$model_dir:/models:rw" \
        -e "BONSAI_CTX_SIZE=$ctx_size" \
        -e "BONSAI_GPU_BACKEND=${BONSAI_GPU_BACKEND:-}" \
        -e "BONSAI_REASONING_EFFORT=$reasoning_effort" \
        -e "BONSAI_DOWNLOAD_WAIT_SECONDS=${BONSAI_DOWNLOAD_WAIT_SECONDS:-600}" \
        -e "BONSAI_DOWNLOAD_TIMEOUT=${BONSAI_DOWNLOAD_TIMEOUT:-3600}" \
        --security-opt label=disable \
        "$image" \
        "$@"

    bonsai_log INFO "Container created. Follow startup with: podman logs -f ${BONSAI_CONTAINER_NAME:-bonsai2-27b}"
}

main() {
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
