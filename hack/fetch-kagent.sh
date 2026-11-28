#!/usr/bin/env bash
# Prints the path of the kagent CLI at the version pinned in versions.yaml
# (components.kagent.cli), downloading it into .out/bin when it is not there and checking
# its SHA-256. Nothing is installed system-wide. Used by hack/deploy-kagent.sh and by the
# virtual test (check `kagent-install`).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BIN_DIR="${KAGENT_BIN_DIR:-$ROOT/.out/bin}"

os="$(uname -s | tr '[:upper:]' '[:lower:]')"
case "$(uname -m)" in
  x86_64 | amd64) arch=amd64 ;;
  arm64 | aarch64) arch=arm64 ;;
  *) echo "error: unsupported architecture $(uname -m)" >&2; exit 2 ;;
esac
platform="${os}-${arch}"

read -r version want < <(python3 - "$ROOT/versions.yaml" "$platform" <<'PY'
import sys, yaml
cli = yaml.safe_load(open(sys.argv[1]))["components"]["kagent"]["cli"]
print(cli["version"], cli["sha256"].get(sys.argv[2], "-"))
PY
)
[ "$want" != "-" ] || { echo "error: no kagent CLI checksum pinned for $platform" >&2; exit 2; }

dest="$BIN_DIR/kagent-${version}-${platform}"
sha() { if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1; }
if [ ! -x "$dest" ] || [ "$(sha "$dest")" != "$want" ]; then
  mkdir -p "$BIN_DIR"
  url="https://github.com/kagent-dev/kagent/releases/download/v${version}/kagent-${platform}"
  echo "downloading kagent CLI ${version} for ${platform} into $BIN_DIR" >&2
  curl -fsSL --retry 3 --max-time 900 -o "$dest.tmp" "$url"
  got="$(sha "$dest.tmp")"
  [ "$got" = "$want" ] || { rm -f "$dest.tmp"; echo "error: checksum mismatch for $url: $got" >&2; exit 2; }
  chmod +x "$dest.tmp"; mv "$dest.tmp" "$dest"
fi
echo "$dest"
