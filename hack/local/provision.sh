#!/usr/bin/env bash
# make provision PROFILE=local: create the OrbStack machine that will be the K3s node.
# Idempotent. Nothing else is created; `make destroy PROFILE=local` deletes it.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

[ "$PROFILE_RUNTIME" != "kata" ] || die "SANDBOX_RUNTIME=kata needs a Lima VM with nested virtualization, which is not automated (docs/deployment-options.md, section 4)"

if machine_exists; then
  log "machine $AIL_MACHINE exists"
else
  log "creating OrbStack machine $AIL_MACHINE ($AIL_MACHINE_DISTRO)"
  orb create "$AIL_MACHINE_DISTRO" "$AIL_MACHINE" >&2
fi
m true || die "machine $AIL_MACHINE does not run commands"
m test -r "$ROOT/versions.yaml" || die "the machine cannot read $ROOT (OrbStack must mount the Mac's files)"
log "machine $AIL_MACHINE is up: $(m uname -srm)"
log "OrbStack memory ceiling (all machines and containers): $(orbctl config get memory_mib 2>/dev/null || echo unknown) MiB; the budget for this node is 6.5 GiB (6.75 with TRACING=on)"
