import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from unittest.mock import patch

from backend.providers.ollama_provider import OllamaProvider


class OllamaHandler(BaseHTTPRequestHandler):
 mode='native'
 auth=''
 paths=[]
 last_payload={}
 def log_message(self,*args):pass
 def do_POST(self):
  self.__class__.auth=self.headers.get('Authorization','')
  self.__class__.paths.append(self.path)
  payload=json.loads(self.rfile.read(int(self.headers.get('Content-Length','0'))))
  self.__class__.last_payload=payload
  if self.__class__.mode in ('forbidden','401','403','404','429','500','403-body'):
   status=403 if self.__class__.mode in ('forbidden','403-body') else int(self.__class__.mode)
   self.send_response(status)
   if self.__class__.mode=='403-body':
    payload=json.dumps({'error':'invalid API key: unit-test-secret'}).encode();self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(payload)));self.end_headers();self.wfile.write(payload);return
   self.end_headers();return
  data={'message':{'content':'native response'}}
  encoded=(json.dumps(data)+'\n').encode()
  self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers()
  if payload.get('stream'):self.wfile.write((json.dumps({'message':{'content':'stream chunk'}})+'\n').encode())
  else:self.wfile.write(encoded)


class OllamaProviderTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.server=ThreadingHTTPServer(('127.0.0.1',0),OllamaHandler)
  cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
 @classmethod
 def tearDownClass(cls):cls.server.shutdown();cls.server.server_close();cls.thread.join()
 def provider(self,mode='native',key='unit-test-secret'):
  OllamaHandler.mode=mode
  env={'AI_PROVIDER':'ollama','OLLAMA_MODEL':'opencoder:latest','OLLAMA_API_URL':f'http://127.0.0.1:{self.server.server_port}','OLLAMA_API_KEY':key}
  with patch.dict(os.environ,env):return OllamaProvider()
 def test_native_auth_system_prompt_nonstream_and_stream(self):
  p=self.provider();p.load_model();self.assertTrue(OllamaHandler.last_payload['stream']);self.assertEqual(OllamaHandler.auth,'Bearer unit-test-secret');self.assertEqual(p.generate('small prompt',system_prompt='Be concise.'),'native response');self.assertEqual(OllamaHandler.last_payload['messages'][0],{'role':'system','content':'Be concise.'});self.assertEqual(p.generate('small prompt',stream=True),'stream chunk')
 def test_direct_native_api_uses_only_chat_endpoint(self):
  p=self.provider();OllamaHandler.paths=[];p.load_model();p.generate('small prompt')
  self.assertEqual(OllamaHandler.paths,['/api/chat','/api/chat']);self.assertEqual(OllamaHandler.auth,'Bearer unit-test-secret')
 def test_direct_local_ollama_does_not_require_authentication(self):
  p=self.provider(key='');OllamaHandler.auth='';p.load_model();p.generate('small prompt')
  self.assertEqual(OllamaHandler.auth,'')
 def test_bearer_prefixed_env_key_is_not_sent_twice(self):
  p=self.provider(key='Bearer unit-test-secret');p.load_model()
  self.assertEqual(OllamaHandler.auth,'Bearer unit-test-secret')
 def test_auth_error_does_not_expose_credential(self):
  p=self.provider('forbidden')
  with self.assertRaises(RuntimeError) as error:p.load_model()
  self.assertIn('HTTP 403',str(error.exception));self.assertNotIn('unit-test-secret',str(error.exception))
 def test_server_auth_error_detail_is_useful_but_redacts_key(self):
  p=self.provider('403-body')
  with self.assertRaises(RuntimeError) as error:p.load_model()
  self.assertIn('invalid API key',str(error.exception));self.assertNotIn('unit-test-secret',str(error.exception))
 def test_direct_api_status_errors_are_reported_without_credentials(self):
  for status in ('401','403','404','429','500'):
   with self.subTest(status=status):
    p=self.provider(status)
    with self.assertRaises(RuntimeError) as error:p.load_model()
    self.assertIn('HTTP '+status,str(error.exception));self.assertNotIn('unit-test-secret',str(error.exception))


if __name__=='__main__':unittest.main()
