#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
. .venv/bin/activate
if [[ -f .env ]]; then set -a; . ./.env; set +a; fi
export LOCAL_CLIPPER_MODEL_ROOTS="${LOCAL_CLIPPER_MODEL_ROOTS:-./models}"
uvicorn backend.main:app --host "${API_HOST:-0.0.0.0}" --port "${API_PORT:-8000}" &
api_pid=$!
trap 'kill "$api_pid" 2>/dev/null || true' EXIT INT TERM
npm --prefix frontend run dev -- --host "${WEB_HOST:-0.0.0.0}" --port "${WEB_PORT:-5173}"
