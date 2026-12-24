#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -f .env ]]; then set -a; . ./.env; set +a; fi
PYTHON_BIN="${PYTHON_BIN:-}"
if [[ -z "$PYTHON_BIN" ]]; then
  if [[ -x .venv/bin/python ]]; then PYTHON_BIN=".venv/bin/python"
  elif command -v python3 >/dev/null 2>&1; then PYTHON_BIN="python3"
  else PYTHON_BIN="python"
  fi
fi
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then echo "Python executable not found: $PYTHON_BIN" >&2; exit 1; fi
API_HOST="${API_HOST:-0.0.0.0}"
API_PORT="${API_PORT:-8000}"
WEB_HOST="${WEB_HOST:-0.0.0.0}"
WEB_PORT="${WEB_PORT:-5173}"
export API_PROXY_TARGET="${API_PROXY_TARGET:-http://127.0.0.1:${API_PORT}}"
export LOCAL_CLIPPER_MODEL_ROOTS="${LOCAL_CLIPPER_MODEL_ROOTS:-./models}"
"$PYTHON_BIN" -m uvicorn backend.main:app --host "$API_HOST" --port "$API_PORT" &
api_pid=$!
cleanup(){ kill "$api_pid" 2>/dev/null || true; wait "$api_pid" 2>/dev/null || true; }
trap cleanup EXIT INT TERM
npm --prefix frontend run dev -- --host "$WEB_HOST" --port "$WEB_PORT" &
web_pid=$!
cleanup(){ kill "$api_pid" "$web_pid" 2>/dev/null || true; wait "$api_pid" "$web_pid" 2>/dev/null || true; }
trap cleanup EXIT INT TERM
wait "$web_pid"
