#!/usr/bin/env bash
# Run on a bootstrapped and deployed Local profile. This uses only the lab kubeconfig.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

case "${1:-serve}" in
  deploy)
    "$ROOT/hack/local/build-image.sh"
    # Create the fixture on first install. Subsequent deployments preserve its current probe.
    current=""
    if [ -n "$(k get ns release-demo --ignore-not-found -o name)" ]; then
      current="$(k -n release-demo get deploy checkout --ignore-not-found -o name)"
    fi
    if [ -n "$current" ]; then
      python3 - "$ROOT/components/release-demo/manifests.yaml" <<'PY' | k apply --server-side -f -
import sys, yaml
with open(sys.argv[1]) as source:
    resources = yaml.safe_load_all(source)
    yaml.safe_dump_all((doc for doc in resources if
                        not (doc["kind"] == "Deployment" and doc["metadata"]["name"] == "checkout")),
                       sys.stdout)
PY
    else
      k apply --server-side -f "$ROOT/components/release-demo/manifests.yaml"
    fi
    for name in release-reader release-writer; do
      k -n release-demo rollout restart "deployment/$name"
    done
    k -n demo rollout restart deployment/release-console deployment/demo-app
    for name in release-reader release-writer; do
      k -n release-demo rollout status "deployment/$name" --timeout=90s
    done
    k -n demo rollout status deployment/release-console --timeout=90s
    k -n demo rollout status deployment/demo-app --timeout=90s
    ;;
  serve)
    port="${AIL_RELEASE_PORT:-18089}"
    log "Release demo: http://127.0.0.1:$port"
    k -n demo port-forward --address 127.0.0.1 deployment/release-console "$port:8080"
    ;;
  *) die "usage: $0 [deploy|serve]" ;;
esac
