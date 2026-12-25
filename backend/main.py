from fastapi import FastAPI,HTTPException,WebSocket,WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pathlib import Path
from backend.providers.registry import provider_availability,mark_ollama_verified
from backend.model_discovery import discover_models
import sqlite3,uuid,json,os,threading,logging,subprocess,math,re,shutil
try: import psutil
except ImportError: psutil=None
_cpu_metrics_lock=threading.Lock()
def _read_proc_cpu(path=Path('/proc/stat')):
 try:
  fields=Path(path).read_text(encoding='ascii').splitlines()[0].split()
  if not fields or fields[0]!='cpu':return None
  values=[int(value) for value in fields[1:]]
  if len(values)<4:return None
  return sum(values),values[3]+(values[4] if len(values)>4 else 0)
 except (OSError,ValueError,IndexError):return None
def _cpu_delta_percent(previous,current):
 if not previous or not current:return None
 total=current[0]-previous[0];idle=current[1]-previous[1]
 if total<=0:return None
 return round(max(0.0,min(100.0,(total-max(0,idle))*100/total)),1)
def _parse_top_cpu(output):
 for line in output.splitlines():
  total=re.search(r'([0-9]+(?:\.[0-9]+)?)\s*%cpu\b',line,re.I)
  idle=re.search(r'([0-9]+(?:\.[0-9]+)?)\s*%idle\b',line,re.I)
  if total and idle and float(total.group(1))>0:return round(max(0.0,min(100.0,(float(total.group(1))-float(idle.group(1)))*100/float(total.group(1)))),1)
  if re.search(r'%cpu\s*\(s\)',line,re.I):
   idle=re.search(r'([0-9]+(?:\.[0-9]+)?)\s*id\b',line,re.I)
   if idle:return round(max(0.0,min(100.0,100-float(idle.group(1)))),1)
 return None
def _read_top_cpu_percent():
 top=shutil.which('top')
 if not top:return None
 try:
  result=subprocess.run([top,'-b','-n','1'],capture_output=True,text=True,timeout=3,check=False)
  return _parse_top_cpu(result.stdout) if result.returncode==0 else None
 except (OSError,subprocess.TimeoutExpired):return None
def _read_proc_memory(path=Path('/proc/meminfo')):
 try:
  fields={}
  for line in Path(path).read_text(encoding='ascii').splitlines():
   key,_,tail=line.partition(':')
   if key in ('MemTotal','MemAvailable','MemFree','Buffers','Cached'):
    parts=tail.strip().split();fields[key]=int(parts[0])*1024
  total=fields.get('MemTotal');available=fields.get('MemAvailable',sum(fields.get(key,0) for key in ('MemFree','Buffers','Cached')))
  if not total or total<=0:return None
  available=max(0,min(total,available));used=total-available
  return {'memory_percent':round(used*100/total,1),'memory_available_bytes':available,'memory_used_bytes':used}
 except (OSError,ValueError,IndexError):return None
_cpu_previous=_read_proc_cpu()
def system_metrics():
 global _cpu_previous
 if psutil:
  try:
   memory=psutil.virtual_memory()
   return {'cpu_percent':psutil.cpu_percent(interval=None),'memory_percent':memory.percent,'memory_available_bytes':memory.available,'memory_used_bytes':memory.used}
  except Exception:pass
 current=_read_proc_cpu()
 with _cpu_metrics_lock:
  cpu=_cpu_delta_percent(_cpu_previous,current);_cpu_previous=current
 if cpu is None:cpu=_read_top_cpu_percent()
 memory=_read_proc_memory() or {'memory_percent':None,'memory_available_bytes':None,'memory_used_bytes':None}
 return {'cpu_percent':cpu,**memory}
DB=Path(os.getenv('LOCAL_CLIPPER_DB','./data/local-clipper.sqlite3'));DB.parent.mkdir(parents=True,exist_ok=True)
def connect():
 c=sqlite3.connect(DB);c.row_factory=sqlite3.Row;return c
with connect() as c:
 c.execute("CREATE TABLE IF NOT EXISTS models(id TEXT PRIMARY KEY,name TEXT,path TEXT UNIQUE,format TEXT,size_bytes INTEGER,status TEXT DEFAULT 'discovered',provider TEXT DEFAULT 'Ollama')")
 for col,decl in [('classification','TEXT'),('model_type','TEXT'),('metadata_json','TEXT'),('complete','INTEGER DEFAULT 0'),('providers_json',"TEXT DEFAULT '[]'"),('reason','TEXT')]:
  if col not in [x[1] for x in c.execute('PRAGMA table_info(models)')]:c.execute(f'ALTER TABLE models ADD COLUMN {col} {decl}')
 c.execute('CREATE TABLE IF NOT EXISTS model_selection(singleton INTEGER PRIMARY KEY CHECK(singleton=1),model_id TEXT,provider TEXT,updated_at TEXT DEFAULT CURRENT_TIMESTAMP)')
 c.execute('CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,kind TEXT,status TEXT,progress INTEGER DEFAULT 0,created_at TEXT DEFAULT CURRENT_TIMESTAMP,error TEXT,renderer TEXT)')
 job_columns=[x[1] for x in c.execute('PRAGMA table_info(jobs)')]
 if 'error' not in job_columns:c.execute('ALTER TABLE jobs ADD COLUMN error TEXT')
 if 'renderer' not in job_columns:c.execute('ALTER TABLE jobs ADD COLUMN renderer TEXT')
app=FastAPI(title='LOCAL-CLIPPER API',version='0.1.0');logger=logging.getLogger('local-clip-ai')
try:
 from backend.providers.registry import validate_provider
 AI_PROVIDER=validate_provider()
except ValueError as e:
 raise RuntimeError(str(e)) from e
app.add_middleware(CORSMiddleware,allow_origins=['*'],allow_methods=['*'],allow_headers=['*'])
@app.get('/api/health')
def health():
 metrics=system_metrics()
 active=None
 if globals().get('ACTIVE_MODEL_ID'):
  with connect() as c:r=c.execute('SELECT name FROM models WHERE id=?',(ACTIVE_MODEL_ID,)).fetchone();active=r['name'] if r else ACTIVE_MODEL_ID
 return {'status':'ok',**metrics,'active_model':active,'active_inference_tasks':ACTIVE_INFERENCE_TASKS if 'ACTIVE_INFERENCE_TASKS' in globals() else 0,'providers':provider_availability()}
