#!/bin/sh
# From the repository root, pass the path to the Mbed TLS 3.6.6 sources.
set -eu
M=${1:?Mbed TLS 3.6.6 source directory required}
grep -q '"3.6.6"' "$M/include/mbedtls/build_info.h"
"${ZIG:-zig}" cc -O3 -target wasm32-wasi -mexec-model=reactor -DNDEBUG \
  '-DMBEDTLS_CONFIG_FILE="tls_config.h"' -Ivendor -I"$M/include" \
  vendor/display.c "$M/library/md.c" "$M/library/sha256.c" "$M/library/pkcs5.c" \
  "$M/library/platform_util.c" "$M/library/constant_time.c" -Wl,--export=buffer \
  -Wl,--export=derive -Wl,--strip-all -o vendor/display.wasm
