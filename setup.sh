#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

say() { printf '%s\n' "$*"; }
fail() { printf 'Setup failed: %s\n' "$*" >&2; exit 1; }

command -v node >/dev/null 2>&1 || fail "Node.js is required. Install it with your system package manager first."
command -v npm >/dev/null 2>&1 || fail "npm is required. Install it with your system package manager first."

PYTHON_BIN="${PYTHON_BIN:-}"
if [[ -z "$PYTHON_BIN" ]]; then
  if command -v python3 >/dev/null 2>&1; then PYTHON_BIN="$(command -v python3)"
  elif command -v python >/dev/null 2>&1; then PYTHON_BIN="$(command -v python)"
  else fail "Python 3 is required. Install it with your system package manager first."
  fi
fi
[[ -x "$PYTHON_BIN" || -n "$(command -v "$PYTHON_BIN" 2>/dev/null || true)" ]] || fail "Python executable not found: $PYTHON_BIN"

WHISPER_MODEL_SIZE="${WHISPER_MODEL_SIZE:-small}"

case "$WHISPER_MODEL_SIZE" in
  tiny|tiny.en|base|base.en|small|small.en|medium|medium.en|large|turbo) ;;
  *) fail "Unsupported WHISPER_MODEL_SIZE '$WHISPER_MODEL_SIZE'. Use tiny, base, small, medium, large, or turbo." ;;
esac

VENV_DIR="${VENV_DIR:-.venv}"
if [[ ! -x "$VENV_DIR/bin/python" ]]; then
  say "Creating Python virtual environment at $VENV_DIR"
  "$PYTHON_BIN" -m venv "$VENV_DIR" || fail "Could not create a venv. On Termux, install python-venv if your distribution provides it."
fi
VENV_PYTHON="$ROOT_DIR/$VENV_DIR/bin/python"

say "Installing backend requirements..."
"$VENV_PYTHON" -m pip install -r requirements.txt

say "Installing frontend and runtime package.json dependencies..."
npm --prefix frontend ci --no-audit --no-fund
npm --prefix runtime install --no-audit --no-fund

say "Verifying PyTorch Whisper runtime requirements..."
if ! "$VENV_PYTHON" -m pip install -r requirements-ai.txt; then
  fail "requirements-ai.txt could not be installed. PyTorch and OpenAI Whisper need compatible Python wheels for this platform; transcription and provider-managed model download require that runtime."
fi

say "Setup complete. Open Model Hub and click Download model to fetch Whisper '$WHISPER_MODEL_SIZE' onto the server when you are ready."
say "The backend calls OLLAMA_API_URL/api/chat directly and sends OLLAMA_API_KEY as a bearer token when configured."
