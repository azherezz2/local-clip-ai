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

if [[ -z "${LOCAL_CLIPPER_MODEL_ROOTS:-}" && -f .env ]]; then
  # Read only this non-secret setting from .env; never source or print the file.
  model_roots_line="$(sed -n 's/^[[:space:]]*LOCAL_CLIPPER_MODEL_ROOTS[[:space:]]*=[[:space:]]*//p' .env | tail -n 1)"
  model_roots_line="${model_roots_line%$'\r'}"
  if [[ "$model_roots_line" == \"*\" ]]; then model_roots_line="${model_roots_line#\"}"; model_roots_line="${model_roots_line%\"}"
  elif [[ "$model_roots_line" == \'*\' ]]; then model_roots_line="${model_roots_line#\'}"; model_roots_line="${model_roots_line%\'}"
  fi
  LOCAL_CLIPPER_MODEL_ROOTS="$model_roots_line"
fi
LOCAL_CLIPPER_MODEL_ROOTS="${LOCAL_CLIPPER_MODEL_ROOTS:-./models}"
MODEL_ROOT="${LOCAL_CLIPPER_MODEL_ROOTS%%:*}"
MODEL_ROOT="${MODEL_ROOT:-./models}"
WHISPER_MODEL_SIZE="${WHISPER_MODEL_SIZE:-small}"

case "$WHISPER_MODEL_SIZE" in
  tiny|tiny.en|base|base.en|small|small.en|medium|medium.en|large-v2|large-v3|large-v3-turbo) ;;
  *) fail "Unsupported WHISPER_MODEL_SIZE '$WHISPER_MODEL_SIZE'. Use tiny, base, small, medium, large-v2, large-v3, or large-v3-turbo (optional .en variants for the first four)." ;;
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

MODEL_DIR="$MODEL_ROOT/faster-whisper-$WHISPER_MODEL_SIZE"
mkdir -p "$MODEL_DIR"
say "Installing Hugging Face model downloader..."
"$VENV_PYTHON" -m pip install 'huggingface-hub>=0.27,<1'
say "Preparing Faster-Whisper model '$WHISPER_MODEL_SIZE' in $MODEL_DIR ..."
"$VENV_PYTHON" - "$WHISPER_MODEL_SIZE" "$MODEL_DIR" <<'PY'
import sys
from pathlib import Path

size, target_text = sys.argv[1:]
target = Path(target_text).expanduser().resolve()
required = (target / "model.bin", target / "config.json")
if not all(path.is_file() and path.stat().st_size > 0 for path in required):
    try:
        from huggingface_hub import snapshot_download
    except ImportError as exc:
        raise SystemExit("huggingface-hub is unavailable; install requirements-ai.txt first") from exc
    snapshot_download(
        repo_id=f"Systran/faster-whisper-{size}",
        local_dir=str(target),
        allow_patterns=[
            "config.json", "model.bin", "tokenizer.json", "preprocessor_config.json",
            "vocabulary.json", "vocabulary.*", "merges.txt",
        ],
    )
if not all(path.is_file() and path.stat().st_size > 0 for path in required):
    raise SystemExit(f"Downloaded model is incomplete: {target}")
if not ((target / "tokenizer.json").is_file() or (target / "vocabulary.json").is_file()):
    raise SystemExit(f"Model tokenizer/vocabulary is missing: {target}")
if not (target / "preprocessor_config.json").is_file():
    raise SystemExit(f"Model preprocessor config is missing: {target}")
print(f"Faster-Whisper model files are present: {target}")
PY

say "Installing optional Faster-Whisper runtime requirements..."
if ! "$VENV_PYTHON" -m pip install -r requirements-ai.txt; then
  fail "requirements-ai.txt could not be installed. On Android/Termux, CTranslate2 may not provide a compatible wheel; the model files were downloaded, but transcription will not work until a supported Faster-Whisper runtime is available."
fi

say "Setup complete. Model root: $MODEL_ROOT"
say "Whisper model: $MODEL_DIR"
say "The app reads OLLAMA_API_URL and OLLAMA_API_KEY on the backend; this script does not print or modify either value."
