#!/usr/bin/env bash
# make deploy PROFILE=local: apply the deploy steps of profiles/local/profile.yaml.
# TRACING=on adds Jaeger and the gateway's tracing policy. AIL_SKIP_STEPS=a,b leaves steps out.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
[ -f "$KUBECONFIG" ] || die "no kubeconfig; run: make bootstrap PROFILE=local"
command -v helm >/dev/null || die "helm not found on PATH"
case ",${AIL_SKIP_STEPS:-}," in
  *,demo-app,*) ;;
  *) "$ROOT/hack/local/build-image.sh" ;;
esac
python3 "$ROOT/hack/local/deploy.py" --target deploy --kubectl "$(kubectl_bin)" \
  --runtime "$PROFILE_RUNTIME" --tracing "$PROFILE_TRACING" "$@"
k get pods -A --no-headers | awk '$4 != "Running" && $4 != "Completed" {bad++; print "[local] not running: " $1 "/" $2 " " $4 > "/dev/stderr"} END {exit bad > 0}' \
  || log "some pods are not running yet; make verify PROFILE=local checks every layer"
