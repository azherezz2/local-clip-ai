"""Async client for the optional local Transformers.js process."""
import os
import httpx
BASE=os.getenv('TRANSFORMERS_RUNTIME_URL','http://127.0.0.1:8001')
async def request(method,path,payload=None):
 try:
  async with httpx.AsyncClient(timeout=300) as client:
   r=await client.request(method,BASE+path,json=payload);r.raise_for_status();return r.json()
 except httpx.HTTPStatusError as e:raise RuntimeError(f'Transformers.js runtime returned {e.response.status_code}: {e.response.text[:500]}') from e
 except httpx.HTTPError as e:raise RuntimeError(f'Transformers.js runtime unavailable at {BASE}: {e}') from e
async def status():return await request('GET','/api/runtime/status')
async def models():return await request('GET','/api/runtime/models')
async def load(model_id,task='text-generation'):return await request('POST',f'/api/runtime/models/{model_id}/load',{'task':task})
async def unload(model_id):return await request('POST',f'/api/runtime/models/{model_id}/unload')
async def infer(model_id,task,input):return await request('POST','/api/runtime/inference',{'modelId':model_id,'task':task,'input':input})
