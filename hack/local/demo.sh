#!/usr/bin/env bash
# make demo PROFILE=local: check the stack, then open the entry to the demo and print the
# URLs. Runs in the foreground; Ctrl-C closes the entry. It changes nothing in the cluster.
#
# The entry is a port-forward of the gateway's public listener. By default it listens on
# 127.0.0.1 only, so the demo is reachable from this Mac and from nowhere else.
#   AIL_ENTRY_PORT  local port (default 8088)
#   AIL_ENTRY_BIND  address to listen on (default 127.0.0.1). Any other value makes the
#                   demo reachable from other machines on that network: a deliberate
#                   choice of the owner (docs/runbook.md, "Reaching it from the venue").
# This script never creates a tunnel, a DNS record, a port mapping on a router or a
# Tailscale route; it prints the one Tailscale command the owner runs himself.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
[ -f "$KUBECONFIG" ] || die "no kubeconfig; run provision, bootstrap and deploy first"
PORT="${AIL_ENTRY_PORT:-8088}"
BIND="${AIL_ENTRY_BIND:-127.0.0.1}"

k -n demo rollout status deploy/demo-app --timeout=60s >/dev/null || die "the demo application is not running; run: make deploy PROFILE=local"
"$ROOT/hack/local/llama.sh" status >/dev/null || die "the model server is not running; run: hack/local/llama.sh start"
token="$(k -n demo get secret demo-app -o jsonpath='{.data.presenter-token}' | base64 -d)"

k -n inference port-forward --address "$BIND" svc/inference-gateway "$PORT:8080" >/dev/null 2>"$OUT/entry.log" &
forward=$!
trap 'kill "$forward" 2>/dev/null || true' EXIT INT TERM
for _ in $(seq 30); do curl -fsS --noproxy '*' --max-time 2 "http://127.0.0.1:$PORT/healthz" >/dev/null 2>&1 && break; sleep 0.5; done
AIL_PRESENTER_TOKEN="$token" "$ROOT/hack/preshow.sh" "http://127.0.0.1:$PORT" || log "the pre-show check failed; see above"

host="$BIND"; [ "$BIND" != 0.0.0.0 ] || host="<this Mac's address>"
cat >&2 <<MSG

  Big screen:         http://$host:$PORT/screen?token=$token
  Presenter's phone:  http://$host:$PORT/?token=$token
  (Without the token: the audience page. Not used: the show has no audience phones.)

  From the venue (Tailscale only; the owner's step, not done by this script):
    tailscale serve --bg --https=8444 http://127.0.0.1:$PORT
  then use https://<this Mac's tailnet name>:8444 in place of http://$host:$PORT above.

  The token is the key to the presenter controls: do not put it on a slide.
  Listening on $BIND:$PORT.$([ "$BIND" = 127.0.0.1 ] || echo " REACHABLE FROM OTHER MACHINES on that network.")
  Ctrl-C closes the entry.
MSG
wait "$forward"
