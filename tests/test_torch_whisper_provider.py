import sys
import types
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

from backend.providers.torch_whisper_provider import TorchWhisperProvider


class TorchWhisperProviderTests(unittest.TestCase):
    def test_download_uses_openai_whisper_checkpoint_cache(self):
        calls = []
        whisper = types.ModuleType('whisper')
        whisper._MODELS = {'small': 'https://models.invalid/small.pt'}
        whisper._download = lambda url, root, in_memory=False: calls.append((url, root, in_memory)) or root + '/small.pt'
        with patch.dict(sys.modules, {'whisper': whisper}):
            result = TorchWhisperProvider().ensure_downloaded('small')
        self.assertTrue(result.endswith('/.cache/whisper/small.pt'))
        self.assertEqual(calls[0][0], whisper._MODELS['small'])
        self.assertFalse(calls[0][2])

    def test_load_and_transcribe_returns_timestamped_segments(self):
        class Model:
            device = 'cpu'
            def transcribe(self, path, **kwargs):
                self.call = (path, kwargs)
                return {'language': 'id', 'segments': [{'start': 1, 'end': 2.5, 'text': ' Halo '}]}
        whisper = types.ModuleType('whisper')
        whisper._MODELS = {'small': 'checkpoint'}
        whisper.load_model = lambda name, device='cpu': Model()
        with patch.dict(sys.modules, {'whisper': whisper}):
            provider = TorchWhisperProvider(); provider.load_model('small')
            result = provider.transcribe('/video.mp4', 'id')
        self.assertEqual(result['segments'], [{'start': 1.0, 'end': 2.5, 'text': 'Halo'}])
        self.assertEqual(result['language'], 'id')
        self.assertEqual(provider.get_model_info()['runtime'], 'PyTorch')

    def test_rejects_unknown_model_without_downloading(self):
        whisper = types.ModuleType('whisper'); whisper._MODELS = {'small': 'checkpoint'}
        with patch.dict(sys.modules, {'whisper': whisper}):
            with self.assertRaisesRegex(ValueError, 'Unsupported Whisper model size'):
                TorchWhisperProvider().ensure_downloaded('made-up-model')

    def test_download_status_checks_the_provider_managed_cache(self):
        whisper = types.ModuleType('whisper')
        whisper._MODELS = {'small': 'https://models.invalid/checksum-small.pt'}
        with tempfile.TemporaryDirectory() as folder, patch.dict(sys.modules, {'whisper': whisper}), patch('os.path.expanduser', return_value=folder):
            provider = TorchWhisperProvider()
            self.assertFalse(provider.is_downloaded('small'))
            checkpoint = Path(folder) / '.cache' / 'whisper' / 'checksum-small.pt'
            checkpoint.parent.mkdir(parents=True); checkpoint.write_bytes(b'checkpoint')
            self.assertTrue(provider.is_downloaded('small'))


if __name__ == '__main__':
    unittest.main()
