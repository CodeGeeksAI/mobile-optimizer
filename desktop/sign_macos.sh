#!/usr/bin/env bash
# Run only on an ephemeral macOS runner with an imported Developer ID certificate.
set -euo pipefail
umask 077
: "${APPLE_SIGNING_IDENTITY:?}" "${APPLE_API_KEY_ID:?}" "${APPLE_API_ISSUER:?}" "${APPLE_API_KEY_P8:?}"
[[ $APPLE_SIGNING_IDENTITY == "Developer ID Application: "* ]] || exit 1
app="desktop/src-tauri/target/release/bundle/macos/Mobile Optimizer.app"
python="$app/Contents/Resources/engine/runtime/bin/python3.13"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
printf '%s' "$APPLE_API_KEY_P8" > "$work/key.p8"
unset APPLE_API_KEY_P8

for target in "$python" "$app"; do
  codesign --force --timestamp --options runtime --sign "$APPLE_SIGNING_IDENTITY" "$target"
  codesign --verify --strict "$target"
done
ditto -c -k --keepParent "$app" "$work/upload.zip"
xcrun notarytool submit "$work/upload.zip" --wait \
  --key "$work/key.p8" --key-id "$APPLE_API_KEY_ID" --issuer "$APPLE_API_ISSUER"
xcrun stapler staple "$app"
xcrun stapler validate "$app"
spctl --assess --type execute "$app"
