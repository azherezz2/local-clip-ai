LOCAL-CLIPPER 🎬

Self-hosted Local AI Video Clipper

LOCAL-CLIPPER is a self-hosted AI video clipping platform. It uses local AI models to transcribe videos, detect interesting highlights, edit clips, and render short-form videos using Remotion.

Designed for Linux servers, KiosPanel, and CPU-first environments.

✨ Features

- Modern responsive web dashboard.
- Indonesian and English language support.
- Local AI Model Manager.
- Transformers provider.
- PyTorch provider.
- Optional TensorRT detection.
- Faster-Whisper transcription.
- AI highlight detection.
- Video upload and management.
- Clip preview and trimming.
- Remotion video rendering.
- Render queue with progress monitoring.
- SQLite persistence.
- CPU-first architecture.

🧰 Requirements

Dependency| Version
Python| 3.11 or 3.12
Node.js| 20+
npm| Compatible with Node.js
FFmpeg| Recent version
ffprobe| Included with FFmpeg
Git| Recent version

Recommended: Linux server with approximately 10 GB RAM. Actual model requirements depend on model size and configuration.

📥 Installation

1. Clone repository

git clone https://github.com/azherezz2/local-clip-ai.git

2. Enter project directory

cd local-clip-ai

3. Install application dependencies

bash scripts/install-linux.sh

4. Create environment configuration

cp .env.example .env

Edit configuration:

nano .env

Check the actual environment variable names in ".env.example" before changing paths or limits.

5. Activate Python environment

source .venv/bin/activate

6. Install optional AI dependencies

pip install -r requirements-ai.txt

🧠 AI MODEL INSTALLATION

LOCAL-CLIPPER does not automatically download large AI models. Download models separately and register their local directories in the dashboard.

Install Hugging Face CLI

pip install -U huggingface_hub

Login to Hugging Face

hf auth login

Create an access token at:

https://huggingface.co/settings/tokens

Do not share your access token.

---

1. Llama 3.2 3B Instruct

Model: "meta-llama/Llama-3.2-3B-Instruct"

Model page:

https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct

Requirements:

- Hugging Face account.
- Accept Meta's model license and access requirements.
- Valid Hugging Face authentication.

Create directory:

mkdir -p models/llama-3.2-3b

Download:

hf download meta-llama/Llama-3.2-3B-Instruct --local-dir ./models/llama-3.2-3b

---

2. Faster-Whisper Small

Model: "Systran/faster-whisper-small"

Model page:

https://huggingface.co/Systran/faster-whisper-small

Create directory:

mkdir -p models/whisper-small

Download:

hf download Systran/faster-whisper-small --local-dir ./models/whisper-small

---

📂 Model Directory Structure

local-clip-ai/
├── models/
│   ├── llama-3.2-3b/
│   │   ├── config.json
│   │   ├── tokenizer.json
│   │   └── model-*.safetensors
│   │
│   └── whisper-small/
│       ├── config.json
│       ├── model.bin
│       └── tokenizer.json
│
├── media/
├── backend/
├── frontend/
├── scripts/
└── README.md

The exact files depend on the downloaded model repository.

⚙️ AI PROVIDERS

Transformers

- Hugging Face Transformers.
- AutoTokenizer.
- AutoModelForCausalLM.
- Local model loading.
- CPU inference.
- Optional CUDA support.

PyTorch

- Native PyTorch integration.
- Compatible custom model implementation.
- CPU and optional CUDA inference.
- Requires "local_clip_model.py" implementing the project's documented interface.

TensorRT

- Optional NVIDIA acceleration.
- Requires compatible NVIDIA hardware and software.
- Engine adapter is not yet available in the current implementation.

Faster-Whisper

- CTranslate2 model format.
- Local transcription.
- Indonesian and English speech recognition.

🚀 Start LOCAL-CLIPPER

Activate the virtual environment:

cd ~/local-clip-ai
source .venv/bin/activate

Start:

bash scripts/start-linux.sh

🌐 Access Dashboard

Web UI:

http://SERVER_IP:5173

Backend API:

http://SERVER_IP:8000

API documentation:

http://SERVER_IP:8000/docs

Replace "SERVER_IP" with your KiosPanel server address.

🎞️ HOW TO USE

1. Open LOCAL-CLIPPER dashboard.
2. Open AI Models or Model Manager.
3. Add your local Llama model directory.
4. Select Transformers provider.
5. Load the model and test inference.
6. Open Clip Generator.
7. Upload your source video.
8. Select the local Faster-Whisper model directory.
9. Start transcription.
10. Run AI highlight detection.
11. Review and edit timestamps.
12. Open Clip Editor.
13. Select a video aspect ratio.
14. Choose an available Remotion composition.
15. Start rendering.
16. Download the generated MP4.

📐 VIDEO FORMATS

Format| Resolution
Shorts / Reels / TikTok| 720 × 1280
Full HD Vertical| 1080 × 1920
Landscape| 1920 × 1080
Square| 1080 × 1080

Actual rendering options depend on the available compositions and current implementation.

🖥️ RESOURCE OPTIMIZATION

Recommended for CPU-first servers:

- Render concurrency: 1.
- Load models only when needed.
- Avoid loading multiple large models simultaneously.
- Use smaller Whisper models when memory is limited.
- Monitor RAM before loading Llama 3.2 3B.
- Use FFmpeg fallback if Remotion's browser renderer is unavailable.

Llama 3.2 3B can require substantial memory. Do not assume it will fit into every 10 GB server configuration.

🔧 TROUBLESHOOTING

FFmpeg not found

Check:

ffmpeg -version
ffprobe -version

Hugging Face authentication error

Run:

hf auth login
hf auth whoami

Check that the model access requirements have been accepted.

Model not detected

Check:

ls -lah models/

Verify the model directory and provider compatibility.

Check RAM

free -h

Check disk usage

df -h
du -sh models/*

Stop application

Use "CTRL + C" in the terminal running the application.

⚠️ CURRENT LIMITATIONS

Some functionality depends on available hardware, model compatibility, and installed native libraries.

Consult the current source code and project tests for the actual implementation status.

Known limitations in the initial release:

- TensorRT engine adapter unavailable.
- Authentication not implemented.
- Some rendering controls remain unfinished.
- Actual rendering requires a supported browser environment.
- Some integrations may not have been runtime-tested on every Linux host.

📜 LICENSE

Add the selected project license before public distribution.

---

LOCAL-CLIPPER — Your videos. Your models. Your server.
