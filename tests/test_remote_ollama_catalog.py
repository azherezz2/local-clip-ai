import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient

from backend import main


class RemoteOllamaCatalogTests(unittest.TestCase):
 def test_scan_lists_configured_remote_model_without_local_weights(self):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);database=root/'models.sqlite3';models=root/'empty-models'
   proxy_env={'OLLAMA_MODEL':'opencoder:latest','OLLAMA_API_URL':'https://proxy.invalid','OLLAMA_API_KEY':'unit-test-secret'}
   with patch.object(main,'DB',database),patch.object(main,'configured_model_roots',return_value=[models]),patch.dict(os.environ,proxy_env):
    with sqlite3.connect(database) as connection:
     connection.execute("CREATE TABLE models(id TEXT PRIMARY KEY,name TEXT,path TEXT UNIQUE,format TEXT,size_bytes INTEGER,status TEXT,provider TEXT,classification TEXT,model_type TEXT,metadata_json TEXT,complete INTEGER,providers_json TEXT,reason TEXT)")
     connection.execute('CREATE TABLE model_selection(singleton INTEGER PRIMARY KEY,model_id TEXT,provider TEXT,updated_at TEXT DEFAULT CURRENT_TIMESTAMP)')
    client=TestClient(main.app)
    response=client.post('/api/models/scan',json={});self.assertEqual(response.status_code,200)
    remote=next(item for item in response.json()['models'] if item['path']=='ollama://opencoder:latest')
    self.assertEqual(remote['provider'],'Ollama');self.assertEqual(remote['providers'],['Ollama']);self.assertEqual(remote['status'],'configured')
    selected=client.post(f"/api/models/{remote['id']}/select?provider=Ollama");self.assertEqual(selected.status_code,200)
    self.assertEqual(selected.json()['provider'],'Ollama')

 def test_app_config_reports_configured_model_name(self):
  with patch.dict(os.environ,{'OLLAMA_MODEL':'opencoder:latest'}):
   response=TestClient(main.app).get('/api/config')
   self.assertEqual(response.status_code,200);self.assertEqual(response.json()['model'],'opencoder:latest')


if __name__=='__main__':unittest.main()