def configured_model_roots():
 return [Path(x).expanduser().resolve() for x in os.getenv('LOCAL_CLIPPER_MODEL_ROOTS','./models').split(os.pathsep) if x]
def scan_models(root:Path|None=None):
 roots=[root.resolve()] if root else configured_model_roots();all_records=[]
 for base in roots:
  base.mkdir(parents=True,exist_ok=True)
  all_records.extend(discover_models(base))
 ollama_model=os.getenv('OLLAMA_MODEL','').strip()
 if ollama_model:
  ollama_configured=bool(os.getenv('OLLAMA_API_URL','').strip() and os.getenv('OLLAMA_API_KEY','').strip())
  all_records.append({'name':ollama_model,'path':f'ollama://{ollama_model}','format':'Ollama API','model_type':'remote','classification':'LLM','size_bytes':0,'metadata':{'provider':'Ollama'},'complete':ollama_configured,'status':'configured' if ollama_configured else 'unsupported','providers':['Ollama'] if ollama_configured else [],'reason':'Remote access and model availability are verified when loaded' if ollama_configured else 'Set OLLAMA_API_URL and OLLAMA_API_KEY for the authenticated proxy'})
 changed=False
 with connect() as c:
  live=[]
  for item in all_records:
   live.append(item['path']);mid=str(uuid.uuid5(uuid.NAMESPACE_URL,item['path']))
   old=c.execute('SELECT size_bytes,format,metadata_json,status,providers_json,provider FROM models WHERE path=?',(item['path'],)).fetchone()
   status='loaded' if old and old['status']=='loaded' else item['status']
   provider=old['provider'] if old else (item['providers'][0] if item['providers'] else '')
   if provider not in item['providers']:provider=item['providers'][0] if item['providers'] else ''
   c.execute("INSERT INTO models(id,name,path,format,size_bytes,status,provider,classification,model_type,metadata_json,complete,providers_json,reason) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(path) DO UPDATE SET name=excluded.name,format=excluded.format,size_bytes=excluded.size_bytes,status=CASE WHEN models.status='loaded' THEN 'loaded' ELSE excluded.status END,provider=excluded.provider,classification=excluded.classification,model_type=excluded.model_type,metadata_json=excluded.metadata_json,complete=excluded.complete,providers_json=excluded.providers_json,reason=excluded.reason",(mid,item['name'],item['path'],item['format'],item['size_bytes'],status,provider,item['classification'],item['model_type'],json.dumps(item['metadata']),int(item['complete']),json.dumps(item['providers']),item['reason']))
   changed=changed or old is None or old['size_bytes']!=item['size_bytes'] or old['format']!=item['format'] or old['metadata_json']!=json.dumps(item['metadata']) or old['providers_json']!=json.dumps(item['providers'])
  for base in roots:
   prefix=str(base)+os.sep
   rows=c.execute('SELECT id,path,status FROM models WHERE path=? OR path LIKE ?',(str(base),prefix+'%')).fetchall()
   for row in rows:
    if row['path'] not in live and row['status']!='missing':c.execute("UPDATE models SET status='missing',reason='Model files no longer exist' WHERE id=?",(row['id'],));changed=True
  for row in c.execute("SELECT id,path,status FROM models WHERE path LIKE 'ollama://%' AND status!='missing'").fetchall():
   if row['path'] not in live:c.execute("UPDATE models SET status='missing',reason='Ollama model configuration changed' WHERE id=?",(row['id'],));changed=True
 return {'models':[model_row(x) for x in _model_rows()], 'count':len(all_records),'changed':changed}
def model_row(row):
 d=dict(row);d['metadata']=json.loads(d.pop('metadata_json') or '{}');d['providers']=json.loads(d.pop('providers_json') or '[]');d['complete']=bool(d.get('complete'));d['size_human']=f"{d.get('size_bytes',0)/1073741824:.1f} GB" if d.get('size_bytes',0)>=1073741824 else f"{d.get('size_bytes',0)/1048576:.1f} MB";return d
def _model_rows():
 with connect() as c:return c.execute('SELECT * FROM models ORDER BY name').fetchall()
@app.get('/api/models')
def models():
 with connect() as c:sel=c.execute('SELECT model_id,provider FROM model_selection WHERE singleton=1').fetchone()
 return {'models':[model_row(r) for r in _model_rows()],'selected':dict(sel) if sel else None}
class Scan(BaseModel): path:str|None=None
@app.post('/api/models/scan')
def scan(req:Scan|None=None):
 roots=configured_model_roots()
 if req and req.path:
  root=Path(req.path).expanduser().resolve()
  if not any(root==base or base in root.parents for base in roots):raise HTTPException(403,'Path is outside configured model roots')
  roots=[root]
 try:return scan_models(roots[0] if len(roots)==1 else None)
 except PermissionError as e:raise HTTPException(403,f'Model directory permission error: {e}')
 except OSError as e:raise HTTPException(500,f'Model scan failed: {e}')
@app.get('/api/models/{mid}')
def model_details(mid:str):
 with connect() as c:r=c.execute('SELECT * FROM models WHERE id=?',(mid,)).fetchone()
 if not r:raise HTTPException(404,'Model not found')
 if r['provider']!='Ollama' and not Path(r['path']).exists():raise HTTPException(410,'Model directory is no longer available')
 return model_row(r)
ACTIVE_PROVIDER=None
ACTIVE_MODEL_ID=None
ACTIVE_INFERENCE_TASKS=0
SELECTED_MODEL_ID=None
with connect() as c:
 sel=c.execute('SELECT model_id,provider FROM model_selection WHERE singleton=1').fetchone()
 if sel:SELECTED_MODEL_ID=sel['model_id']
 c.execute("UPDATE models SET status=CASE WHEN provider='Ollama' THEN 'configured' WHEN complete=1 AND providers_json!='[]' THEN 'installed' ELSE 'unsupported' END WHERE status IN ('loaded','loading')")
