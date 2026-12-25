import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from backend import main


class TranscriptionAutoSelectTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.db=self.root/'models.sqlite3'
  with sqlite3.connect(self.db) as connection:
   connection.execute('CREATE TABLE models(id TEXT PRIMARY KEY,name TEXT,path TEXT,format TEXT,size_bytes INTEGER,providers_json TEXT,complete INTEGER)')
   connection.execute('CREATE TABLE jobs(id TEXT PRIMARY KEY,kind TEXT,status TEXT,progress INTEGER)')
  self.db_patch=patch.object(main,'DB',self.db);self.db_patch.start()
  self.submit_patch=patch.object(main._executor,'submit');self.submit=self.submit_patch.start()
  self.active_patch=patch.object(main,'ACTIVE_MODEL_ID',None);self.active_patch.start()

 def tearDown(self):
  self.active_patch.stop();self.submit_patch.stop();self.db_patch.stop();self.temp.cleanup()

 def add_model(self,model_id,name,size,providers=('Faster-Whisper',)):
  folder=self.root/name;folder.mkdir()
  with sqlite3.connect(self.db) as connection:
   connection.execute('INSERT INTO models VALUES(?,?,?,?,?,?,?)',(model_id,name,str(folder),'CTranslate2',size,json.dumps(list(providers)),1))
  return folder

 def test_transcription_automatically_selects_smallest_ready_model(self):
  self.add_model('large','whisper-large',1000);self.add_model('small','whisper-small',100)
  result=main.enqueue_transcript(main.TranscriptRequest(video_id='video-1'))
  self.assertEqual(result['status'],'queued');self.assertEqual(self.submit.call_args.args[2].model_id,'small')

 def test_already_loaded_whisper_model_is_used_automatically(self):
  self.add_model('small','whisper-small',100);self.add_model('medium','whisper-medium',500)
  with patch.object(main,'ACTIVE_MODEL_ID','medium'):
   main.enqueue_transcript(main.TranscriptRequest(video_id='video-1'))
  self.assertEqual(self.submit.call_args.args[2].model_id,'medium')

 def test_model_files_without_runtime_report_clear_error(self):
  self.add_model('unavailable','whisper-small',100,providers=())
  with self.assertRaises(HTTPException) as error:main.enqueue_transcript(main.TranscriptRequest(video_id='video-1'))
  self.assertEqual(error.exception.status_code,503);self.assertIn('runtime is not installed',error.exception.detail)

 def test_missing_model_reports_no_detected_model(self):
  with self.assertRaises(HTTPException) as error:main.enqueue_transcript(main.TranscriptRequest(video_id='video-1'))
  self.assertEqual(error.exception.status_code,409);self.assertIn('No complete Faster-Whisper model',error.exception.detail)


if __name__=='__main__':unittest.main()
