"""Ollama chat adapter configured through environment variables."""
import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


class OllamaProvider:
 def __init__(self):
  self.base_url=os.getenv('OLLAMA_API_URL','').strip().rstrip('/')
  self.api_key=os.getenv('OLLAMA_API_KEY','').strip()
  self.model=os.getenv('OLLAMA_MODEL','').strip()
  self.timeout=max(1,int(os.getenv('OLLAMA_TIMEOUT_SECONDS','120')))
  self.loaded=False
  parsed=urlsplit(self.base_url)
  if parsed.scheme not in ('http','https') or not parsed.netloc:raise RuntimeError('OLLAMA_API_URL must be an HTTP or HTTPS Ollama URL')
 def load_model(self,path=None,**options):
  if not self.model:raise RuntimeError('Set OLLAMA_MODEL in .env')
  self.loaded=True
  try:
   if not ''.join(self.generate_stream('Reply with exactly: OLLAMA_READY',max_new_tokens=16)).strip():raise RuntimeError('Ollama returned an empty model response')
  except Exception:
   self.loaded=False
   raise
 def _request(self,prompt,max_new_tokens,stream,system_prompt=None):
  if not self.loaded:raise RuntimeError('Ollama provider is not loaded')
  messages=([{'role':'system','content':system_prompt}] if system_prompt else [])+[{'role':'user','content':prompt}]
  body=json.dumps({'model':self.model,'messages':messages,'stream':stream,'options':{'num_predict':min(4096,max(1,int(max_new_tokens)))}}).encode()
  headers={'Content-Type':'application/json'}
  if self.api_key:headers['Authorization']=self.api_key if self.api_key.lower().startswith('bearer ') else f'Bearer {self.api_key}'
  return Request(f'{self.base_url}/api/chat',data=body,headers=headers,method='POST')
 def _http_error_detail(self,error):
  try:raw=error.read(2048).decode('utf-8','replace').strip()
  except Exception:raw=''
  try:
   payload=json.loads(raw)
   if isinstance(payload,dict):raw=str(payload.get('error') or payload.get('detail') or '')
  except (json.JSONDecodeError,TypeError):pass
  if self.api_key:raw=raw.replace(self.api_key,'[redacted]')
  raw=re.sub(r'(?i)(bearer\s+)[^\s,;\"}]+',r'\1[redacted]',raw)
  return raw[:200]
 def generate_stream(self,prompt,max_new_tokens=256,system_prompt=None):
  request=self._request(prompt,max_new_tokens,True,system_prompt)
  try:
   with urlopen(request,timeout=self.timeout) as response:
    for line in response:
     if not line.strip():continue
     try:data=json.loads(line)
     except json.JSONDecodeError as e:raise RuntimeError('Ollama returned invalid streaming JSON') from e
     if data.get('error'):raise RuntimeError('Ollama reported an inference error')
     content=data.get('message',{}).get('content','')
     if content:yield content
  except HTTPError as e:
   status=e.code;detail=self._http_error_detail(e);e.close()
   hint=f': {detail}' if detail else ' (check server access permissions)' if status in (401,403) else ''
   raise RuntimeError(f'Ollama server rejected the request with HTTP {status}{hint}') from None
  except (URLError,TimeoutError) as e:
   reason=getattr(e,'reason',None)
   if isinstance(reason,TimeoutError):raise RuntimeError('Ollama API request timed out') from None
   raise RuntimeError(f'Ollama API connection failed ({type(reason).__name__ if reason else type(e).__name__})') from None
 def generate(self,prompt,max_new_tokens=256,stream=False,system_prompt=None):
  if stream:return ''.join(self.generate_stream(prompt,max_new_tokens,system_prompt))
  request=self._request(prompt,max_new_tokens,False,system_prompt)
  try:
   with urlopen(request,timeout=self.timeout) as response:data=json.loads(response.read())
  except HTTPError as e:
   status=e.code;detail=self._http_error_detail(e);e.close()
   hint=f': {detail}' if detail else ' (check server access permissions)' if status in (401,403) else ''
   raise RuntimeError(f'Ollama server rejected the request with HTTP {status}{hint}') from None
  except (URLError,TimeoutError) as e:
   reason=getattr(e,'reason',None)
   if isinstance(reason,TimeoutError):raise RuntimeError('Ollama API request timed out') from None
   raise RuntimeError(f'Ollama API connection failed ({type(reason).__name__ if reason else type(e).__name__})') from None
  if data.get('error'):raise RuntimeError('Ollama reported an inference error')
  return data.get('message',{}).get('content','')
 def unload_model(self):self.loaded=False
 def get_model_info(self):return {'loaded':self.loaded,'model':self.model,'api_url':self.base_url}