@app.get('/api/providers')
def providers():return {'providers':provider_availability()}
@app.post('/api/models/{mid}/select')
def select_model(mid:str,provider:str='Ollama'):
 global SELECTED_MODEL_ID
 if provider not in ('Faster-Whisper','Ollama'):raise HTTPException(400,'Unknown provider')
 with connect() as c:r=c.execute('SELECT * FROM models WHERE id=?',(mid,)).fetchone()
 if not r:raise HTTPException(404,'Model not found')
 if provider!='Ollama' and not Path(r['path']).exists():raise HTTPException(410,'Model directory is no longer available')
 if provider not in json.loads(r['providers_json'] or '[]'):raise HTTPException(422,f'Provider {provider} is incompatible or unavailable for this model')
 SELECTED_MODEL_ID=mid
 with connect() as c:c.execute('UPDATE models SET provider=? WHERE id=?',(provider,mid));c.execute('INSERT INTO model_selection(singleton,model_id,provider) VALUES(1,?,?) ON CONFLICT(singleton) DO UPDATE SET model_id=excluded.model_id,provider=excluded.provider,updated_at=CURRENT_TIMESTAMP',(mid,provider))
 return {'selected':mid,'provider':provider}
@app.post('/api/models/{mid}/load')
def load(mid:str,device:str='cpu',dtype:str='auto',context_length:int=2048):
 global ACTIVE_PROVIDER,ACTIVE_MODEL_ID
 with connect() as c: row=c.execute('SELECT * FROM models WHERE id=?',(mid,)).fetchone()
 if not row:raise HTTPException(404,'Model not found')
 if row['provider']!='Ollama' and not Path(row['path']).exists():raise HTTPException(410,'Model directory is no longer available')
 if row['provider'] not in json.loads(row['providers_json'] or '[]'):raise HTTPException(422,'No installed compatible provider for this model')
 try:
  with connect() as c:c.execute("UPDATE models SET status='loading',reason=NULL WHERE id=?",(mid,))
  if ACTIVE_PROVIDER is not None and ACTIVE_MODEL_ID!=mid:
   ACTIVE_PROVIDER.unload_model()
   with connect() as c:c.execute("UPDATE models SET status=CASE WHEN provider='Ollama' THEN 'configured' WHEN complete=1 AND providers_json!='[]' THEN 'installed' ELSE 'unsupported' END WHERE id=?",(ACTIVE_MODEL_ID,))
   ACTIVE_PROVIDER=None
  if row['provider']=='Ollama':
   from backend.providers.ollama_provider import OllamaProvider
   provider=OllamaProvider();provider.load_model(row['path'])
   mark_ollama_verified(True)
  elif psutil and row['size_bytes'] and row['size_bytes']>psutil.virtual_memory().available*0.85:raise RuntimeError('Model size exceeds 85% of currently available RAM; free memory or choose a smaller model.')
  elif row['provider']=='Faster-Whisper':
   from backend.providers.faster_whisper_provider import FasterWhisperProvider
   provider=FasterWhisperProvider();provider.load_model(row['path'],device=device)
  else:raise RuntimeError(f"Provider {row['provider']} is unsupported")
  ACTIVE_PROVIDER=provider;ACTIVE_MODEL_ID=mid
  with connect() as c:c.execute("UPDATE models SET status='loaded' WHERE id=?",(mid,))
  warning=bool(row['provider']!='Ollama' and psutil and row['size_bytes'] and row['size_bytes']>psutil.virtual_memory().available*0.7)
  return {'status':'loaded','info':provider.get_model_info(),'memory_warning':'Model file size is over 70% of currently available RAM; runtime memory use may be higher.' if warning else None}
 except Exception as e:
  if row['provider']=='Ollama':mark_ollama_verified(False)
  with connect() as c:c.execute("UPDATE models SET status=CASE WHEN provider='Ollama' THEN 'configured' WHEN complete=1 AND providers_json!='[]' THEN 'installed' ELSE 'unsupported' END,reason=? WHERE id=?",(str(e)[:500],mid))
  raise HTTPException(503,str(e))
@app.post('/api/models/{mid}/unload')
def unload(mid:str):
 global ACTIVE_PROVIDER,ACTIVE_MODEL_ID
 if ACTIVE_MODEL_ID==mid and ACTIVE_PROVIDER is not None:
  ACTIVE_PROVIDER.unload_model();ACTIVE_PROVIDER=None;ACTIVE_MODEL_ID=None
 with connect() as c:c.execute("UPDATE models SET status=CASE WHEN provider='Ollama' THEN 'configured' WHEN complete=1 AND providers_json!='[]' THEN 'installed' ELSE 'unsupported' END WHERE id=?",(mid,))
 with connect() as c:r=c.execute('SELECT status FROM models WHERE id=?',(mid,)).fetchone()
 return {'status':r['status'] if r else 'missing'}
@app.post('/api/models/test-inference')
def test_inference(prompt:str='Reply with a short confirmation.'):
 if ACTIVE_PROVIDER is None:raise HTTPException(503,'Load a compatible local model first')
 try:return {'text':ACTIVE_PROVIDER.generate(prompt,max_new_tokens=48,stream=True)}
 except Exception as e:raise HTTPException(503,str(e))
@app.post('/api/models/{mid}/test')
def model_test(mid:str,prompt:str='Reply with a short confirmation.'):
 global ACTIVE_INFERENCE_TASKS
 if ACTIVE_MODEL_ID!=mid or ACTIVE_PROVIDER is None:raise HTTPException(409,'Load this model before testing inference')
 if not hasattr(ACTIVE_PROVIDER,'generate'):raise HTTPException(422,'Selected provider supports transcription, not text inference')
 ACTIVE_INFERENCE_TASKS+=1
 try:return {'model_id':mid,'text':ACTIVE_PROVIDER.generate(prompt,max_new_tokens=48,stream=True)}
 except Exception as e:raise HTTPException(503,f'Inference failed: {e}')
 finally:ACTIVE_INFERENCE_TASKS=max(0,ACTIVE_INFERENCE_TASKS-1)
