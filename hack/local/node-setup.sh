#!/usr/bin/env bash
# Runs as root INSIDE the machine (called by bootstrap.sh): K3s at the pinned version and
# the gVisor runtime. Idempotent. Arguments:
#   $1 directory with the verified downloads: k3s, k3s-install.sh, gvisor.tar.bz2
#   $2 the containerd drop-in for runsc
#   $3 proxy URL for image pulls, or "" (the machine's own proxy setting)
#   $4 extra NO_PROXY entries, comma separated, or ""
#   $5 path of a registries.yaml to install, or ""
#   $6 extra --tls-san name
set -euo pipefail
cache="$1"; dropin="$2"; proxy="$3"; no_proxy_extra="$4"; registries="$5"; san="$6"

install -m 0755 "$cache/k3s" /usr/local/bin/k3s

# gVisor: runsc, the containerd shim and the gvisor-bin directory side by side on K3s's
# PATH (components/gvisor/README.md). Without gvisor-bin, pods fail with
# `sidecar "gvisor_sentry" not usable`.
if [ ! -x /usr/local/bin/runsc ] || [ ! -d /usr/local/bin/gvisor-bin ]; then
  command -v bzip2 >/dev/null || { apt-get -o Acquire::Retries=3 update -qq && apt-get install -y -qq bzip2; }
  tmp="$(mktemp -d)"
  tar -xjf "$cache/gvisor.tar.bz2" -C "$tmp"
  src="$(dirname "$(find "$tmp" -name runsc -type f | head -1)")"
  install -m 0755 "$src/runsc" "$src/containerd-shim-runsc-v1" /usr/local/bin/
  rm -rf /usr/local/bin/gvisor-bin && cp -a "$src/gvisor-bin" /usr/local/bin/gvisor-bin
  rm -rf "$tmp"
fi
mkdir -p /var/lib/rancher/k3s/agent/etc/containerd/config-v3.toml.d
install -m 0644 "$dropin" /var/lib/rancher/k3s/agent/etc/containerd/config-v3.toml.d/gvisor.toml

mkdir -p /etc/rancher/k3s
cat > /etc/rancher/k3s/config.yaml <<CFG
write-kubeconfig-mode: "0644"
disable:
  - traefik
  - servicelb
  - gateway-api-crd
tls-san:
  - "$san"
node-label:
  - "agentic-infra-lab/gvisor=true"
  - "agentic-infra-lab/node=cp-0"
CFG
if [ -n "$registries" ]; then
  install -m 0644 "$registries" /etc/rancher/k3s/registries.yaml
else
  rm -f /etc/rancher/k3s/registries.yaml
fi

# K3s must not inherit HTTP(S)_PROXY: with it the server does not come up
# (docs/compatibility.md, N53). Only containerd gets the proxy, for image pulls.
no_proxy="127.0.0.0/8,localhost,10.42.0.0/16,10.43.0.0/16,.svc,.cluster.local${no_proxy_extra:+,$no_proxy_extra}"
envs=(INSTALL_K3S_SKIP_DOWNLOAD=true INSTALL_K3S_BIN_DIR=/usr/local/bin)
if [ -n "$proxy" ]; then
  envs+=("CONTAINERD_HTTP_PROXY=$proxy" "CONTAINERD_HTTPS_PROXY=$proxy" "CONTAINERD_NO_PROXY=$no_proxy")
fi
env -i PATH="$PATH" "${envs[@]}" sh "$cache/k3s-install.sh" >/dev/null

for _ in $(seq 60); do
  k3s kubectl get node 2>/dev/null | grep -q ' Ready ' && exit 0
  sleep 2
done
echo "error: the K3s node did not become Ready in 120 s" >&2
journalctl -u k3s --no-pager -n 30 >&2
exit 1
