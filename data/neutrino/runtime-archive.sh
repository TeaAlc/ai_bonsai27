#!/usr/bin/env bash
# Install the pinned upstream CUDA 12/13 distribution in the build stage.
set -euo pipefail

release=2026-12-28.5
archive=ninfer-linux-x64-cuda12.9-13.4-3ff0b839e9cf
checksum=ff5c689f45dc600d93876dbc388561a9e91c8b7f69af339080ffb1ed053c05cd
bundle="/tmp/$archive.tar.zst"
curl --fail --location --retry 4 --connect-timeout 30 \
    "https://github.com/iamwavecut/ninfer-all/releases/download/$release/$archive.tar.zst.001" \
    --output "$bundle"
printf '%s  %s\n' "$checksum" "$bundle" | sha256sum --check
mkdir -p /runtime
tar --zstd -xf "$bundle" --strip-components=1 -C /runtime
rm -- "$bundle"
(cd /runtime && sha256sum --check --quiet SHA256SUMS.txt)
