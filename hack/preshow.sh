#!/usr/bin/env bash
# Pre-show health check of the demo, from wherever the presenter is.
#   AIL_PRESENTER_TOKEN=<token> hack/preshow.sh <base URL of the demo> [--job]
# Needs curl and python3 only, so it runs on the presenter's MacBook as well as on the Mac
# that hosts the demo. Exit status 0: go. Anything else: see docs/runbook.md, "When to
# switch to the recording". With --job it also runs one stage job with a generated test
# card (about half a minute), which is the only check that exercises the whole path.
set -uo pipefail
BASE="${1:?usage: AIL_PRESENTER_TOKEN=... preshow.sh <base URL> [--job]}"; BASE="${BASE%/}"
TOKEN="${AIL_PRESENTER_TOKEN:?set AIL_PRESENTER_TOKEN}"
JOB="${2:-}"
call() { curl -sS --max-time "${T:-90}" -H "Cookie: ail_presenter=$TOKEN" "$@"; }
fail=0
say() { printf '%-5s %-22s %s\n' "$1" "$2" "$3"; [ "$1" != FAIL ] || fail=1; }

started=$(python3 -c 'import time; print(time.time())')
health="$(T=10 call "$BASE/healthz" 2>&1)" && echo "$health" | grep -q '"ok":true' \
  && say PASS "reachable" "$BASE answered in $(python3 -c "import time; print(round((time.time()-$started)*1000))") ms" \
  || { say FAIL "reachable" "no answer from $BASE: ${health:0:120}"; exit 1; }

report="$(call "$BASE/api/preflight")" || { say FAIL "preflight" "no answer"; exit 1; }
python3 - "$report" <<'PY' || fail=1
import json, sys
try:
    r = json.loads(sys.argv[1])
except ValueError:
    print(f"FAIL  preflight              not JSON: {sys.argv[1][:120]}"); sys.exit(1)
if "checks" not in r:
    print(f"FAIL  preflight              {r.get('error', r)} (is the token right?)"); sys.exit(1)
bad = False
for name, c in sorted(r["checks"].items()):
    print(f"{'PASS' if c['ok'] else 'FAIL':5} {name:22} {c['detail']} ({c['ms']} ms)")
    bad |= not c["ok"]
print(f"{'PASS' if r['image_backend_real'] else 'WARN':5} {'image backend':22} {r['image_backend']}"
      + ("" if r["image_backend_real"] else ": the STUB, no image model. Do not present its output as an edit"))
print(f"{'PASS' if r['tracing'] else 'WARN':5} {'tracing':22} {'on' if r['tracing'] else 'off: the trace view shows the application timings instead'}")
if r["busy"]:
    print(f"WARN  {'queue':22} a job is running right now")
sys.exit(1 if bad else 0)
PY

if [ "$JOB" = "--job" ]; then
  card="$(mktemp).jpg"
  python3 - "$card" <<'PY'
import base64, sys
# A 16x16 grey JPEG: a test card, never a photo of a person.
open(sys.argv[1], "wb").write(base64.b64decode(
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/"
    "wAALCAAQABABAREA/8QAFwAAAwEAAAAAAAAAAAAAAAAAAAECA//EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAD8Af//Z"))
PY
  # Both requests must succeed, and the job waited for is the one this run started: an
  # older finished job must not pass for it.
  begun=$(date +%s)
  if ! call --fail -o /dev/null -F "photo=@$card" "$BASE/api/control/photo" 2>/dev/null; then
    say FAIL "stage job" "the test card was not accepted"
  elif ! started_state="$(call --fail -H 'content-type: application/json' -d '{"theme":"fly"}' "$BASE/api/control/start" 2>/dev/null)"; then
    say FAIL "stage job" "the job was not accepted (queue full, or a limit)"
  else
    job_id="$(python3 -c 'import json,sys; print((json.loads(sys.argv[1]).get("job") or {}).get("id",""))' "$started_state" 2>/dev/null)"
    status="unknown"
    while [ -n "$job_id" ] && [ $(( $(date +%s) - begun )) -lt 180 ]; do
      status="$(T=10 call --fail "$BASE/api/jobs/$job_id" 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin).get("status","unknown"))' 2>/dev/null || echo unknown)"
      [ "$status" = done ] || [ "$status" = failed ] && break
      sleep 2
    done
    [ "$status" = done ] && say PASS "stage job" "job $job_id done in $(( $(date +%s) - begun )) s" \
      || say FAIL "stage job" "job ${job_id:-not created}: $status after $(( $(date +%s) - begun )) s"
  fi
  call -o /dev/null -X POST "$BASE/api/control/purge"; rm -f "$card"
fi
[ "$fail" = 0 ] && echo "GO" || echo "NO-GO"
exit "$fail"