@app.get('/api/jobs')
def jobs():
 with connect() as c:return {'jobs':[dict(r) for r in c.execute('SELECT * FROM jobs ORDER BY created_at DESC LIMIT 100')]}
_model_observer=None
_model_timer=None
_model_watch_lock=threading.Lock()
def _schedule_model_scan(*_args):
 global _model_timer
 with _model_watch_lock:
  if _model_timer:_model_timer.cancel()
  _model_timer=threading.Timer(2.0,_debounced_model_scan);_model_timer.daemon=True;_model_timer.start()
def _debounced_model_scan():
 try:scan_models()
 except Exception as e:print(f'Filesystem-triggered model scan failed: {e}')
def start_model_watch():
 global _model_observer
 try:
  from watchdog.events import FileSystemEventHandler
  from watchdog.observers import Observer
  class Handler(FileSystemEventHandler):
   def on_any_event(self,event):_schedule_model_scan()
  observer=Observer();handler=Handler()
  for root in configured_model_roots():root.mkdir(parents=True,exist_ok=True);observer.schedule(handler,str(root),recursive=True)
  observer.daemon=True;observer.start();_model_observer=observer
 except Exception as e:print(f'Filesystem watcher unavailable; periodic scan remains active: {e}')
@app.on_event('startup')
async def model_discovery_startup():
 try:await asyncio.to_thread(scan_models);start_model_watch()
 except Exception as e:print(f'Initial model discovery failed: {e}')
 asyncio.create_task(_periodic_model_scan())
async def _periodic_model_scan():
 while True:
  await asyncio.sleep(int(os.getenv('LOCAL_CLIPPER_MODEL_SCAN_SECONDS','60')))
  try:await asyncio.to_thread(scan_models)
  except Exception as e:print(f'Periodic model scan failed: {e}')
@app.websocket('/ws/progress')
async def ws_progress(ws:WebSocket):
 await ws.accept()
 try:
  while True:
   with connect() as c: rows=[dict(r) for r in c.execute("SELECT id,kind,status,progress,error FROM jobs ORDER BY created_at DESC LIMIT 100")]
   await ws.send_text(json.dumps({'type':'jobs','jobs':rows,'models':[model_row(x) for x in _model_rows()]}));await asyncio.sleep(2)
 except (WebSocketDisconnect,RuntimeError):pass

class VideoTask(BaseModel):
 path:str
 language:str='id'
# Persistent local media endpoints and single-worker job queue.
from fastapi import UploadFile,File
from fastapi.responses import FileResponse
from concurrent.futures import ThreadPoolExecutor
from backend.services import ROOT,VIDEO_EXTENSIONS,safe_media_path,probe,transcribe,render_cut,render_remotion,validate_highlights
import time, shutil, asyncio
_executor=ThreadPoolExecutor(max_workers=1,thread_name_prefix='clipper-job')
with connect() as c:
 c.execute('CREATE TABLE IF NOT EXISTS videos(id TEXT PRIMARY KEY,name TEXT,path TEXT UNIQUE,size_bytes INTEGER,duration REAL,width INTEGER,height INTEGER,created_at TEXT DEFAULT CURRENT_TIMESTAMP)')
 c.execute('CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY,name TEXT NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP)')
 c.execute('CREATE TABLE IF NOT EXISTS project_videos(project_id TEXT NOT NULL,video_id TEXT NOT NULL,created_at TEXT DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(project_id,video_id),FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE,FOREIGN KEY(video_id) REFERENCES videos(id) ON DELETE CASCADE)')
 c.execute('CREATE TABLE IF NOT EXISTS transcripts(video_id TEXT PRIMARY KEY,language TEXT,data TEXT,updated_at TEXT DEFAULT CURRENT_TIMESTAMP)')
 c.execute('CREATE TABLE IF NOT EXISTS highlights(id TEXT PRIMARY KEY,video_id TEXT,title TEXT,start_time REAL,end_time REAL,score REAL,hook_sentence TEXT,reason TEXT)')
 c.execute('CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY,salt TEXT,password_hash TEXT)')
 c.execute('CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,username TEXT,created REAL)')
 c.execute("UPDATE jobs SET status='error',error='Process restarted before persisted job arguments were available' WHERE status IN ('queued','running')")
class RenderRequest(BaseModel): video_id:str; start_time:float; end_time:float; title:str='clip'; ratio:str='9:16'; captions:list[dict]=[]; font_size:int=48; transition:str='fade'; fps:int=30
class TranscriptRequest(BaseModel): video_id:str; model_id:str|None=None; model_size:str='small'; device:str='cpu'; compute_type:str='int8'; language:str|None=None; cpu_threads:int=4
class HighlightRequest(BaseModel): video_id:str; count:int=5
class ProjectCreate(BaseModel): name:str; video_ids:list[str]=[]
class ProjectRename(BaseModel): name:str
@app.post('/api/highlights')
def highlights(req:HighlightRequest):
 if ACTIVE_PROVIDER is None:raise HTTPException(503,'Load a compatible local AI model first')
 if req.count<1 or req.count>20:raise HTTPException(400,'count must be from 1 to 20')
 with connect() as c:
  tr=c.execute('SELECT data FROM transcripts WHERE video_id=?',(req.video_id,)).fetchone();vid=c.execute('SELECT duration FROM videos WHERE id=?',(req.video_id,)).fetchone()
 if not tr or not vid:raise HTTPException(404,'Transcribe this video first')
 duration=float(vid['duration'] or 0);segments=json.loads(tr['data']).get('segments',[])
 text='\n'.join(f"[{x['start']:.2f}-{x['end']:.2f}] {x['text']}" for x in segments)
 system_prompt='You are an expert short-form video editor. Select only compelling moments supported by the supplied transcript. Preserve factual meaning, use only transcript timestamps, keep every clip within the source duration, and return one valid JSON object with a highlights array. Do not include markdown or extra commentary.'
 prompt=('Select up to '+str(req.count)+' genuinely engaging video highlights from this timestamped transcript. Return ONLY JSON with highlights array; each item requires title,start_time,end_time,score (1-10),hook_sentence,reason. Timestamp numbers are seconds and must fit transcript.\nTRANSCRIPT:\n'+text[:18000])
 result=None
 for attempt in range(2):
  raw=ACTIVE_PROVIDER.generate(prompt+('\nCorrect prior output to valid requested JSON.' if attempt else ''),max_new_tokens=1200,stream=True,system_prompt=system_prompt)
  try:
   a=raw.find('{');b=raw.rfind('}')+1;payload=json.loads(raw[a:b]);items=payload['highlights']
   result=validate_highlights(items,duration,req.count);break
  except (ValueError,KeyError,TypeError,json.JSONDecodeError):continue
 if result is None:raise HTTPException(502,'Local model did not return valid highlight JSON after retry')
 dedup=result
 with connect() as c:
  c.execute('DELETE FROM highlights WHERE video_id=?',(req.video_id,))
  for x in dedup:c.execute('INSERT INTO highlights VALUES(?,?,?,?,?,?,?,?)',(str(uuid.uuid4()),req.video_id,x['title'],x['start_time'],x['end_time'],x['score'],x['hook_sentence'],x['reason']))
 return {'highlights':dedup}
