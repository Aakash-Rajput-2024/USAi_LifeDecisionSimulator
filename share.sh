#!/usr/bin/env bash
# Share Live the Path with a friend — WITHOUT disturbing your system.
#
# How it stays clean:
#   • Backend binds to 127.0.0.1 only — it is NEVER exposed. Your friend's
#     browser reaches it only through the frontend's same-origin /api proxy.
#   • Only ONE port (3000) is exposed. No router port-forwarding, no permanent
#     firewall changes.
#   • Two ways to reach it:
#       1. Same Wi-Fi  -> http://<your-LAN-IP>:3000        (zero installs)
#       2. Internet    -> a temporary Cloudflare tunnel URL (if cloudflared is
#          installed: `brew install cloudflared`). The tunnel is a foreground
#          process killed on Ctrl-C — no account, no system service, removable.
#
# Usage:
#   ./share.sh                     # LAN + tunnel if cloudflared present (auto provider)
#   LLM_PROVIDER=mock   ./share.sh # offline-safe (no model load on your machine)
#   LLM_PROVIDER=ollama ./share.sh # "pro" share — real local models (qwen3:8b + qwen3:1.7b)
#   REBUILD=1 ./share.sh           # force a fresh production build (use after any UI change)
#
# A "pro" share also reads backend/.env (TONE_MODEL, TAVILY_API_KEY, SEARCH_PROVIDER, …)
# so the routed pipelines run with the light tone model + live web facts. Inline vars win,
# e.g.:  TAVILY_API_KEY=xxx LLM_PROVIDER=ollama REBUILD=1 ./share.sh
#
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-3000}"
export LLM_PROVIDER="${LLM_PROVIDER:-auto}"
export LLM_MODEL="${LLM_MODEL:-qwen3:8b}"

# Load backend/.env to fill any vars not already set inline (inline/shell wins).
if [ -f "$ROOT/backend/.env" ]; then
  while IFS='=' read -r k v; do
    case "$k" in ''|\#*) continue;; esac
    [ -z "${!k:-}" ] && export "$k=$v"
  done < "$ROOT/backend/.env"
fi
# Routed-pipeline knobs (D6 light model, D9 web search) — defaults if still unset.
export TONE_MODEL="${TONE_MODEL:-qwen3:1.7b}"
export SEARCH_PROVIDER="${SEARCH_PROVIDER:-auto}"
export TAVILY_API_KEY="${TAVILY_API_KEY:-}"
export BACKEND_ORIGIN="http://127.0.0.1:${BACKEND_PORT}"

LAN_IP="$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || echo '')"

free_port() {
  local pids; pids="$(lsof -ti ":$1" 2>/dev/null || true)"
  if [ -n "$pids" ]; then kill $pids 2>/dev/null || true; sleep 1
    pids="$(lsof -ti ":$1" 2>/dev/null || true)"; [ -n "$pids" ] && kill -9 $pids 2>/dev/null || true; fi
}
pkill -f "uvicorn app.main:app" 2>/dev/null || true
pkill -f "next start" 2>/dev/null || true
pkill -f "next-server" 2>/dev/null || true
free_port "$BACKEND_PORT"; free_port "$FRONTEND_PORT"

_search_mode="$([ -n "$TAVILY_API_KEY" ] && echo "tavily (live facts)" || echo "mock (canned facts)")"
echo "▸ Live the Path — share mode  (provider=${LLM_PROVIDER}, tone=${TONE_MODEL}, search=${_search_mode})"

# --- backend (PRIVATE: localhost only) -------------------------------------
cd "$ROOT/backend"
if [ ! -d .venv ]; then
  uv venv --python 3.11 .venv
  uv pip install -r requirements.txt --python .venv
fi
echo "▸ backend (private) on 127.0.0.1:${BACKEND_PORT}"
.venv/bin/python -m uvicorn app.main:app --port "$BACKEND_PORT" --host 127.0.0.1 &
BACKEND_PID=$!

# --- frontend (production build, EXPOSED on all interfaces) -----------------
cd "$ROOT/frontend"
[ -d node_modules ] || npm install
# A *production* build is marked by .next/BUILD_ID. A `next dev` session (run.sh)
# also creates .next but never writes BUILD_ID, so checking the directory alone
# would wrongly skip the build and crash `next start`. Key off BUILD_ID instead.
if [ ! -f .next/BUILD_ID ] || [ "${REBUILD:-0}" = "1" ]; then
  echo "▸ building frontend (production build, ~30s)…"
  rm -rf .next
  BACKEND_ORIGIN="$BACKEND_ORIGIN" npm run build
fi
echo "▸ frontend (exposed) on 0.0.0.0:${FRONTEND_PORT}"
BACKEND_ORIGIN="$BACKEND_ORIGIN" ./node_modules/.bin/next start -H 0.0.0.0 -p "$FRONTEND_PORT" &
FRONTEND_PID=$!

# --- optional public tunnel ------------------------------------------------
TUNNEL_PID=""
PUBLIC_URL=""
TLOG="$(mktemp -t lp_tunnel.XXXX)"
if command -v cloudflared >/dev/null 2>&1; then
  echo "▸ opening a temporary public tunnel…"
  cloudflared tunnel --url "http://localhost:${FRONTEND_PORT}" > "$TLOG" 2>&1 &
  TUNNEL_PID=$!
  for _ in $(seq 1 30); do
    PUBLIC_URL="$(grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' "$TLOG" | head -1 || true)"
    [ -n "$PUBLIC_URL" ] && break
    sleep 1
  done
fi

cleanup() {
  echo; echo "▸ shutting down…"
  kill "$BACKEND_PID" "$FRONTEND_PID" ${TUNNEL_PID:+$TUNNEL_PID} 2>/dev/null || true
  free_port "$BACKEND_PORT"; free_port "$FRONTEND_PORT"
  rm -f "$TLOG" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

# --- wait for health, then announce ----------------------------------------
for _ in $(seq 1 40); do
  curl -s "http://localhost:${FRONTEND_PORT}/api/health" >/dev/null 2>&1 && break
  sleep 0.5
done

echo
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Live the Path is up. Backend stays private (127.0.0.1)."
echo
[ -n "$LAN_IP" ] && echo "  • Same Wi-Fi   →  http://${LAN_IP}:${FRONTEND_PORT}"
echo "  • This machine →  http://localhost:${FRONTEND_PORT}"
if [ -n "$PUBLIC_URL" ]; then
  echo "  • Anywhere     →  ${PUBLIC_URL}    (temporary public link)"
elif ! command -v cloudflared >/dev/null 2>&1; then
  echo
  echo "  For a friend on a DIFFERENT network, install a tunnel once:"
  echo "      brew install cloudflared   then re-run ./share.sh"
fi
echo
echo "  Stop everything (and close the link): Ctrl-C"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo
wait
