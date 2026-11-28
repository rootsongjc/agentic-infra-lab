#!/usr/bin/env bash
# make verify PROFILE=local: check every layer of the running Local option
# (hack/local/verify.py). The OpenSandbox SDK it needs goes into a virtual environment
# in .out/local/venv, never into the system Python.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
[ -f "$KUBECONFIG" ] || die "no kubeconfig; run: make bootstrap PROFILE=local"
VENV="$OUT/venv"
want="opensandbox==$(ver components/opensandbox/chart/version) pyyaml pillow httpx"
if [ ! -x "$VENV/bin/python" ] || [ "$(cat "$VENV/.requirements" 2>/dev/null)" != "$want" ]; then
  log "preparing $VENV ($want)"
  rm -rf "$VENV"
  python3 -m venv "$VENV"
  # shellcheck disable=SC2086
  "$VENV/bin/python" -m pip install --quiet --disable-pip-version-check $want
  echo "$want" > "$VENV/.requirements"
fi
exec "$VENV/bin/python" "$ROOT/hack/local/verify.py" --kubectl "$(kubectl_bin)" \
  --machine "$AIL_MACHINE" --tracing "$PROFILE_TRACING" --runtime "$PROFILE_RUNTIME"
