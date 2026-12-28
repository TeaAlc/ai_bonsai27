#!/usr/bin/env bash
# settings.sh is copied next to config.sh inside the image.
settings_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
if [[ -f "$settings_dir/config.sh" ]]; then
    source "$settings_dir/config.sh"
else
    source "$settings_dir/../config.sh"
fi

# Reject oversized decimal strings before Bash arithmetic can wrap.
validate_decimal() {
    local name=$1 value=$2 minimum=$3 maximum=$4
    if [[ ! "$value" =~ ^[0-9]+$ || ${#value} -gt 9 ]]; then
        echo "Error: $name must be an integer from $minimum to $maximum." >&2
        return 2
    fi
    if (( 10#$value < minimum || 10#$value > maximum )); then
        echo "Error: $name must be an integer from $minimum to $maximum." >&2
        return 2
    fi
}

validate_llm_model() {
    case "${BONSAI_LLM_MODEL:-$BONSAI_DEFAULT_LLM_MODEL}" in
        bonsai2-27b|neutrino-2) ;;
        *) echo 'Error: BONSAI_LLM_MODEL must be bonsai2-27b or neutrino-2.' >&2; return 2 ;;
    esac
}

validate_bonsai_settings() {
    local max_context=262144
    validate_llm_model || return
    if [[ ${BONSAI_IMAGE_LLM_ENABLED:-1} == 1 && ${BONSAI_LLM_MODEL:-} == neutrino-2 ]]; then
        max_context=131072
        if [[ ${BONSAI_EXPERIMENTAL:-0} == 1 ]]; then
            echo 'Error: --experimental is a Bonsai backend option.' >&2
            return 2
        fi
    fi
    validate_decimal BONSAI_CTX_SIZE "${BONSAI_CTX_SIZE:-$BONSAI_DEFAULT_CTX_SIZE}" 512 "$max_context" || return
    validate_decimal BONSAI_DOWNLOAD_WAIT_SECONDS "${BONSAI_DOWNLOAD_WAIT_SECONDS:-$BONSAI_DEFAULT_DOWNLOAD_WAIT_SECONDS}" 1 86400 || return
    validate_decimal BONSAI_DOWNLOAD_TIMEOUT "${BONSAI_DOWNLOAD_TIMEOUT:-$BONSAI_DEFAULT_DOWNLOAD_TIMEOUT}" 1 86400 || return
    case "${BONSAI_REASONING_EFFORT:-$BONSAI_DEFAULT_REASONING_EFFORT}" in
        low|medium|xhigh) ;;
        *) echo 'Error: BONSAI_REASONING_EFFORT must be low, medium, or xhigh.' >&2; return 2 ;;
    esac
    case "${BONSAI_GPU_BACKEND:-}" in
        ''|blackwell|ampere-ada) ;;
        *) echo 'Error: BONSAI_GPU_BACKEND must be blackwell or ampere-ada, or empty for detection.' >&2; return 2 ;;
    esac
}
