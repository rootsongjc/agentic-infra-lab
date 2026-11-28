#!/usr/bin/env bash
# Build the demo image from apps/demo with the Docker engine on the Mac and import it into
# the machine's containerd. Nothing is pushed anywhere. Optional settings (.env.local):
#   AIL_BASE_IMAGE   another reference for the Python base image (a pull-through cache)
#   AIL_PIP_INDEX_URL  a package index for the build; passed as a build secret, so it is
#                      in no image layer, and it is never written into the repository
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
machine_exists || die "machine $AIL_MACHINE does not exist"
command -v docker >/dev/null || die "docker not found on PATH"
IMAGE="docker.io/library/ail-demo:dev"
args=(--platform "linux/$(m uname -m | sed 's/aarch64/arm64/; s/x86_64/amd64/')" -t "$IMAGE")
[ -z "${AIL_BASE_IMAGE:-}" ] || args+=(--build-arg "BASE_IMAGE=$AIL_BASE_IMAGE")
if [ -n "${AIL_PIP_INDEX_URL:-}" ]; then
  export PIP_INDEX_URL="$AIL_PIP_INDEX_URL"
  args+=(--secret id=pip_index,env=PIP_INDEX_URL)
fi
log "building $IMAGE"
docker build -q "${args[@]}" "$ROOT/apps/demo" >&2
tar="$OUT/ail-demo.tar"
docker save -o "$tar" "$IMAGE"
m k3s ctr -n k8s.io images import "$tar" >&2
rm -f "$tar"
docker image rm "$IMAGE" >/dev/null 2>&1 || true
log "image imported into $AIL_MACHINE"