@app.get('/api/files/{vid}/highlights')
def list_highlights(vid:str):
 with connect() as c:return {'highlights':[dict(x) for x in c.execute('SELECT * FROM highlights WHERE video_id=? ORDER BY score DESC',(vid,))]}
def set_job(jid:str,**kw):
 with connect() as c:
  for k,v in kw.items(): c.execute(f'UPDATE jobs SET {k}=? WHERE id=?',(v,jid))
def effective_renderer():
 requested=os.getenv('LOCAL_CLIPPER_RENDERER','remotion').strip().lower()
 if requested!='remotion':return 'ffmpeg'
 try:platform_name=subprocess.run(['node','-p','process.platform'],capture_output=True,text=True,timeout=5).stdout.strip()
 except (OSError,subprocess.TimeoutExpired):platform_name='unknown'
 return 'ffmpeg-fallback' if platform_name=='android' else 'remotion'
def run_transcript(jid,req):
 global ACTIVE_INFERENCE_TASKS
 ACTIVE_INFERENCE_TASKS+=1
 set_job(jid,status='running',progress=1)
 try:
  with connect() as c: row=c.execute('SELECT path FROM videos WHERE id=?',(req.video_id,)).fetchone()
  if not row: raise RuntimeError('Video not found')
  with connect() as c:model=c.execute('SELECT path,providers_json FROM models WHERE id=?',(req.model_id,)).fetchone()
  if not model or 'Faster-Whisper' not in json.loads(model['providers_json'] or '[]'):raise RuntimeError('Selected model is not an available Faster-Whisper model')
  opts=req.model_dump();opts['model_path']=model['path']
  if ACTIVE_MODEL_ID==req.model_id and ACTIVE_PROVIDER is not None and hasattr(ACTIVE_PROVIDER,'transcribe'):result=ACTIVE_PROVIDER.transcribe(Path(row['path']),req.language)
  else:result=transcribe(Path(row['path']),opts)
  with connect() as c: c.execute('INSERT OR REPLACE INTO transcripts(video_id,language,data) VALUES(?,?,?)',(req.video_id,result['language'],json.dumps(result)))
  set_job(jid,status='complete',progress=100)
 except Exception as e:set_job(jid,status='error',progress=0,error=str(e)[:2000])
 finally:ACTIVE_INFERENCE_TASKS=max(0,ACTIVE_INFERENCE_TASKS-1)
def run_render(jid,req,outname):
 set_job(jid,status='running',progress=1)
 try:
  with connect() as c: row=c.execute('SELECT path,duration FROM videos WHERE id=?',(req.video_id,)).fetchone()
  if not row: raise RuntimeError('Video not found')
  if req.end_time>(row['duration'] or 0): raise ValueError('Clip exceeds source duration')
  renderer=effective_renderer();set_job(jid,renderer=renderer)
  if renderer in ('ffmpeg','ffmpeg-fallback'):render_cut(Path(row['path']),safe_media_path(outname),req.start_time,req.end_time)
  else:render_remotion(Path(row['path']),safe_media_path(outname),req.start_time,req.end_time,ratio=getattr(req,'ratio','9:16'),captions=getattr(req,'captions',[]),title=getattr(req,'title','clip'),font_size=getattr(req,'font_size',48),transition=getattr(req,'transition','fade'),fps=getattr(req,'fps',30))
  set_job(jid,status='complete',progress=100)
 except Exception as e:set_job(jid,status='error',progress=0,error=str(e)[:2000])
@app.post('/api/files/upload')
async def upload(file:UploadFile=File(...)):
 suffix=Path(file.filename or '').suffix.lower()
 if suffix not in VIDEO_EXTENSIONS: raise HTTPException(415,'Unsupported video type')
 vid=str(uuid.uuid4()); dest=safe_media_path(vid+suffix); size=0
 try:
  with dest.open('wb') as f:
   while chunk:=await file.read(1024*1024):
    size+=len(chunk)
    if size>20*1024**3: raise HTTPException(413,'Upload exceeds 20 GiB limit')
    f.write(chunk)
  meta=probe(dest)
  with connect() as c: c.execute('INSERT INTO videos(id,name,path,size_bytes,duration,width,height) VALUES(?,?,?,?,?,?,?)',(vid,Path(file.filename).name,str(dest),size,meta['duration'],meta['width'],meta['height']))
  return {'id':vid,'name':Path(file.filename).name,'size_bytes':size,**meta}
 except Exception:
  dest.unlink(missing_ok=True);raise
@app.get('/api/files')
def list_files():
 with connect() as c:return {'files':[dict(r) for r in c.execute('SELECT id,name,size_bytes,duration,width,height,created_at FROM videos ORDER BY created_at DESC')]}
def project_payload(c,project):
 p=dict(project)
 p['files']=[dict(r) for r in c.execute('SELECT v.id,v.name,v.size_bytes,v.duration,v.width,v.height,v.created_at FROM project_videos pv JOIN videos v ON v.id=pv.video_id WHERE pv.project_id=? ORDER BY pv.created_at DESC',(p['id'],))]
 return p
