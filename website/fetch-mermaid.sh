#!/usr/bin/env bash
# Fetch the pinned Mermaid bundle into the git-ignored .out/, so that the site serves it
# itself instead of loading an unpinned copy from a CDN in the reader's browser (the
# theme's default). The npm tarball is checked against the registry's sha512 before
# anything is taken out of it.
set -euo pipefail
MERMAID_VERSION=11.17.2
MERMAID_SHA512=V6K3C8EBdEsPFZXSKMJe6ppQOENxuHARr9GvHX4hh47lAbhMRD9qf4oEK7LoaRQxULMa80/qt5gHO73aCleBBg==

cd "$(dirname "${BASH_SOURCE[0]}")/.."
dest=.out/docs-vendor
target="$dest/mermaid.min.js"
stamp="$dest/mermaid.version"
if [ -f "$target" ] && [ "$(cat "$stamp" 2>/dev/null)" = "$MERMAID_VERSION" ]; then
  exit 0
fi
mkdir -p "$dest"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
curl -fsSL --retry 3 -o "$tmp/mermaid.tgz" \
  "https://registry.npmjs.org/mermaid/-/mermaid-$MERMAID_VERSION.tgz"
got="$(openssl dgst -sha512 -binary "$tmp/mermaid.tgz" | openssl base64 -A)"
if [ "$got" != "$MERMAID_SHA512" ]; then
  echo "error: mermaid-$MERMAID_VERSION.tgz does not have the pinned sha512" >&2
  exit 1
fi
tar -xzf "$tmp/mermaid.tgz" -C "$tmp" package/dist/mermaid.min.js
mv "$tmp/package/dist/mermaid.min.js" "$target"
echo "$MERMAID_VERSION" > "$stamp"
echo "mermaid $MERMAID_VERSION -> $target"
