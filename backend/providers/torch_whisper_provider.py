"""OpenAI Whisper speech recognition through the PyTorch Python package."""
import os
from pathlib import Path
from urllib.parse import urlsplit


class TorchWhisperProvider:
    def __init__(self):
        self.model = None
        self.model_name = None

    def ensure_downloaded(self, model_size='small'):
        import whisper
        if model_size not in whisper._MODELS:
            raise ValueError(f'Unsupported Whisper model size: {model_size}')
        cache_root=os.path.join(os.path.expanduser('~'),'.cache','whisper')
        return str(whisper._download(whisper._MODELS[model_size],cache_root,in_memory=False))

    def is_downloaded(self, model_size='small'):
        import whisper
        if model_size not in whisper._MODELS:
            raise ValueError(f'Unsupported Whisper model size: {model_size}')
        filename=os.path.basename(urlsplit(whisper._MODELS[model_size]).path)
        return Path(os.path.expanduser('~'),'.cache','whisper',filename).is_file()

    def load_model(self, model_size='small', device='cpu'):
        import whisper
        if model_size not in whisper._MODELS:
            raise ValueError(f'Unsupported Whisper model size: {model_size}')
        self.model = whisper.load_model(model_size, device=device)
        self.model_name = model_size

    def transcribe(self, path, language=None):
        if self.model is None:
            raise RuntimeError('No PyTorch Whisper model is loaded')
        options = {'fp16': bool(getattr(self.model, 'device', None) and str(self.model.device).startswith('cuda'))}
        if language:
            options['language'] = language
        result = self.model.transcribe(str(path), **options)
        return {
            'language': result.get('language') or language or 'unknown',
            'language_probability': None,
            'segments': [
                {'start': float(segment['start']), 'end': float(segment['end']), 'text': str(segment.get('text', '')).strip()}
                for segment in result.get('segments', [])
            ],
        }

    def unload_model(self):
        self.model = None

    def get_model_info(self):
        return {'loaded': self.model is not None, 'model': self.model_name, 'task': 'speech recognition', 'runtime': 'PyTorch'}

    def generate(self, *args, **kwargs):
        raise RuntimeError('PyTorch Whisper performs transcription, not text generation')
