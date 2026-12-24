#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
command -v python3 >/dev/null || { echo 'python3 required'; exit 1; }
command -v node >/dev/null || { echo 'Node.js required'; exit 1; }
command -v ffmpeg >/dev/null || { echo 'Install FFmpeg from your Linux distribution'; exit 1; }
python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
npm --prefix frontend ci
npm --prefix runtime install
mkdir -p data/media models
echo 'Base installation complete. Optional AI dependencies: pip install -r requirements-ai.txt'