@app.get('/api/projects')
def list_projects():
 with connect() as c:return {'projects':[project_payload(c,p) for p in c.execute('SELECT * FROM projects ORDER BY created_at DESC')]}
@app.post('/api/projects')
def create_project(payload:ProjectCreate):
 name=payload.name.strip()
 if not name:raise HTTPException(400,'Project name is required')
 pid=str(uuid.uuid4())
 with connect() as c:
  for vid in set(payload.video_ids):
   if not c.execute('SELECT 1 FROM videos WHERE id=?',(vid,)).fetchone():raise HTTPException(404,f'Video {vid} not found')
  c.execute('INSERT INTO projects(id,name) VALUES(?,?)',(pid,name))
  c.executemany('INSERT INTO project_videos(project_id,video_id) VALUES(?,?)',[(pid,vid) for vid in set(payload.video_ids)])
  return project_payload(c,c.execute('SELECT * FROM projects WHERE id=?',(pid,)).fetchone())
@app.patch('/api/projects/{pid}')
def rename_project(pid:str,payload:ProjectRename):
 name=payload.name.strip()
 if not name:raise HTTPException(400,'Project name is required')
 with connect() as c:
  if not c.execute('SELECT 1 FROM projects WHERE id=?',(pid,)).fetchone():raise HTTPException(404,'Project not found')
  c.execute('UPDATE projects SET name=? WHERE id=?',(name,pid))
  return project_payload(c,c.execute('SELECT * FROM projects WHERE id=?',(pid,)).fetchone())
@app.post('/api/projects/{pid}/files/{vid}')
def add_project_file(pid:str,vid:str):
 with connect() as c:
  if not c.execute('SELECT 1 FROM projects WHERE id=?',(pid,)).fetchone():raise HTTPException(404,'Project not found')
  if not c.execute('SELECT 1 FROM videos WHERE id=?',(vid,)).fetchone():raise HTTPException(404,'Video not found')
  c.execute('INSERT OR IGNORE INTO project_videos(project_id,video_id) VALUES(?,?)',(pid,vid))
  return project_payload(c,c.execute('SELECT * FROM projects WHERE id=?',(pid,)).fetchone())
@app.delete('/api/projects/{pid}/files/{vid}')
def remove_project_file(pid:str,vid:str):
 with connect() as c:
  if not c.execute('SELECT 1 FROM projects WHERE id=?',(pid,)).fetchone():raise HTTPException(404,'Project not found')
  c.execute('DELETE FROM project_videos WHERE project_id=? AND video_id=?',(pid,vid))
  return project_payload(c,c.execute('SELECT * FROM projects WHERE id=?',(pid,)).fetchone())
@app.delete('/api/projects/{pid}')
def delete_project(pid:str):
 with connect() as c:
  if not c.execute('SELECT 1 FROM projects WHERE id=?',(pid,)).fetchone():raise HTTPException(404,'Project not found')
  c.execute('DELETE FROM project_videos WHERE project_id=?',(pid,));c.execute('DELETE FROM projects WHERE id=?',(pid,))
 return {'deleted':True}
@app.get('/api/files/{vid}/stream')
def stream(vid:str):
 with connect() as c:r=c.execute('SELECT path,name FROM videos WHERE id=?',(vid,)).fetchone()
 if not r: raise HTTPException(404,'Video not found')
 return FileResponse(r['path'],filename=r['name'])
@app.patch('/api/files/{vid}')
def rename(vid:str,name:str):
 if not Path(name).name or Path(name).name!=name:raise HTTPException(400,'Invalid filename')
 with connect() as c:c.execute('UPDATE videos SET name=? WHERE id=?',(name,vid))
 return {'ok':True}
@app.delete('/api/files/{vid}')
def delete_file(vid:str):
 with connect() as c:r=c.execute('SELECT path FROM videos WHERE id=?',(vid,)).fetchone()
 if not r:raise HTTPException(404,'Video not found')
 Path(r['path']).unlink(missing_ok=True)
 with connect() as c:c.execute('DELETE FROM videos WHERE id=?',(vid,));c.execute('DELETE FROM transcripts WHERE video_id=?',(vid,));c.execute('DELETE FROM highlights WHERE video_id=?',(vid,))
 return {'deleted':True}
@app.post('/api/transcription')
def enqueue_transcript(req:TranscriptRequest):
 with connect() as c:
  if req.model_id:model=c.execute('SELECT id,path,providers_json,complete FROM models WHERE id=?',(req.model_id,)).fetchone()
  else:
   rows=c.execute("SELECT id,path,providers_json,complete FROM models WHERE format='CTranslate2' AND complete=1 ORDER BY size_bytes ASC,name COLLATE NOCASE ASC").fetchall()
   available=[row for row in rows if 'Faster-Whisper' in json.loads(row['providers_json'] or '[]') and Path(row['path']).is_dir()]
   model=next((row for row in available if row['id']==ACTIVE_MODEL_ID),None) or (available[0] if available else None)
   if not model:
    detected=c.execute("SELECT COUNT(*) FROM models WHERE format='CTranslate2' AND complete=1").fetchone()[0]
    if detected:raise HTTPException(503,'Whisper model files were detected, but the Faster-Whisper runtime is not installed or available.')
    raise HTTPException(409,'No complete Faster-Whisper model was detected under LOCAL_CLIPPER_MODEL_ROOTS.')
 if not model:raise HTTPException(404,'Whisper model not found')
 if not model['complete'] or 'Faster-Whisper' not in json.loads(model['providers_json'] or '[]'):raise HTTPException(503,'Detected Whisper model is not ready; check its files and Faster-Whisper runtime.')
 if not Path(model['path']).is_dir():raise HTTPException(410,'Detected Whisper model folder is no longer available; rescan model roots.')
 req.model_id=model['id']
 jid=str(uuid.uuid4())
 with connect() as c:c.execute('INSERT INTO jobs(id,kind,status,progress) VALUES(?,?,?,?)',(jid,'transcription','queued',0))
 _executor.submit(run_transcript,jid,req)
 return {'id':jid,'status':'queued'}
