#!/usr/bin/env bash
# make destroy PROFILE=local: stop the model server, delete the machine and its kubeconfig.
# Downloads in .out/local/cache are kept (AIL_PURGE=1 removes them too).
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
"$ROOT/hack/local/llama.sh" stop
if machine_exists; then
  log "deleting OrbStack machine $AIL_MACHINE"
  orb delete -f "$AIL_MACHINE" >&2
else
  log "machine $AIL_MACHINE does not exist"
fi
rm -f "$KUBECONFIG"
[ "${AIL_PURGE:-}" != 1 ] || { rm -rf "$OUT"; log "removed $OUT"; }
