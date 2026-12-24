"""Evidence-based recursive local model discovery with cheap stat caching at the caller."""
from __future__ import annotations
import json, os, shutil
from importlib.util import find_spec
from pathlib import Path

def _has_any(p:Path,names):return any((p/n).is_file() for n in names)
def _provider_available(name):
 if name=='llama.cpp':return _spec('llama_cpp')
 return _spec({'Transformers':'transformers','PyTorch':'torch','Faster-Whisper':'faster_whisper'}.get(name,''))
def _spec(name):
 if not name:return False
 try:return find_spec(name) is not None
 except (ImportError,ValueError):return False
def _size(files):
 total=0
 for f in files:
  try:total+=f.stat().st_size
  except OSError:pass
 return total
def _classification(config):
 kind=(config.get('model_type') or '').lower();arch=' '.join(config.get('architectures') or []).lower()
 if any(x in kind+' '+arch for x in ('whisper','speech','wav2vec','audio')):return 'Speech Recognition'
 if any(x in kind+' '+arch for x in ('clip','vit','vision','image')):return 'Vision'
 if any(x in kind+' '+arch for x in ('embed','sentence','e5','bge','bertmodel')):return 'Embedding'
 if any(x in arch for x in ('causallm','lmhead','forcasuallm')):return 'LLM'
 if arch:return 'Text Generation'
 if any(x in kind for x in ('llama','qwen','mistral','gemma','phi','gpt','falcon','deepseek')):return 'LLM'
 if any(x in kind for x in ('bert','roberta','e5','bge')):return 'Embedding'
 return 'Unknown'
def discover_models(root:Path)->list[dict]:
 root=root.resolve(); records=[]; seen=set()
 if not root.exists():return records
 # Enumerate directories once and only stat files in candidate model folders.
 dirs=[root]+[p for p in root.rglob('*') if p.is_dir()]
 for directory in dirs:
  try: children=list(directory.iterdir())
  except OSError:continue
  files=[x for x in children if x.is_file()];ggufs=[x for x in files if x.suffix.lower()=='.gguf']
  if ggufs:
   for model_file in ggufs:
    key=str(model_file.resolve())
    if key in seen:continue
    seen.add(key);available=_provider_available('llama.cpp') and model_file.stat().st_size>0
    records.append({'name':model_file.stem,'path':key,'format':'GGUF','model_type':'GGUF','classification':'GGUF','size_bytes':model_file.stat().st_size,'metadata':{},'complete':True,'status':'installed' if available else 'unsupported','providers':['llama.cpp'] if available else [],'reason':None if available else 'llama.cpp runtime is not installed'})
  config_path=directory/'config.json';config={};meta_error=None
  if config_path.is_file():
   try:config=json.loads(config_path.read_text(encoding='utf8'))
   except (OSError,UnicodeError,json.JSONDecodeError) as e:meta_error=f'Invalid config.json: {e}'
  model_weights=[f for f in files if f.name in ('model.safetensors','pytorch_model.bin') or f.name.startswith('model-') and f.suffix=='.safetensors' or f.name.startswith('pytorch_model-') and f.suffix=='.bin']
  for index_name in ('model.safetensors.index.json','pytorch_model.bin.index.json'):
   idx=directory/index_name
   if idx.is_file():
    try:
     weight_map=json.loads(idx.read_text(encoding='utf8')).get('weight_map',{});shards=set(weight_map.values())
     if shards and all((directory/name).is_file() for name in shards):model_weights.append(idx)
    except (OSError,UnicodeError,json.JSONDecodeError,AttributeError):pass
  hf_marker=config_path.is_file() or _has_any(directory,['tokenizer.json','tokenizer_config.json','generation_config.json'])
  whisper= (directory/'model.bin').is_file() and (directory/'model.bin').stat().st_size>0 and config_path.is_file() and _has_any(directory,['tokenizer.json','vocabulary.json']) and ((directory/'preprocessor_config.json').is_file() or str(config.get('model_type','')).lower()=='whisper')
  native=any(f.suffix in ('.pt','.pth') for f in files) and (directory/'local_clip_model.py').is_file()
  if whisper:
   complete=True;providers=['Faster-Whisper'] if _provider_available('Faster-Whisper') else [];fmt='CTranslate2';classification='Speech Recognition';reason=None if providers else 'faster-whisper package is not installed'
  elif native and not _has_any(directory,['model.safetensors','pytorch_model.bin']):
   complete=True;providers=['PyTorch'] if _provider_available('PyTorch') else [];fmt='PyTorch';classification='Text Generation';reason=None if providers else 'PyTorch package is not installed'
  elif hf_marker:
   tokenizer=_has_any(directory,['tokenizer.json','tokenizer_config.json','tokenizer.model','vocab.json','spiece.model'])
   complete=bool(config_path.is_file() and model_weights and tokenizer and not meta_error)
   providers=[]
   if complete and _provider_available('Transformers'):providers.append('Transformers')
   if complete and native and _provider_available('PyTorch'):providers.append('PyTorch')
   fmt='Transformers';classification=_classification(config);reason=meta_error or (None if complete and providers else ('Required config, tokenizer, or weights are missing' if not complete else 'No compatible provider runtime is installed'))
  elif native:
   complete=True;providers=['PyTorch'] if _provider_available('PyTorch') else [];fmt='PyTorch';classification='Text Generation';reason=None if providers else 'PyTorch package is not installed'
  elif any(f.suffix.lower() in ('.pt','.pth') for f in files) and not hf_marker:
   complete=False;providers=[];fmt='PyTorch';classification='Unknown';reason='A .pt/.pth checkpoint needs a compatible local_clip_model.py implementation and architecture; arbitrary checkpoints cannot be loaded as standalone LLMs'
  else:continue
  key=str(directory.resolve())
  if key in seen:continue
  seen.add(key);size=_size([f for f in directory.rglob('*') if f.is_file()])
  selected={k:config[k] for k in ('model_type','architectures','hidden_size','num_hidden_layers','torch_dtype') if k in config}
  status='installed' if complete and providers else ('incomplete' if not complete else 'unsupported')
  records.append({'name':directory.name,'path':key,'format':fmt,'model_type':config.get('model_type') or ('ctranslate2' if whisper else None),'classification':classification,'size_bytes':size,'metadata':selected,'complete':complete,'status':status,'providers':providers,'reason':reason})
 return records
