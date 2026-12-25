import json
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend import main


class StreamProvider:
    def __init__(self, response): self.response = response
    def generate_stream(self, prompt, **kwargs): yield self.response


class UGCAndSchedulerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.db = Path(self.tmp.name) / 'features.sqlite3'
        with sqlite3.connect(self.db) as c:
            c.execute('CREATE TABLE videos(id TEXT PRIMARY KEY,name TEXT,duration REAL)')
            c.execute('INSERT INTO videos VALUES(?,?,?)', ('vid1', 'product.mp4', 40))
            c.execute('CREATE TABLE jobs(id TEXT PRIMARY KEY,kind TEXT,status TEXT,progress INTEGER,created_at TEXT DEFAULT CURRENT_TIMESTAMP,error TEXT,renderer TEXT,scheduled_at TEXT,task_json TEXT)')
            c.execute('CREATE TABLE job_events(id INTEGER PRIMARY KEY AUTOINCREMENT,job_id TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP,level TEXT,message TEXT)')
        self.db_patch = patch.object(main, 'DB', self.db); self.db_patch.start()
        self.executor_patch = patch.object(main._executor, 'submit'); self.submitter=self.executor_patch.start()
        self.client = TestClient(main.app)

    def tearDown(self):
        self.client.close(); self.executor_patch.stop(); self.db_patch.stop(); self.tmp.cleanup()

    def test_ugc_script_is_validated_and_fits_source_video(self):
        draft = {'hook': 'A useful hook', 'script': 'Product intro. Use it now.', 'cta': 'Try it.', 'scenes': [
            {'start_time': 0, 'end_time': 8, 'narration': 'Here is the product.', 'overlay_text': 'Meet it', 'visual_direction': 'Show packaging'},
            {'start_time': 30, 'end_time': 80, 'narration': 'See how it works.', 'overlay_text': 'Simple', 'visual_direction': 'Use it'},
        ]}
        with patch.object(main, 'ACTIVE_PROVIDER', StreamProvider(json.dumps(draft))):
            response = self.client.post('/api/ugc/generate', json={'product': 'A reusable bottle', 'video_id': 'vid1', 'duration_seconds': 60})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['scenes'][1]['end'], 40)

    def test_ugc_rejects_invalid_model_json(self):
        with patch.object(main, 'ACTIVE_PROVIDER', StreamProvider('not json')):
            response = self.client.post('/api/ugc/generate', json={'product': 'A product'})
        self.assertEqual(response.status_code, 502)

    def test_ugc_stream_emits_tokens_and_only_returns_validated_result(self):
        draft = {'hook': 'Hook', 'script': 'Script', 'cta': 'Try it', 'scenes': [
            {'start_time': 0, 'end_time': 5, 'narration': 'Scene narration', 'overlay_text': 'Overlay', 'visual_direction': 'Show product'}
        ]}
        raw = json.dumps(draft)

        class ChunkProvider:
            def generate_stream(self, prompt, **kwargs):
                yield raw[:20]
                yield raw[20:]

        with patch.object(main, 'ACTIVE_PROVIDER', ChunkProvider()):
            response = self.client.post('/api/ugc/generate', json={'product': 'A product', 'stream': True})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn('application/x-ndjson', response.headers['content-type'])
        events = [json.loads(line) for line in response.text.splitlines()]
        self.assertEqual(events[0]['type'], 'start')
        self.assertEqual([event['type'] for event in events].count('token'), 2)
        self.assertEqual(events[-1]['type'], 'result')
        self.assertEqual(events[-1]['data']['scenes'][0]['end'], 5)

    def test_ugc_stream_reports_invalid_provider_output_without_fake_result(self):
        with patch.object(main, 'ACTIVE_PROVIDER', StreamProvider('not json')):
            response = self.client.post('/api/ugc/generate', json={'product': 'A product', 'stream': True})
        events = [json.loads(line) for line in response.text.splitlines()]
        self.assertEqual(events[-1]['type'], 'error')
        self.assertNotIn('result', [event['type'] for event in events])

    def test_schedule_persists_render_payload_and_logs_state(self):
        when = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
        payload = {'scheduled_at': when, 'render': {'video_id': 'vid1', 'start_time': 0, 'end_time': 15}}
        response = self.client.post('/api/render/schedule', json=payload)
        self.assertEqual(response.status_code, 200, response.text)
        job_id = response.json()['id']
        with sqlite3.connect(self.db) as c:
            row = c.execute('SELECT status,task_json FROM jobs WHERE id=?', (job_id,)).fetchone()
            event_count = c.execute('SELECT COUNT(*) FROM job_events WHERE job_id=?', (job_id,)).fetchone()[0]
        self.assertEqual(row[0], 'scheduled'); self.assertIn('vid1', row[1]); self.assertGreaterEqual(event_count, 1)
        logs = self.client.get(f'/api/jobs/{job_id}/logs').json()['logs']
        self.assertTrue(any('scheduled' in item['message'] for item in logs))
        far_future = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
        self.assertEqual(main.dispatch_scheduled_jobs(now=far_future), 1)
        self.submitter.assert_called_once()
        with sqlite3.connect(self.db) as c:
            self.assertEqual(c.execute('SELECT status FROM jobs WHERE id=?', (job_id,)).fetchone()[0], 'queued')

    def test_scheduler_rejects_past_or_timezone_free_time(self):
        past = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
        response = self.client.post('/api/render/schedule', json={'scheduled_at': past, 'render': {'video_id': 'vid1', 'start_time': 0, 'end_time': 5}})
        self.assertEqual(response.status_code, 422)
        response = self.client.post('/api/render/schedule', json={'scheduled_at': '2030-01-01T12:00:00', 'render': {'video_id': 'vid1', 'start_time': 0, 'end_time': 5}})
        self.assertEqual(response.status_code, 422)


if __name__ == '__main__': unittest.main()
