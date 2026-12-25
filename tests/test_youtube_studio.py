import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend import main


class StudioProvider:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def generate_stream(self, prompt, **options):
        self.calls.append((prompt, options))
        yield self.response


class YouTubeStudioTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / 'studio.sqlite3'
        with sqlite3.connect(self.db) as connection:
            connection.execute('CREATE TABLE videos(id TEXT PRIMARY KEY,name TEXT,duration REAL)')
            connection.execute('CREATE TABLE transcripts(video_id TEXT PRIMARY KEY,language TEXT,data TEXT)')
            connection.execute('INSERT INTO videos VALUES(?,?,?)', ('v1', 'Interview.mp4', 90))
            connection.execute('INSERT INTO transcripts VALUES(?,?,?)', ('v1', 'id', json.dumps({'segments': [{'start': 0, 'end': 3, 'text': 'Opening idea'}, {'start': 42, 'end': 50, 'text': 'Main lesson'}]})))
        result = {'titles': ['A grounded title', 'A second title', 'A grounded title'], 'description': 'Description from the transcript.', 'tags': ['creator', '#video'], 'chapters': [{'time': 0, 'title': 'Intro'}, {'time': 42, 'title': 'Main lesson'}, {'time': 99, 'title': 'Out of range'}]}
        self.fake = StudioProvider(json.dumps(result))
        self.db_patch = patch.object(main, 'DB', self.db)
        self.provider_patch = patch.object(main, 'ACTIVE_PROVIDER', self.fake)
        self.db_patch.start(); self.provider_patch.start()
        self.client = TestClient(main.app)

    def tearDown(self):
        self.client.close(); self.provider_patch.stop(); self.db_patch.stop(); self.temp.cleanup()

    def test_metadata_uses_transcript_and_clamps_chapters(self):
        response = self.client.post('/api/studio/generate', json={'video_id': 'v1'})
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        self.assertEqual(payload['source'], 'ollama-transcript')
        self.assertEqual(payload['titles'], ['A grounded title', 'A second title'])
        self.assertEqual(payload['chapters'], [{'time': 0, 'title': 'Intro'}, {'time': 42, 'title': 'Main lesson'}])
        self.assertIn('Opening idea', self.fake.calls[0][0])
        self.assertIn('only in the supplied video transcript', self.fake.calls[0][1]['system_prompt'])

    def test_missing_model_reports_blocker(self):
        with patch.object(main, 'ACTIVE_PROVIDER', None):
            response = self.client.post('/api/studio/generate', json={'video_id': 'v1'})
        self.assertEqual(response.status_code, 503)

    def test_invalid_provider_json_fails_instead_of_returning_success(self):
        with patch.object(main, 'ACTIVE_PROVIDER', StudioProvider('{bad json')):
            response = self.client.post('/api/studio/generate', json={'video_id': 'v1'})
        self.assertEqual(response.status_code, 502)

    def test_video_without_transcript_reports_filename_context(self):
        result = {'titles': ['Title'], 'description': 'Description', 'tags': [], 'chapters': []}
        with sqlite3.connect(self.db) as connection:
            connection.execute('DELETE FROM transcripts WHERE video_id=?', ('v1',))
        with patch.object(main, 'ACTIVE_PROVIDER', StudioProvider(json.dumps(result))):
            response = self.client.post('/api/studio/generate', json={'video_id': 'v1'})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['source'], 'ollama-filename')


if __name__ == '__main__':
    unittest.main()
