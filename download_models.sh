#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/data/logging.sh"
bonsai_init_logging download_models
bonsai_step configuration "Reading options and validating prerequisites."
# Verify/repair applies to selected pinned artifacts, never custom model files.
mode=reuse
case "${1:-}" in
    '') ;;
    --verify) mode=verify; shift ;;
    --repair) mode=repair; shift ;;
    --help|-h)
        echo 'Usage: BONSAI_MODEL_DIR=/path/to/models ./download_models.sh [--verify|--repair]'
        echo 'BONSAI_LLM_MODEL=bonsai2-27b (default) or neutrino-2 selects the LLM.'
        echo 'BONSAI_MODEL_VARIANT=ptq1_0 (default) or pq2_0 selects the pinned model.'
        echo 'Default cache: ./models in the caller directory.'
        echo 'Both LLM/vision and image artifacts are selected by default.'
        echo 'BONSAI_IMAGE_ENABLED=0 skips images; BONSAI_IMAGE_LLM_ENABLED=0 skips LLM/vision.'
        echo 'BONSAI_IMAGE_ENCODER=native (default) or small-cpu selects image artifacts.'
        echo 'Default: reuse readable nonempty files; --verify hashes without downloading.'
        echo '--repair replaces damaged pinned files only after a verified download.'
        exit 0 ;;
    *) echo 'Error: unknown option. Use --help.' >&2; exit 2 ;;
esac
(( $# == 0 )) || { echo 'Error: unexpected arguments.' >&2; exit 2; }
case "${BONSAI_IMAGE_ENABLED:-1}:${BONSAI_IMAGE_LLM_ENABLED:-1}" in
    1:1|1:0|0:1) ;;
    *) bonsai_log ERROR 'Enable flags must be 0 or 1, with at least one service enabled.'; exit 2 ;;
esac
model_dir=${BONSAI_MODEL_DIR:-"$PWD/models"}
mkdir -p -- "$model_dir"
model_dir=$(cd -- "$model_dir" && pwd)
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
source "$script_dir/data/gpu/settings.sh"
validate_llm_model
source "$script_dir/data/models/download.sh"
# Validate image selection before starting any downloads.
if [[ ${BONSAI_IMAGE_ENABLED:-1} == 1 ]]; then
    image_artifacts=$(python3 -B "$script_dir/data/image/model_cache.py" "${BONSAI_IMAGE_ENCODER:-native}")
fi
if [[ ${BONSAI_IMAGE_LLM_ENABLED:-1} == 1 ]]; then
    if [[ ${BONSAI_LLM_MODEL:-$BONSAI_DEFAULT_LLM_MODEL} == neutrino-2 ]]; then
        source "$script_dir/data/neutrino/model.sh"
        bonsai_step language-model "Preparing Neutrino-2 with Inkling vision and EAGLE-3 draft (mode=$mode)."
        download_neutrino_model "$model_dir" "$mode"
    else
        bonsai_step language-model "Preparing $model_dir/$MODEL_FILE (mode=$mode)."
        download_missing_model "$MODEL_REPO/$MODEL_FILE" "$model_dir/$MODEL_FILE" "$MODEL_SHA" "$mode"
        bonsai_step vision-model "Preparing $model_dir/$VISION_FILE (mode=$mode)."
        download_missing_model "$VISION_REPO/$VISION_FILE" "$model_dir/$VISION_FILE" "$VISION_SHA" "$mode"
    fi
fi
if [[ ${BONSAI_IMAGE_ENABLED:-1} == 1 ]]; then
    bonsai_step image-models "Preparing image weights, encoder, VAE, tokenizers and licenses (mode=$mode)."
    while IFS=$'\t' read -r filename checksum url; do
        BONSAI_DOWNLOAD_WAIT_SECONDS=${BONSAI_IMAGE_DOWNLOAD_WAIT_SECONDS:-${BONSAI_DOWNLOAD_WAIT_SECONDS:-600}} \
        BONSAI_DOWNLOAD_TIMEOUT=${BONSAI_IMAGE_DOWNLOAD_TIMEOUT:-${BONSAI_DOWNLOAD_TIMEOUT:-3600}} \
            download_missing_model "$url" "$model_dir/$filename" "$checksum" "$mode"
    done <<< "$image_artifacts"
fi
echo "Models ready in $model_dir"
