**LOCAL-CLIPPER-AI**

Self-hosted local AI video clipping platform with a modern responsive dashboard.

LOCAL-CLIPPER helps you turn long videos into short-form content using local AI models, automatic transcription, highlight detection, and Remotion rendering.

Features

- Responsive web dashboard for desktop, tablet, and mobile.
- Indonesian and English interface.
- Local AI model discovery.
- Transformers and PyTorch provider architecture.
- Faster-Whisper transcription.
- AI-powered highlight detection.
- Video preview and trimming.
- Remotion video compositions.
- Persistent render queue.
- SQLite database.
- CPU-first architecture.

Requirements

- Python 3.11 or 3.12.
- Node.js 20 or newer.
- npm.
- FFmpeg and ffprobe.
- Linux server.
- Sufficient RAM and disk space for selected AI models.

Installation

Clone the repository:

``git clone https://github.com/azherezz2/local-clipper.git
cd local-clipper``

Install dependencies:

``bash scripts/install-linux.sh``

Configure environment:

``cp .env.example .env``

Create Python environment if not already created:
``
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
npm install``

AI Model Installation

Models are not downloaded automatically.

Create model directories:
``
mkdir -p models/llama-3.2-3b
mkdir -p models/whisper-small
``
1. Llama 3.2 3B Instruct

Hugging Face:
https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct

Requirements:

- Hugging Face account.
- Access approval and acceptance of Meta model terms.
- Hugging Face access token.

Install download utility:

``pip install -U huggingface_hub``

Authenticate:

``hf auth login``

Download:
``
hf download meta-llama/Llama-3.2-3B-Instruct \
  --local-dir ./models/llama-3.2-3b
``
2. Faster-Whisper Small

Hugging Face:
https://huggingface.co/Systran/faster-whisper-small

Download:
``
hf download Systran/faster-whisper-small \
  --local-dir ./models/whisper-small
``
Model Providers

Transformers

- Supports compatible local Hugging Face causal language models.
- Supports CPU and compatible GPU inference.

PyTorch

- Requires a compatible model implementation.
- Uses the documented "local_clip_model.py" interface.

TensorRT

- Optional NVIDIA acceleration.
- Engine adapter availability depends on the project version.

Faster-Whisper

- Requires a compatible local CTranslate2 model directory.

Model Configuration

Use the actual model directories in the Model Manager:

models/llama-3.2-3b
models/whisper-small

Check model storage:
``
du -sh models/*
``
WARNING: Large models may exceed available system RAM. Check memory requirements before loading.

Run Application

Start:
`
bash scripts/start-linux.sh
`
Web UI:
`
http://SERVER_IP:5173
`
API:
`
http://SERVER_IP:8000
`
API documentation:
`
http://SERVER_IP:8000/docs
`
Video Workflow

1. Open the dashboard.
2. Add a local language model.
3. Select Transformers or PyTorch.
4. Load the model.
5. Add a source video.
6. Transcribe using Faster-Whisper.
7. Generate highlights.
8. Edit clip timestamps.
9. Select a Remotion composition.
10. Render and download MP4.

Limitations

Some features may depend on installed native libraries, available hardware, and compatible local models.

Check the current project status and README before deployment.

License

Add your chosen project license before public distribution.	
