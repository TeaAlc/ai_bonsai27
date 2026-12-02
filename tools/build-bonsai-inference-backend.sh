#!/usr/bin/env bash
# Build the pinned Bonsai-Inference SM120 runtime without creating an image.
set -euo pipefail
exec "$(dirname -- "${BASH_SOURCE[0]}")/build-native-backend.sh" bonsai-inference "$@"
