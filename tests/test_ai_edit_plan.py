import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend import main


class FakeEditorProvider:
 def __init__(self, response):self.response=response;self.calls=[]
 def generate_stream(self, prompt, **options):
  self.calls.append((prompt,options))
  for start in range(0,len(self.response),12):yield self.response[start:start+12]


class AIEditPlanTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.db=Path(self.temp.name)/'editor.sqlite3'
  with sqlite3.connect(self.db) as connection:
   connection.execute('CREATE TABLE videos(id TEXT PRIMARY KEY,name TEXT,duration REAL)')
   connection.execute('CREATE TABLE transcripts(video_id TEXT PRIMARY KEY,language TEXT,data TEXT)')
   connection.execute('CREATE TABLE editor_timelines(video_id TEXT PRIMARY KEY,fps INTEGER,data TEXT,updated_at TEXT DEFAULT CURRENT_TIMESTAMP)')
   connection.execute('INSERT INTO videos(id,name,duration) VALUES(?,?,?)',('video-1','source.mp4',10))
   connection.execute('INSERT INTO transcripts(video_id,language,data) VALUES(?,?,?)',('video-1','en',json.dumps({'segments':[{'start':2,'end':3,'text':'First line.'},{'start':4.5,'end':5.4,'text':'Second line.'}]})))
  self.fake=FakeEditorProvider(json.dumps({'clips':[{'start_time':2.2,'end_time':5.2,'title':'A good hook','overlay_text':'Watch this','transition':'slide','font_size':56,'framing':'blur','visual_style':'cinematic'}]}))
  self.db_patch=patch.object(main,'DB',self.db);self.provider_patch=patch.object(main,'ACTIVE_PROVIDER',self.fake)
  self.db_patch.start();self.provider_patch.start();self.client=TestClient(main.app)

 def tearDown(self):
  self.client.close();self.provider_patch.stop();self.db_patch.stop();self.temp.cleanup()

 def test_ai_plan_is_validated_saved_and_grounded_to_transcript(self):
  response=self.client.post('/api/editor/video-1/ai-edit',json={'instruction':'Add captions and a short hook','count':2,'fps':30})
  self.assertEqual(response.status_code,200,response.text)
  payload=response.json();self.assertEqual(payload['source'],'ollama-edit-plan');self.assertEqual(payload['fps'],30)
  item=payload['items'][0]
  self.assertEqual((item['start'],item['end']),(2.2,5.2));self.assertEqual(item['transition'],'slide')
  self.assertEqual((item['framing'],item['visualStyle']),('blur','cinematic'))
  self.assertEqual(item['captions'],[{'start':0.0,'end':0.8,'text':'First line.'},{'start':2.3,'end':3.0,'text':'Second line.'}])
  self.assertIn('never JSX, TSX',self.fake.calls[0][1]['system_prompt']);self.assertEqual(self.fake.calls[0][1]['max_new_tokens'],700)
  with sqlite3.connect(self.db) as connection:
   row=connection.execute('SELECT fps,data FROM editor_timelines WHERE video_id=?',('video-1',)).fetchone()
  self.assertEqual(row[0],30);self.assertEqual(json.loads(row[1]),payload['items'])

 def test_ai_edit_requires_transcript(self):
  with sqlite3.connect(self.db) as connection:connection.execute('DELETE FROM transcripts WHERE video_id=?',('video-1',))
  response=self.client.post('/api/editor/video-1/ai-edit',json={})
  self.assertEqual(response.status_code,409)


if __name__=='__main__':unittest.main()
