#!/bin/bash
# Called by make only when Cargo is absent. Keep the toolchain inside ignored build output.
set -euo pipefail

if [[ $(uname -sm) != "Darwin arm64" ]]; then
    echo "The desktop build requires an Apple Silicon Mac." >&2
    exit 1
fi

if command -v cargo >/dev/null && cargo --version && cargo fmt --version; then
    exit 0
fi

root="$PWD/desktop/src-tauri/target/tools"
if [[ ${CARGO_HOME:-} != "$root/cargo" || ${RUSTUP_HOME:-} != "$root/rustup" ]]; then
    echo "Install stable Rust with Cargo and rustfmt, then retry." >&2
    exit 1
fi

echo "Installing project-local Rust under $root. Your shell profile will stay unchanged."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$work"
curl -q -fsSL --proto '=https' -o rustup-init \
    https://static.rust-lang.org/rustup/archive/1.29.4/aarch64-apple-darwin/rustup-init
echo '217d1f3386b158fa54c14e234bf59b060abfb955d511e2603e94ace0467796f8  rustup-init' | shasum -a 256 -c -
chmod +x rustup-init
./rustup-init -y --no-modify-path --default-toolchain stable --profile minimal --component rustfmt
