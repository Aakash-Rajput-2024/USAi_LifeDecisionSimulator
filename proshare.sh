#!/usr/bin/env bash
# Share Live the Path — PRO mode. Same as ./share.sh (backend stays private on
# 127.0.0.1, only the frontend is exposed), but the LLM answers from free cloud
# API keys with rotation + local fallback — so a friend on a weak machine, or no
# Ollama at all, still gets real model output.
#
# Usage:
#   ./proshare.sh                      # cloud keys → ollama → mock; LAN + tunnel
#   LLM_PROVIDER=ollama ./proshare.sh  # force local model
#   REBUILD=1 ./proshare.sh            # force a fresh production build
#
# Keys live in backend/.env.cloud (gitignored). See backend/.env.cloud.example.
#
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-3000}"

# --- load cloud API keys (without overriding anything already in your env) ---
ENV_CLOUD="$ROOT/backend/.env.cloud"
if [ -f "$ENV_CLOUD" ]; then
  echo "▸ loading cloud keys from backend/.env.cloud"
  set -a; . "$ENV_CLOUD"; set +a
else
  echo "▸ no backend/.env.cloud found — copy backend/.env.cloud.example and add a key."
fi

export LLM_PROVIDER="${LLM_PROVIDER:-cloud}"
export LLM_MODEL="${LLM_MODEL:-qwen3:8b}"
export BACKEND_ORIGIN="http://127.0.0.1:${BACKEND_PORT}"

# --- pre-flight: warn if cloud is selected but no API key is present ---------
# Otherwise the app silently degrades to local/mock and you'd think it's broken.
if [ "${LLM_PROVIDER}" = "cloud" ]; then
  _has_key=""
  for v in GROQ_API_KEY GROQ_API_KEYS GEMINI_API_KEY GOOGLE_API_KEY GEMINI_API_KEYS \
           CEREBRAS_API_KEY CEREBRAS_API_KEYS OPENROUTER_API_KEY OPENROUTER_API_KEYS \
           MISTRAL_API_KEY MISTRAL_API_KEYS TOGETHER_API_KEY TOGETHER_API_KEYS; do
    [ -n "${!v:-}" ] && { _has_key=1; break; }
  done
  if [ -n "$_has_key" ]; then
    echo "▸ cloud key detected — the LLM will answer from a hosted free-tier model."
  else
    echo "⚠ no cloud API key found (backend/.env.cloud). The app will still run, but the"
    echo "  LLM degrades to local Ollama (if pulled), else the offline mock — NOT the API."
    echo "  Add ONE free key, e.g.  GROQ_API_KEY=…  → see backend/.env.cloud.example."
  fi
fi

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

echo "▸ Live the Path — PRO share mode  (provider=${LLM_PROVIDER}, order=${CLOUD_PROVIDER_ORDER:-default})"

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
echo "  Live the Path (PRO) is up. Backend stays private (127.0.0.1)."
echo
[ -n "$LAN_IP" ] && echo "  • Same Wi-Fi   →  http://${LAN_IP}:${FRONTEND_PORT}"
echo "  • This machine →  http://localhost:${FRONTEND_PORT}"
if [ -n "$PUBLIC_URL" ]; then
  echo "  • Anywhere     →  ${PUBLIC_URL}    (temporary public link)"
elif ! command -v cloudflared >/dev/null 2>&1; then
  echo
  echo "  For a friend on a DIFFERENT network, install a tunnel once:"
  echo "      brew install cloudflared   then re-run ./proshare.sh"
fi
echo
echo "  Stop everything (and close the link): Ctrl-C"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo
wait