@app.get('/api/files/{vid}/transcript')
def get_transcript(vid:str):
 with connect() as c:r=c.execute('SELECT language,data FROM transcripts WHERE video_id=?',(vid,)).fetchone()
 if not r:raise HTTPException(404,'Transcript not available')
 return json.loads(r['data'])
@app.post('/api/render')
def enqueue_render(req:RenderRequest):
 if req.start_time<0 or req.end_time<=req.start_time:raise HTTPException(400,'Invalid clip timestamps')
 if req.ratio not in ('9:16','16:9','1:1') or req.fps not in (24,25,30,50,60):raise HTTPException(422,'Unsupported render format')
 if req.transition not in ('cut','fade','slide'):raise HTTPException(422,'Unsupported transition')
 if len(req.captions)>500:raise HTTPException(422,'Too many subtitle segments')
 jid=str(uuid.uuid4());outname=f'{jid}.mp4'
 with connect() as c:c.execute('INSERT INTO jobs(id,kind,status,progress) VALUES(?,?,?,?)',(jid,'render','queued',0))
 _executor.submit(run_render,jid,req,outname)
 return {'id':jid,'status':'queued','output':outname}
@app.get('/api/jobs/{jid}')
def job_detail(jid:str):
 with connect() as c:r=c.execute('SELECT * FROM jobs WHERE id=?',(jid,)).fetchone()
 if not r:raise HTTPException(404,'Job not found')
 return dict(r)
@app.get('/api/storage')
def storage():
 total=sum(x.stat().st_size for x in ROOT.iterdir() if x.is_file());return {'media_bytes':total,'media_path':'managed media directory'}

@app.get('/api/files/{vid}/transcript.srt')
def transcript_srt(vid:str):
 with connect() as c:r=c.execute('SELECT data FROM transcripts WHERE video_id=?',(vid,)).fetchone()
 if not r:raise HTTPException(404,'Transcript not available')
 def stamp(t):
  ms=round(float(t)*1000);h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);sec,ms=divmod(ms,1000);return f'{h:02}:{m:02}:{sec:02},{ms:03}'
 rows=json.loads(r['data'])['segments'];body='\n\n'.join(f"{i}\n{stamp(x['start'])} --> {stamp(x['end'])}\n{x['text']}" for i,x in enumerate(rows,1))+'\n'
 from fastapi.responses import Response
 return Response(body,media_type='application/x-subrip',headers={'Content-Disposition':f'attachment; filename="{vid}.srt"'})
@app.get('/api/jobs/{jid}/download')
def download_job(jid:str):
 path=safe_media_path(jid+'.mp4')
 if not path.is_file():raise HTTPException(404,'Completed output not found')
 return FileResponse(path,media_type='video/mp4',filename=jid+'.mp4')
@app.post('/api/jobs/{jid}/retry')
def retry_job(jid:str):
 with connect() as c:r=c.execute('SELECT kind FROM jobs WHERE id=?',(jid,)).fetchone()
 if not r:raise HTTPException(404,'Job not found')
 raise HTTPException(409,'Retry requires resubmitting the original job options; create a new job from the source video.')

# Authorized YouTube metadata and download endpoints. The downloader validates hosts and uses yt-dlp API.
from backend.downloader import metadata as youtube_metadata, download as youtube_download
from pydantic import HttpUrl
class YouTubeURL(BaseModel): url: str
@app.post('/api/youtube/metadata')
def youtube_meta(req:YouTubeURL):
 try:return youtube_metadata(req.url)
 except ValueError as e:raise HTTPException(400,str(e))
 except Exception as e:logger.exception('YouTube metadata failed');raise HTTPException(502,str(e))
@app.post('/api/youtube/download')
def youtube_download_route(req:YouTubeURL):
 try:
  meta=youtube_metadata(req.url);dest=Path('./data/projects')/meta['id']/'source';result=youtube_download(req.url,dest);path=str(Path(result['path']).resolve())
  with connect() as c:
   row=c.execute('SELECT id FROM videos WHERE path=?',(path,)).fetchone()
   if row:video_id=row['id']
   else:
    video_id=str(uuid.uuid4());title=Path(meta.get('title') or meta['id']).name
    c.execute('INSERT INTO videos(id,name,path,size_bytes,duration,width,height) VALUES(?,?,?,?,?,?,?)',(video_id,title,path,result['size_bytes'],result.get('duration'),result.get('width'),result.get('height')))
  return {'status':'complete','metadata':meta,'media':result,'video_id':video_id}
 except ValueError as e:raise HTTPException(400,str(e))
 except Exception as e:logger.exception('YouTube download failed');raise HTTPException(502,str(e))
@app.get('/api/config')
def app_config():return {'provider':AI_PROVIDER,'providers':provider_availability(),'model':os.getenv('OLLAMA_MODEL','') if AI_PROVIDER=='ollama' else os.getenv('AI_MODEL',''),'model_path':os.getenv('AI_MODEL_PATH',''),'device':os.getenv('AI_DEVICE','auto'),'ffmpeg_available':__import__('shutil').which('ffmpeg') is not None,'renderer_requested':os.getenv('LOCAL_CLIPPER_RENDERER','remotion'),'renderer_effective':effective_renderer()}

# Persisted Remotion timeline state, keyed to the existing managed video record.
with connect() as c:c.execute('CREATE TABLE IF NOT EXISTS editor_timelines(video_id TEXT PRIMARY KEY,fps INTEGER NOT NULL DEFAULT 30,data TEXT NOT NULL,updated_at TEXT DEFAULT CURRENT_TIMESTAMP)')
class TimelinePayload(BaseModel):fps:int=30;items:list[dict]=[]
class AIEditRequest(BaseModel):instruction:str='Create engaging YouTube Shorts edits from this video';count:int=3;fps:int=30
@app.get('/api/editor/{video_id}')
def editor_timeline_get(video_id:str):
 with connect() as c:r=c.execute('SELECT fps,data FROM editor_timelines WHERE video_id=?',(video_id,)).fetchone()
 return {'fps':r['fps'],'items':json.loads(r['data'])} if r else {'fps':30,'items':[]}
