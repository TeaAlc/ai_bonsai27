#!/usr/bin/env bash
# Install the private userspace used by the upstream server.
set -euo pipefail

# The launcher locates its backend relative to /proc/self/exe. Keep the
# private Debian loader alongside it and use matching libraries in Ubuntu.
gcc_libraries=/usr/lib/x86_64-linux-gnu
cp -L "$gcc_libraries/ld-linux-x86-64.so.2" /runtime/
mkdir -p /runtime/lib /runtime/system-licenses
for soname in libc.so.6 libm.so.6 libdl.so.2 libpthread.so.0 librt.so.1 \
    libgcc_s.so.1 libstdc++.so.6 libz.so.1; do
    cp -L "$gcc_libraries/$soname" /runtime/lib/
done
for package in libc6 libgcc-s1 libstdc++6 zlib1g; do
    cp -L "/usr/share/doc/$package/copyright" "/runtime/system-licenses/$package"
done
/runtime/ld-linux-x86-64.so.2 --library-path /runtime/lib /runtime/ninfer-serve --version
