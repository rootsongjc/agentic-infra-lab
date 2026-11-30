#!/usr/bin/env bash
# make demo PROFILE=local: check the stack, then open the entry to the demo and print the
# URLs. Runs in the foreground; Ctrl-C closes the entry. It changes nothing in the cluster.
# While it runs it checks every few seconds that the demo answers through the entry and
# opens the entry again when it does not (AIL_ENTRY_CHECK_SECONDS, default 5).
#
# The entry is a port-forward of the gateway's public listener. By default it listens on
# 127.0.0.1 only, so the demo is reachable from this Mac and from nowhere else.
#   AIL_ENTRY_PORT  local port (default 8088)
#   AIL_TAILSCALE_PORT  the HTTPS port of this Mac's `tailscale serve` for the demo
#                   (default 8446). Only named in the command this script prints; when
#                   that port already serves something else the command is not printed.
#   AIL_ENTRY_BIND  address to listen on (default 127.0.0.1). Any other value makes the
#                   demo reachable from other machines on that network: a deliberate
#                   choice of the owner (docs/runbook.md, "Reaching it from the venue").
# This script never creates a tunnel, a DNS record, a port mapping on a router or a
# Tailscale route; it prints the one Tailscale command the owner runs himself.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
[ -f "$KUBECONFIG" ] || die "no kubeconfig; run provision, bootstrap and deploy first"
PORT="${AIL_ENTRY_PORT:-8088}"
TS_PORT="${AIL_TAILSCALE_PORT:-8446}"
BIND="${AIL_ENTRY_BIND:-127.0.0.1}"

k -n demo rollout status deploy/demo-app --timeout=60s >/dev/null || die "the demo application is not running; run: make deploy PROFILE=local"
"$ROOT/hack/local/llama.sh" status >/dev/null || die "the model server is not running; run: hack/local/llama.sh start"
token="$(k -n demo get secret demo-app -o jsonpath='{.data.presenter-token}' | base64 -d)"

# The entry is a port-forward, and a port-forward can go dead while it still listens: on
# 2026-11-30, after a load spike on the Mac, it accepted connections and answered nothing
# for 52 minutes, with the node Ready and nothing restarted. So it is watched: when the
# demo does not answer through it twice in a row, it is closed and opened again.
forward=""; kubectl="$(kubectl_bin)"
answers() { curl -fsS --noproxy '*' --max-time "${1:-4}" "http://127.0.0.1:$PORT/healthz" >/dev/null 2>&1; }
open_entry() {
  [ -z "$forward" ] || { kill "$forward" 2>/dev/null || true; wait "$forward" 2>/dev/null || true; }
  # kubectl itself, not the function `k`: in the background that is a subshell, and
  # stopping the subshell leaves kubectl holding the port.
  "$kubectl" -n inference port-forward --address "$BIND" svc/inference-gateway "$PORT:8080" >/dev/null 2>>"$OUT/entry.log" &
  forward=$!
  for _ in $(seq 30); do answers 2 && return 0; sleep 0.5; done
  return 1
}
trap 'kill "$forward" 2>/dev/null || true' EXIT
trap 'exit 0' INT TERM
: >"$OUT/entry.log"
open_entry || log "the entry does not answer yet; it is watched and opened again until it does"
AIL_PRESENTER_TOKEN="$token" AIL_ENTRY_PORT="$PORT" AIL_TAILSCALE_PORT="$TS_PORT" "$ROOT/hack/preshow.sh" "http://127.0.0.1:$PORT" || log "the pre-show check failed; see above"

host="$BIND"; [ "$BIND" != 0.0.0.0 ] || host="<this Mac's address>"
# What this Mac's `tailscale serve` does with that port now. Read only: nothing is served by this script.
ts_state="$(python3 "$ROOT/hack/tailscale_port.py" "$TS_PORT" "http://127.0.0.1:$PORT" 2>/dev/null)" || true
ts_name="$(python3 "$ROOT/hack/tailscale_port.py" --name 2>/dev/null)" || ts_name=""   # a failed lookup prints why: not a name
[ -n "$ts_name" ] || ts_name="<this Mac's tailnet name>"
ts_url="https://$ts_name:$TS_PORT"
case "$ts_state" in
  taken*)
    ts_text="  From the venue (Tailscale only): NOT SET UP, and no command is printed here, because
    port ${ts_state#taken }.
    Serving the demo on $TS_PORT would REPLACE that service. Choose a free port:
      AIL_TAILSCALE_PORT=<port> make demo PROFILE=local" ;;
  ours*)
    ts_text="  From the venue (Tailscale only): already served.
    The presenter's page:  $ts_url/?token=$token
  After the talk: tailscale serve --https=$TS_PORT off" ;;
  *)
    ts_note="Port $TS_PORT is free in this Mac's tailscale serve now."
    [ "${ts_state%% *}" = free ] || ts_note="This Mac's tailscale serve status could not be read: check that port $TS_PORT is free first (tailscale serve status)."
    ts_text="  From the venue (Tailscale only; the owner's step, not done by this script):
    tailscale serve --bg --https=$TS_PORT http://127.0.0.1:$PORT
  then use $ts_url in place of http://$host:$PORT above.
  $ts_note" ;;
esac
cat >&2 <<MSG

  The presenter's page:  http://$host:$PORT/?token=$token
  (One page, on the presenter's MacBook, shown on the big screen. The token goes into a
   cookie and out of the address when the page loads. Without the token: nothing.)
  The camera in that page works over https:// and on http://127.0.0.1 only; on any
  other http:// address the page says so and takes a file instead.

$ts_text

  The token is the key to the presenter controls: do not put it on a slide.
  Listening on $BIND:$PORT.$([ "$BIND" = 127.0.0.1 ] || echo " REACHABLE FROM OTHER MACHINES on that network.")
  Ctrl-C closes the entry.
MSG
misses=0; rounds=0; host_was=""
while sleep "${AIL_ENTRY_CHECK_SECONDS:-5}"; do
  # Once a minute: is this Mac still fit for the show? Said when it changes, not every minute.
  rounds=$((rounds + 1))
  if [ $((rounds % 12)) = 0 ]; then
    host_now="$(python3 "$ROOT/hack/host_check.py" --kubeconfig "$KUBECONFIG" --failures-only 2>&1 | cut -c1-200)" || true
    if [ "$host_now" != "$host_was" ]; then
      [ -n "$host_now" ] && printf '\n[local] %s NO-GO, this Mac is not fit for the show:\n%s\n' "$(date +%H:%M:%S)" "$host_now" >&2 \
        || log "$(date +%H:%M:%S) this Mac is fit for the show again"
      host_was="$host_now"
    fi
  fi
  if answers; then misses=0; continue; fi
  misses=$((misses + 1))
  [ "$misses" -ge 2 ] || continue
  log "$(date +%H:%M:%S) the entry on $BIND:$PORT did not answer twice: opening it again"
  echo "$(date +%H:%M:%S) reopened: no answer twice" >>"$OUT/entry.log"
  if open_entry; then log "$(date +%H:%M:%S) the entry answers again (same address, same token)"; misses=0
  else log "$(date +%H:%M:%S) still no answer; trying again. If this goes on: is the cluster up? (make verify PROFILE=local)"; fi
done
