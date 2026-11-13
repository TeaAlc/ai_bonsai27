#!/usr/bin/env bash
# Experimental SM89 build of the newer pinned Prism source and reasoning controls.
set -euo pipefail
exec bash "$(dirname -- "${BASH_SOURCE[0]}")/build-native-backend.sh" ada-reasoning "$@"
