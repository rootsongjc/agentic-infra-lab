#!/usr/bin/env bash
# Finder launcher for the presenter on the Mac where the lab is running.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
port="${AIL_ENTRY_PORT:-8088}"
[[ "$port" =~ ^[0-9]+$ ]] || die "invalid local entry port"
origin="http://127.0.0.1:$port"
curl --noproxy '*' -fsS --max-time 4 "$origin/healthz" >/dev/null ||
  die "the local entry is offline; run make demo PROFILE=local first"
open "$origin/"
