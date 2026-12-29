#!/bin/sh
# Writes <file>.br and <file>.gz next to each given .wasm and checks that both unpack to the same bytes.
# See web/wasm-compression.htaccess. Needs gzip and brotli.
set -eu
[ $# -gt 0 ] || { echo "Usage: compress-wasm.sh FILE.wasm..." >&2; exit 2; }
for f in "$@"; do
  brotli -q 11 -f -o "$f.br" "$f"
  gzip -9 -n -c "$f" > "$f.gz"
  brotli -d -c "$f.br" | cmp - "$f"
  gzip -d -c "$f.gz" | cmp - "$f"
  wc -c "$f" "$f.br" "$f.gz"
done
