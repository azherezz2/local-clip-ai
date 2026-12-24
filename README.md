LOCAL-CLIP-AI

Local AI Video Clipper — Transcribe, Detect Highlights, Edit Clips, and Render Videos Locally.

A local-first AI video clipping application built with React, TypeScript, Python, FastAPI, Faster-Whisper, and Remotion.

Features

- Upload and manage video files.
- Transcribe videos using Faster-Whisper.
- Detect interesting highlights using local AI models.
- Preview videos and edit clip timestamps.
- Render clips using Remotion or FFmpeg.
- Manage local AI model directories.
- Monitor background jobs and rendering progress.
- Responsive dashboard for desktop and mobile.
- Indonesian and English interface.

Requirements

- Linux server
- Python 3.11 or 3.12
- Node.js 20+
- npm
- FFmpeg and ffprobe
- Recommended: 10 GB RAM or more for AI workloads, depending on model size.

Step 1: Install System Dependencies

Ubuntu / Debian

sudo apt update

sudo apt install -y git curl ffmpeg python3 python3-venv python3-pip build-essential

Check FFmpeg:

ffmpeg -version

Check Python:

python3 --version

Check Node.js:

node --version

Check npm:

npm --version

Install Node.js 20+ if it is not already installed.

Step 2: Clone the Repository

git clone https://github.com/azherezz2/local-clip-ai.git

Enter the project directory:

cd local-clip-ai

Step 3: Install Dependencies

Run the Linux installer:

bash scripts/install-linux.sh

Create the environment configuration:

cp .env.example .env

Edit configuration if needed:

nano .env

Step 4: Install Optional AI Dependencies

Activate the Python virtual environment:

source .venv/bin/activate

Install AI dependencies:

pip install -r requirements-ai.txt

Step 5: Download AI Models

Models are downloaded manually and registered in the application. The application does not automatically download model files.

LLM — Llama 3.2 3B Instruct

Hugging Face model:

https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct

Install Hugging Face CLI:

pip install -U huggingface_hub

Authenticate with Hugging Face:

hf auth login

Create the model directory:

mkdir -p models/llama-3.2-3b

Download the model:

hf download meta-llama/Llama-3.2-3B-Instruct --local-dir ./models/llama-3.2-3b

Note: This is a gated model. You must have access and accept the model license on Hugging Face.

Speech Recognition — Faster-Whisper Small

Hugging Face model:

https://huggingface.co/Systran/faster-whisper-small

Create the model directory:

mkdir -p models/whisper-small

Download the model:

hf download Systran/faster-whisper-small --local-dir ./models/whisper-small

Step 6: Configure Local Models

Open the application and register your downloaded model directories in the Model Manager.

Example directories:

models/
├── llama-3.2-3b/
└── whisper-small/

Available AI integrations depend on the installed dependencies and model compatibility.

- Hugging Face Transformers
- Native PyTorch adapter
- Faster-Whisper transcription

TensorRT support is not currently available as a working inference adapter.

Step 7: Start the Application

bash scripts/start-linux.sh

Open the dashboard:

http://YOUR_SERVER_IP:5173

Backend API:

http://YOUR_SERVER_IP:8000

API documentation:

http://YOUR_SERVER_IP:8000/docs

Step 8: Video Clipping Workflow

1. Open the dashboard.
2. Upload a video.
3. Select a transcription model.
4. Start transcription.
5. Generate AI highlights.
6. Review and adjust clip timestamps.
7. Preview the selected clips.
8. Render the final video.
9. Download the generated MP4.

Configuration

The application supports environment configuration through ".env".

Important settings include:

- "LOCAL_CLIPPER_MODEL_ROOTS" — allowed local model directories.
- "LOCAL_CLIPPER_MEDIA" — media storage directory.
- "LOCAL_CLIPPER_RENDERER" — rendering backend, including FFmpeg fallback.

Example:

LOCAL_CLIPPER_RENDERER=ffmpeg

Production Build

Build the frontend:

npm run build

The production frontend is generated in:

dist/

Configure your web server to serve "frontend/dist/" and proxy "/api" and "/ws" to the backend.

Current Limitations

Some features are still under development or require additional testing:

- TensorRT inference adapter is unavailable.
- Render cancellation and retry are unfinished.
- First-run administrator authentication is unfinished.
- Complete caption styling and template controls are unfinished.
- Full model loading progress is unfinished.
- SRT download through the UI is unfinished.
- Remotion rendering requires validation in the target host environment.
- Some AI dependencies may not install on Android or Termux.

Security: Authentication is not yet implemented. Do not expose this application to untrusted networks.

Tech Stack

Component| Technology
Frontend| React + TypeScript
Build Tool| Vite
Styling| Tailwind CSS
Backend| Python + FastAPI
Database| SQLite
Communication| WebSocket
Transcription| Faster-Whisper
AI Models| Hugging Face / PyTorch
Video Rendering| Remotion / FFmpeg

License

MIT License.
=======
Add your chosen project license before public distribution.	


## Automatic local model discovery

Put model folders beneath `models/` (or a directory in `LOCAL_CLIPPER_MODEL_ROOTS`). Startup scans recursively, opening Model Hub and the header refresh rescan immediately, a debounced watchdog rescans after filesystem changes, and a 60-second periodic scan is the fallback. No model is downloaded automatically. The Model Hub lists only installed compatible providers for complete model layouts; incomplete folders show the missing-file reason. Selection is persisted in SQLite while model weights remain lazily unloaded after restart.

Recognized layouts include complete Hugging Face config/tokenizer/weight sets, CTranslate2 Faster-Whisper folders, and individual GGUF files when `llama-cpp-python` is installed. Raw `.pt`/`.pth` files are not treated as standalone LLMs; native PyTorch requires a trusted `local_clip_model.py` adapter. TensorRT is not offered as a loadable provider. Model directories are scanned only inside configured roots.

Endpoints: `GET /api/models`, `POST /api/models/scan` (empty body uses configured roots), `GET /api/models/{id}`, `POST /api/models/{id}/select?provider=...`, `POST /api/models/{id}/load`, `POST /api/models/{id}/unload`, and `POST /api/models/{id}/test?prompt=...`. The scanner stores file metadata, estimated size, classification, compatibility, completeness and status in SQLite. Model file size does not guarantee that runtime memory will be sufficient.
>>>>>>> c34fd51 (feat: automatic local model discovery)


## Repository layout and commands

The React/Vite application is in `frontend/`. From the repository root, run `npm run install:all` to install frontend and optional Node runtime dependencies, `npm run frontend` for Vite, `npm run backend` for FastAPI (after creating `.venv` and installing `requirements.txt`), and `npm run build` for the production frontend build. Set `API_PROXY_TARGET` for the Vite development proxy when FastAPI is not at `127.0.0.1:8000`.
