#!/usr/bin/env bash
# WaveCut's conversion contains the Neutrino-2 weights, the Inkling 2 Mini
# Q8_0 vision tower, and Fermion Research's EAGLE-3 draft head.
readonly NEUTRINO_MODEL_FILE=Neutrino-2-ninferall-v4.ninfer
readonly NEUTRINO_MODEL_SHA=7f87b81ef348471c55a033166fcf6242f2014acf77c270e0988f799e39a8dcd1
readonly NEUTRINO_MODEL_REVISION=1961f0f291f4e2779f9689bb942ba7a5bc39d533
readonly NEUTRINO_REPO="https://huggingface.co/WaveCut/Neutrino-2-NInfer-all/resolve/$NEUTRINO_MODEL_REVISION"

download_neutrino_model() {
    local model_dir=$1 mode=${2:-reuse}
    download_missing_model "$NEUTRINO_REPO/$NEUTRINO_MODEL_FILE" "$model_dir/$NEUTRINO_MODEL_FILE" "$NEUTRINO_MODEL_SHA" "$mode" || return "$?"
    download_missing_model "$NEUTRINO_REPO/LICENSE.md" "$model_dir/Neutrino-2-LICENSE.md" 4262eb40b8a9ffd4d1fd6eb8eb60d029e65e7e130e3f2b60986e942373932537 "$mode" || return "$?"
    download_missing_model "$NEUTRINO_REPO/NOTICE" "$model_dir/Neutrino-2-NOTICE" 9eb94d53dd108104e5fc3dd38b28498f43f2bd4adbfdabb024d0e8b467e51bfe "$mode" || return "$?"
    download_missing_model "$NEUTRINO_REPO/LICENSE-APACHE-2.0.txt" "$model_dir/Neutrino-2-LICENSE-APACHE-2.0.txt" cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30 "$mode"
}
