#!/usr/bin/env bash
# Virtual test: paper compatibility checks for versions.yaml. See hack/virtual_test.py.
# Needs: helm (>= 3.12), python3 with PyYAML, network access to chart/image registries.
# kubeconform is downloaded into .out/virtual-test/bin when it is not on PATH; the kagent
# CLI into .out/bin (hack/fetch-kagent.sh).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${VIRTUAL_TEST_OUT:-$ROOT/.out/virtual-test}"
KUBECONFORM_VERSION="v0.8.0"

command -v helm >/dev/null || { echo "error: helm not found on PATH" >&2; exit 2; }
command -v python3 >/dev/null || { echo "error: python3 not found on PATH" >&2; exit 2; }
python3 -c 'import yaml' 2>/dev/null || {
  echo "error: python3 module 'yaml' missing (pip install pyyaml)" >&2; exit 2; }

KUBECONFORM="$(command -v kubeconform || true)"
if [ -z "$KUBECONFORM" ]; then
  KUBECONFORM="$OUT/bin/kubeconform"
  if [ ! -x "$KUBECONFORM" ]; then
    os="$(uname -s | tr '[:upper:]' '[:lower:]')"
    case "$(uname -m)" in
      x86_64 | amd64) arch=amd64 ;;
      arm64 | aarch64) arch=arm64 ;;
      *) echo "error: unsupported architecture $(uname -m)" >&2; exit 2 ;;
    esac
    mkdir -p "$OUT/bin"
    url="https://github.com/yannh/kubeconform/releases/download/${KUBECONFORM_VERSION}/kubeconform-${os}-${arch}.tar.gz"
    echo "downloading kubeconform ${KUBECONFORM_VERSION} into $OUT/bin" >&2
    curl -fsSL --retry 3 --max-time 120 "$url" | tar -xz -C "$OUT/bin" kubeconform
  fi
fi

# The kagent CLI, for the `kagent-install` check of the full profile (its --dry-run changes
# nothing and needs no cluster). If it cannot be fetched, that check is reported as skipped.
KAGENT="$("$ROOT/hack/fetch-kagent.sh" 2>/dev/null || true)"

exec python3 "$ROOT/hack/virtual_test.py" --out "$OUT" --kubeconform "$KUBECONFORM" --kagent "$KAGENT" "$@"
