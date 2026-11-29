#!/usr/bin/env bash
# The small model of the Local option: llama.cpp's llama-server as a native process on the
# Mac (Metal), listening on 127.0.0.1 only; Agentgateway reaches it as host.orb.internal
# (profiles/local/manifests/gateway.yaml). Usage: llama.sh start|stop|status
#
# The release tarball and the model file are fetched into .out/local and checked against
# versions.yaml. AIL_MODEL_URL (optional) is another place to download the same model file
# from; the pinned checksum is checked either way.
set -euo pipefail
. "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

PORT="${AIL_LLAMA_PORT:-8080}"
# Extra arguments for llama-server; AIL_LLAMA_ARGS replaces them. The default switches on
# speculative decoding from n-grams of the context: a tool call mostly repeats text the
# model has just read (the tool's name, the sandbox id, the instruction), and guessing
# those runs ahead and checking them in one batch gave about 45 tokens a second instead
# of 29 on the Mac Mini, with the same output (a guess that the model would not have
# made is thrown away).
# --reasoning-budget 0: Qwen3 without its thinking block. With the block merely left empty
# (/no_think), the model now and then wrote its tool call inside it, where it is not a
# tool call, and the job failed.
LLAMA_ARGS="--reasoning-budget 0 --spec-type ngram-mod --spec-ngram-mod-n-match 4 --spec-ngram-mod-n-min 4 --spec-ngram-mod-n-max 48"
PIDFILE="$OUT/llama-server.pid"
LOGFILE="$OUT/llama-server.log"

running() { [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; }
healthy() { curl -fsS --noproxy '*' --max-time 3 "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; }

start() {
  if running && healthy; then log "llama-server already running (pid $(cat "$PIDFILE"))"; return; fi
  [ "$(uname -s)" = Darwin ] || die "the native model server is for macOS"
  healthy && die "port $PORT already answers /health but is not ours; set AIL_LLAMA_PORT"
  local build plat dir model_file model
  build="$(ver local/llama.cpp/build)"
  case "$(uname -m)" in arm64) plat=macos-arm64 ;; *) plat=macos-x64 ;; esac
  dir="$OUT/llama-$build"
  if [ ! -x "$dir/llama-server" ]; then
    fetch "https://github.com/ggml-org/llama.cpp/releases/download/$build/llama-$build-bin-$plat.tar.gz" \
      "$CACHE/llama-$build-bin-$plat.tar.gz" 256 "$(ver "local/llama.cpp/sha256/$plat")"
    rm -rf "$dir.tmp" && mkdir -p "$dir.tmp"
    tar -xzf "$CACHE/llama-$build-bin-$plat.tar.gz" -C "$dir.tmp"
    local found; found="$(find "$dir.tmp" -name llama-server -type f | head -1)"
    [ -n "$found" ] || die "llama-server not found in the release tarball"
    rm -rf "$dir" && mv "$(dirname "$found")" "$dir" && rm -rf "$dir.tmp"
    xattr -dr com.apple.quarantine "$dir" 2>/dev/null || true
  fi
  model_file="$(ver model/qwen3-4b-gguf/file)"
  model="$CACHE/models/$model_file"
  fetch "${AIL_MODEL_URL:-https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/$(ver model/qwen3-4b-gguf/version)/$model_file}" \
    "$model" 256 "$(ver model/qwen3-4b-gguf/sha256)"

  log "starting llama-server (Qwen3-4B Q4_K_M, 127.0.0.1:$PORT)"
  # One slot: the Local option runs one job at a time. --jinja: the model's chat template,
  # which tool calling needs.
  nohup "$dir/llama-server" --model "$model" --alias qwen3-4b --host 127.0.0.1 --port "$PORT" \
    --ctx-size 8192 --parallel 1 --n-gpu-layers 999 --jinja ${AIL_LLAMA_ARGS:-$LLAMA_ARGS} >"$LOGFILE" 2>&1 &
  echo $! > "$PIDFILE"
  for _ in $(seq 90); do
    healthy && { log "llama-server ready (pid $(cat "$PIDFILE"), log $LOGFILE)"; return; }
    running || { tail -20 "$LOGFILE" >&2; die "llama-server exited"; }
    sleep 1
  done
  die "llama-server did not become healthy in 90 s (see $LOGFILE)"
}

stop() {
  if running; then
    kill "$(cat "$PIDFILE")"; log "llama-server stopped"
  fi
  rm -f "$PIDFILE"
}

case "${1:-}" in
  start) start ;;
  stop) stop ;;
  status) if running && healthy; then echo "running (pid $(cat "$PIDFILE"))"; else echo "not running"; exit 1; fi ;;
  *) die "usage: llama.sh start|stop|status" ;;
esac
