#!/usr/bin/env bash
# make bootstrap PROFILE=local: K3s and gVisor in the machine, a kubeconfig for the Mac,
# the profile's bootstrap steps (namespaces, CRDs, RuntimeClass) and the native model
# server on the Mac. Idempotent.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
machine_exists || die "machine $AIL_MACHINE does not exist; run: make provision PROFILE=local"

arch="$(m uname -m)"; case "$arch" in aarch64) karch=arm64 ;; x86_64) karch=amd64 ;; *) die "unsupported $arch" ;; esac
k3s_version="$(ver infrastructure/k3s/version)"
k3s_tag="${k3s_version//+/%2B}"
k3s_asset=k3s; [ "$karch" = amd64 ] || k3s_asset="k3s-$karch"
node_cache="$CACHE/node-$karch"
fetch "https://github.com/k3s-io/k3s/releases/download/$k3s_tag/$k3s_asset" "$node_cache/k3s" 256 \
  "$(ver "infrastructure/k3s/sha256/binary/$karch")"
fetch "https://raw.githubusercontent.com/k3s-io/k3s/$k3s_tag/install.sh" "$node_cache/k3s-install.sh" 256 \
  "$(ver infrastructure/k3s/sha256/install_script)"
fetch "$(ver "components/gvisor/node_binaries/$arch")" "$node_cache/gvisor.tar.bz2" 512 \
  "$(ver "components/gvisor/node_binaries_sha512/$arch")"

# Image pulls use the proxy the machine was given by OrbStack, if any. An optional
# registries.yaml (AIL_REGISTRIES_YAML: pull-through caches or mirrors; off by default)
# is installed before K3s starts, and its hosts are kept off the proxy.
proxy="${AIL_IMAGE_PROXY-$(orb run -m "$AIL_MACHINE" sh -c 'echo "${HTTPS_PROXY:-${https_proxy:-}}"')}"
registries="${AIL_REGISTRIES_YAML:-}"
no_proxy_extra="${AIL_NO_PROXY_EXTRA:-}"
if [ -n "$registries" ]; then
  [ -f "$registries" ] || die "AIL_REGISTRIES_YAML=$registries: no such file"
  hosts="$(python3 - "$registries" <<'PY'
import sys, urllib.parse, yaml
doc = yaml.safe_load(open(sys.argv[1])) or {}
hosts = {urllib.parse.urlparse(e).hostname for m in (doc.get("mirrors") or {}).values() for e in m.get("endpoint", [])}
print(",".join(sorted(h for h in hosts if h)))
PY
)"
  no_proxy_extra="${no_proxy_extra:+$no_proxy_extra,}$hosts"
  log "image registries: $registries (kept off the proxy: $hosts)"
fi

log "installing K3s $k3s_version and gVisor $(ver components/gvisor/version) in $AIL_MACHINE"
m bash "$ROOT/hack/local/node-setup.sh" "$node_cache" "$ROOT/components/gvisor/node/containerd-runsc.toml" \
  "$proxy" "$no_proxy_extra" "$registries" "$AIL_MACHINE.orb.local"

m cat /etc/rancher/k3s/k3s.yaml | sed "s#https://127.0.0.1:6443#https://$AIL_MACHINE.orb.local:6443#" > "$KUBECONFIG"
chmod 600 "$KUBECONFIG"
k wait --for=condition=Ready node --all --timeout=120s >&2

python3 "$ROOT/hack/local/deploy.py" --target bootstrap --kubectl "$(kubectl_bin)" \
  --runtime "$PROFILE_RUNTIME" --tracing "$PROFILE_TRACING"

if [ "${AIL_SKIP_MODEL:-}" = 1 ]; then
  log "AIL_SKIP_MODEL=1: not starting the model server; the qwen3-4b route has no backend"
else
  "$ROOT/hack/local/llama.sh" start
fi
log "bootstrap done. KUBECONFIG=$KUBECONFIG"
