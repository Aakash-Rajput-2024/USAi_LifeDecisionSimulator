#!/usr/bin/env bash
# Live the Path — PRO mode. Same stack as ./run.sh, but the LLM answers from
# free cloud API keys instead of a local model, with automatic rotation and a
# local fallback when free tiers run out.
#
#   ./prorun.sh                       # cloud (keys from backend/.env.cloud) → ollama → mock
#   LLM_PROVIDER=ollama ./prorun.sh   # force local model anyway
#   LLM_PROVIDER=mock   ./prorun.sh   # force the offline deterministic provider
#
# Keys: put them in  backend/.env.cloud  (gitignored). Set ANY ONE provider and
# this works; set several and they rotate as tiers exhaust. See
# backend/.env.cloud.example for every supported free provider.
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
# Heavy/light still apply to the LOCAL fallback if every cloud backend is exhausted.
export LLM_MODEL="${LLM_MODEL:-qwen3:8b}"

# --- pre-flight: warn if cloud is selected but no API key is present ---------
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

echo "▸ Live the Path — PRO  (provider=${LLM_PROVIDER}, order=${CLOUD_PROVIDER_ORDER:-default})"

# --- free any stale instances / ports --------------------------------------
free_port() {
  local port="$1" pids
  pids="$(lsof -ti ":${port}" 2>/dev/null || true)"
  if [ -n "$pids" ]; then
    echo "▸ freeing port ${port} (killing: ${pids//$'\n'/ })"
    kill $pids 2>/dev/null || true
    sleep 1
    pids="$(lsof -ti ":${port}" 2>/dev/null || true)"
    [ -n "$pids" ] && kill -9 $pids 2>/dev/null || true
  fi
}
pkill -f "uvicorn app.main:app" 2>/dev/null || true
pkill -f "next dev" 2>/dev/null || true
free_port "$BACKEND_PORT"
free_port "$FRONTEND_PORT"

# --- backend ---------------------------------------------------------------
cd "$ROOT/backend"
if [ ! -d .venv ]; then
  echo "▸ creating backend venv…"
  uv venv --python 3.11 .venv
  uv pip install -r requirements.txt --python .venv
fi
echo "▸ starting backend on :${BACKEND_PORT}"
.venv/bin/python -m uvicorn app.main:app --port "$BACKEND_PORT" --host 127.0.0.1 &
BACKEND_PID=$!

# --- frontend --------------------------------------------------------------
cd "$ROOT/frontend"
if [ ! -d node_modules ]; then
  echo "▸ installing frontend deps…"
  npm install
fi
echo "▸ starting frontend on :${FRONTEND_PORT}"
NEXT_PUBLIC_API_BASE="http://localhost:${BACKEND_PORT}" npm run dev -- -p "$FRONTEND_PORT" &
FRONTEND_PID=$!

cleanup() {
  echo; echo "▸ shutting down…"
  kill "$BACKEND_PID" "$FRONTEND_PID" 2>/dev/null || true
  free_port "$BACKEND_PORT"
  free_port "$FRONTEND_PORT"
}
trap cleanup EXIT INT TERM

# --- wait for health, then announce ----------------------------------------
echo "▸ waiting for backend…"
for _ in $(seq 1 40); do
  if curl -s "http://localhost:${BACKEND_PORT}/api/health" >/dev/null 2>&1; then
    break
  fi
  sleep 0.5
done
PROVIDER="$(curl -s "http://localhost:${BACKEND_PORT}/api/health" 2>/dev/null || echo '?')"

echo
echo "  ✓ stack up  —  provider: ${PROVIDER}"
echo "  ✓ open   http://localhost:${FRONTEND_PORT}"
echo "  ✓ api    http://localhost:${BACKEND_PORT}/api/health"
echo "  (Ctrl-C to stop both)"
echo
wait
