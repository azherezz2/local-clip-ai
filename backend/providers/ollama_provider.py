"""Ollama chat adapter configured through environment variables."""
import json
import os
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
  if parsed.scheme not in ('http','https') or not parsed.netloc:raise RuntimeError('OLLAMA_API_URL must be an HTTP or HTTPS proxy URL')
 def load_model(self,path=None,**options):
  if not self.model:raise RuntimeError('Set OLLAMA_MODEL in .env')
  if not self.api_key:raise RuntimeError('OLLAMA_API_KEY is required for the authenticated proxy')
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
  if self.api_key:headers['Authorization']=f'Bearer {self.api_key}'
  return Request(f'{self.base_url}/api/chat',data=body,headers=headers,method='POST')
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
   hint=' (check API key and access permissions)' if e.code in (401,403) else ''
   status=e.code;e.close()
   raise RuntimeError(f'Ollama proxy rejected the request with HTTP {status}{hint}') from None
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
   hint=' (check API key and access permissions)' if e.code in (401,403) else ''
   status=e.code;e.close()
   raise RuntimeError(f'Ollama proxy rejected the request with HTTP {status}{hint}') from None
  except (URLError,TimeoutError) as e:
   reason=getattr(e,'reason',None)
   if isinstance(reason,TimeoutError):raise RuntimeError('Ollama API request timed out') from None
   raise RuntimeError(f'Ollama API connection failed ({type(reason).__name__ if reason else type(e).__name__})') from None
  if data.get('error'):raise RuntimeError('Ollama reported an inference error')
  return data.get('message',{}).get('content','')
 def unload_model(self):self.loaded=False
 def get_model_info(self):return {'loaded':self.loaded,'model':self.model,'api_url':self.base_url}
