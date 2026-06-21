#!/usr/bin/env bash
# Live the Path — one command to run the whole stack (backend + frontend).
#
#   ./run.sh                      # auto provider (uses qwen3:8b if pulled, else mock)
#   LLM_PROVIDER=mock   ./run.sh  # force the deterministic, offline-safe demo provider
#   LLM_PROVIDER=ollama ./run.sh  # force the local reasoning model
#
# Always frees ports 8000/3000 first, so it never fails with "address in use".
#
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-3000}"
export LLM_PROVIDER="${LLM_PROVIDER:-auto}"
export LLM_MODEL="${LLM_MODEL:-qwen3:8b}"

echo "▸ Live the Path  (provider=${LLM_PROVIDER}, model=${LLM_MODEL})"

# --- free any stale instances / ports --------------------------------------
free_port() {
  local port="$1"
  local pids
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
