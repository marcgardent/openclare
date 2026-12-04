#!/bin/sh
# The module built with threads (docs/WEB_REMESH.md, "Threads"): the remesh
# in WebAssembly with the atomics of wasm, its threads run by Workers of the
# host on one shared memory. The standard library is built again with
# atomics, which only a nightly compiler does: RUSTC_BOOTSTRAP lets the stable
# one do it, the same compiler as the module without threads. Writes
# target/wasm-threads/openclare_wasm_threads.wasm.
set -eu
cd "$(dirname "$0")/.."
exports="__wasm_init_tls __tls_size __tls_align __tls_base __stack_pointer"
flags="-C target-feature=+atomics,+bulk-memory,+mutable-globals"
flags="$flags -C link-arg=--shared-memory -C link-arg=--import-memory -C link-arg=--max-memory=4294967296"
for name in $exports; do
    flags="$flags -C link-arg=--export=$name"
done
RUSTC_BOOTSTRAP=1 RUSTFLAGS="$flags" cargo build --profile wasm -p openclare-wasm \
    --target wasm32-unknown-unknown -Z build-std=panic_abort,std --target-dir target/wasm-threads "$@"
cp target/wasm-threads/wasm32-unknown-unknown/wasm/openclare_wasm.wasm target/wasm-threads/openclare_wasm_threads.wasm
echo "written: target/wasm-threads/openclare_wasm_threads.wasm"
