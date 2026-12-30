#!/bin/sh
# AtlasSOC globe preview (Task 1033): builds the shared core as WebAssembly into web/AtlasSOC/globe/.
# Separate from build-web.sh: the normal page and its atlassoc.wasm are not touched.
set -eu
cd "$(dirname "$0")/.."
rustup target list --installed | grep -q '^wasm32-unknown-unknown$' || rustup target add wasm32-unknown-unknown
cargo build --locked --release -p threat-atlas-web --target wasm32-unknown-unknown
# Old compressed copies would be sent to visitors instead of the new build. New ones: scripts/compress-wasm.sh.
rm -f web/AtlasSOC/globe/atlassoc-globe.wasm.br web/AtlasSOC/globe/atlassoc-globe.wasm.gz
cp target/wasm32-unknown-unknown/release/threat_atlas_web.wasm web/AtlasSOC/globe/atlassoc-globe.wasm
shasum -a 256 web/AtlasSOC/globe/*
