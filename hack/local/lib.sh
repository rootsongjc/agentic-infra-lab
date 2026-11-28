#!/usr/bin/env bash
# Shared by the hack/local scripts, which implement `make <target> PROFILE=local`: one K3s
# node in an OrbStack machine on a Mac (docs/deployment-options.md). Sourced, not run.
#
# Nothing is installed system-wide. Downloads go to .out/local/cache and are checked
# against the checksums pinned in versions.yaml; the machine reads them from there (OrbStack
# mounts the Mac's home directory in the machine at the same path).
#
# Optional settings come from the environment or from the git-ignored file .env.local at
# the repository root (profiles/local/env.example lists them). None is needed by default.

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
if [ -f "$ROOT/.env.local" ]; then
  set -a
  # shellcheck disable=SC1091
  . "$ROOT/.env.local"
  set +a
fi

AIL_MACHINE="${AIL_MACHINE:-ail-local}"
AIL_MACHINE_DISTRO="${AIL_MACHINE_DISTRO:-ubuntu:noble}"
OUT="$ROOT/.out/local"
CACHE="$OUT/cache"
BIN="$ROOT/.out/bin"
export KUBECONFIG="$OUT/kubeconfig"
mkdir -p "$CACHE" "$BIN"

# The Mac may sit behind a proxy; the cluster in the machine is never reached through it.
export NO_PROXY="${NO_PROXY:+$NO_PROXY,}.orb.local"
export no_proxy="$NO_PROXY"

log() { printf '[local] %s\n' "$*" >&2; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }

# ver <dotted.path>: a value from versions.yaml.
ver() {
  python3 - "$ROOT/versions.yaml" "$1" <<'PY'
import sys, yaml
node = yaml.safe_load(open(sys.argv[1]))
for part in sys.argv[2].split("/"):
    node = node[part]
print(node)
PY
}

sum_of() {  # sum_of <256|512> <file>
  if command -v "sha${1}sum" >/dev/null; then "sha${1}sum" "$2"; else shasum -a "$1" "$2"; fi | cut -d' ' -f1
}

# fetch <url> <dest> <256|512> <checksum>: download once, verify always.
fetch() {
  local url="$1" dest="$2" algo="$3" want="$4"
  if [ ! -f "$dest" ] || [ "$(sum_of "$algo" "$dest")" != "$want" ]; then
    log "downloading $url"
    mkdir -p "$(dirname "$dest")"
    curl -fsSL --retry 3 --retry-delay 2 -C - -o "$dest.part" "$url" >&2
    local got; got="$(sum_of "$algo" "$dest.part")"
    [ "$got" = "$want" ] || { rm -f "$dest.part"; die "checksum mismatch for $url: got $got, pinned $want"; }
    mv "$dest.part" "$dest"
  fi
}

host_platform() {  # <os>-<arch>, as Kubernetes names them
  local os arch
  os="$(uname -s | tr '[:upper:]' '[:lower:]')"
  case "$(uname -m)" in
    x86_64 | amd64) arch=amd64 ;;
    arm64 | aarch64) arch=arm64 ;;
    *) die "unsupported architecture $(uname -m)" ;;
  esac
  echo "$os-$arch"
}

# kubectl at the pinned Kubernetes version, in .out/bin.
kubectl_bin() {
  local v plat dest
  v="$(ver infrastructure/kubectl/version)"; plat="$(host_platform)"
  dest="$BIN/kubectl-$v-$plat"
  if [ ! -x "$dest" ]; then
    fetch "https://dl.k8s.io/release/$v/bin/${plat%-*}/${plat#*-}/kubectl" "$dest" 256 \
      "$(ver "infrastructure/kubectl/sha256/$plat")"
    chmod +x "$dest"
  fi
  echo "$dest"
}
k() { "$(kubectl_bin)" "$@"; }

command -v orb >/dev/null || die "orb (OrbStack) not found on PATH"
machine_exists() { orb list -q 2>/dev/null | grep -qx "$AIL_MACHINE"; }
# m <command...>: run as root in the machine, with a clean environment.
m() { orb run -m "$AIL_MACHINE" -u root env -i PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin "$@"; }

PROFILE_TRACING="${TRACING:-off}"; [ -n "$PROFILE_TRACING" ] || PROFILE_TRACING=off
PROFILE_RUNTIME="${SANDBOX_RUNTIME:-gvisor}"