@app.post('/api/editor/{video_id}/ai-edit')
def editor_ai_edit(video_id:str,req:AIEditRequest):
 if ACTIVE_PROVIDER is None or not hasattr(ACTIVE_PROVIDER,'generate_stream'):raise HTTPException(503,'Load the configured Ollama model before asking AI to edit')
 if req.count<1 or req.count>5:raise HTTPException(422,'count must be from 1 to 5')
 if req.fps not in (24,25,30,50,60):raise HTTPException(422,'Unsupported FPS')
 instruction=req.instruction.strip()
 if not instruction or len(instruction)>1000:raise HTTPException(422,'Edit instructions must be 1 to 1000 characters')
 with connect() as c:
  video=c.execute('SELECT name,duration FROM videos WHERE id=?',(video_id,)).fetchone()
  transcript=c.execute('SELECT language,data FROM transcripts WHERE video_id=?',(video_id,)).fetchone()
 if not video:raise HTTPException(404,'Video not found')
 if not transcript:raise HTTPException(409,'Transcribe this video before AI editing')
 duration=float(video['duration'] or 0)
 if duration<=0:raise HTTPException(422,'Video duration is not available')
 transcript_data=json.loads(transcript['data']);segments=transcript_data.get('segments',[])
 timestamped='\n'.join(f"[{float(s.get('start',0)):.2f}-{float(s.get('end',0)):.2f}] {str(s.get('text','')).strip()}" for s in segments if str(s.get('text','')).strip())
 if not timestamped:raise HTTPException(409,'Transcript has no timestamped speech to edit')
 system_prompt=('You are the Remotion AI video editor for LOCAL-CLIP-AI. Plan practical short-form edits from the supplied transcript. '
  'Return only JSON, never JSX, TSX, markdown, code, invented quotes, or unsupported Remotion APIs. '
  'The application applies your plan to its existing Remotion composition. Use only transcript-supported moments and timestamps, '
  'keep all clips inside the source duration, and use only cut, fade, or slide transitions.')
 prompt=(f"Source: {video['name']} ({duration:.2f} seconds). Requested output: {req.count} clips, {req.fps} FPS.\n"
  f"Creator instructions: {instruction}\nTimestamped transcript:\n{timestamped[:18000]}\n\n"
  'Return exactly this JSON schema: {"clips":[{"start_time":number,"end_time":number,"title":string,"overlay_text":string,"transition":"cut|fade|slide","font_size":number}]}. '
  'Choose 1 to the requested number of distinct clips, each 3 to 60 seconds when source duration permits. Use source seconds. '
  'Keep overlay text brief and avoid changing the meaning of spoken words. Do not include captions; the app builds them from transcript timestamps.')
 raw=''
 for attempt in range(2):
  try:
   try:raw=''.join(ACTIVE_PROVIDER.generate_stream(prompt+('\nPrevious output was invalid. Return valid JSON matching the schema.' if attempt else ''),max_new_tokens=700,system_prompt=system_prompt))
   except Exception as exc:raise HTTPException(503,f'AI edit request failed: {str(exc)[:300]}') from None
   first=raw.find('{');last=raw.rfind('}')+1
   data=json.loads(raw[first:last]) if first>=0 and last>first else None
   clips=data.get('clips') if isinstance(data,dict) else None
   if not isinstance(clips,list) or not clips:raise ValueError('Missing clips list')
   items=[]
   for clip in clips[:req.count]:
    start=float(clip['start_time']);end=float(clip['end_time'])
    if not math.isfinite(start) or not math.isfinite(end):continue
    start=max(0.0,min(duration,start));end=max(0.0,min(duration,end))
    if end-start<1:continue
    transition=clip.get('transition','fade')
    if transition not in ('cut','fade','slide'):transition='fade'
    font_size=max(24,min(96,int(clip.get('font_size',48))))
    captions=[]
    for segment in segments:
     try:seg_start=float(segment.get('start',0));seg_end=float(segment.get('end',0));caption_text=str(segment.get('text','')).strip()
     except (TypeError,ValueError):continue
     caption_start=max(start,seg_start);caption_end=min(end,seg_end)
     if caption_text and caption_end>caption_start:
      captions.append({'start':round(caption_start-start,3),'end':round(caption_end-start,3),'text':caption_text[:500]})
    items.append({'id':str(uuid.uuid4()),'src':f'/api/files/{video_id}/stream','start':round(start,3),'end':round(end,3),
     'title':str(clip.get('title','Short clip'))[:120],'text':str(clip.get('overlay_text',''))[:300],
     'track':'video','transition':transition,'fontSize':font_size,'captions':captions})
   if items:break
   raise ValueError('No clips had valid timestamps')
  except (ValueError,TypeError,KeyError,json.JSONDecodeError):
   if attempt:raise HTTPException(502,'Ollama returned an invalid Remotion edit plan')
 if not items:raise HTTPException(502,'Ollama returned an empty Remotion edit plan')
 items.sort(key=lambda item:item['start'])
 with connect() as c:
  c.execute('INSERT INTO editor_timelines(video_id,fps,data) VALUES(?,?,?) ON CONFLICT(video_id) DO UPDATE SET fps=excluded.fps,data=excluded.data,updated_at=CURRENT_TIMESTAMP',(video_id,req.fps,json.dumps(items)))
 return {'fps':req.fps,'items':items,'source':'ollama-edit-plan'}
@app.put('/api/editor/{video_id}')
def editor_timeline_put(video_id:str,payload:TimelinePayload):
 if payload.fps not in (24,25,30,50,60):raise HTTPException(422,'Unsupported FPS')
 with connect() as c:
  if not c.execute('SELECT 1 FROM videos WHERE id=?',(video_id,)).fetchone():raise HTTPException(404,'Video not found')
  c.execute('INSERT INTO editor_timelines(video_id,fps,data) VALUES(?,?,?) ON CONFLICT(video_id) DO UPDATE SET fps=excluded.fps,data=excluded.data,updated_at=CURRENT_TIMESTAMP',(video_id,payload.fps,json.dumps(payload.items)))
 return {'saved':True,'items':len(payload.items)}
