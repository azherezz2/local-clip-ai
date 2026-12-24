"""Runtime provider discovery and explicit environment selection."""
import os
from importlib.util import find_spec
from pathlib import Path
AI_PROVIDER=os.getenv('AI_PROVIDER','transformers_js').strip().lower()
SUPPORTED={'transformers_js','pytorch'}
def validate_provider(name=None):
 name=(name or AI_PROVIDER).strip().lower()
 if name not in SUPPORTED:raise ValueError(f'Invalid AI_PROVIDER {name!r}; choose transformers_js or pytorch')
 return name
def provider_availability():
 try: node=bool(find_spec('httpx'))
 except Exception:node=False
 result={'transformers_js':{'available':node,'selected':AI_PROVIDER=='transformers_js','runtime_url':os.getenv('TRANSFORMERS_RUNTIME_URL','http://127.0.0.1:8001'),'note':'Separate Node.js Transformers.js runtime; requires runtime health check'},'pytorch':{'available':find_spec('torch') is not None and find_spec('transformers') is not None,'selected':AI_PROVIDER=='pytorch','note':'Requires torch and transformers Python packages'}}
 for name in ('faster_whisper','llama_cpp'):
  result[name]={'available':find_spec(name) is not None,'selected':False,'note':'Separate media/model provider'}
 return result

# Compatibility metadata consumed by the existing Model Hub/API.
PROVIDERS={
 'transformers_js':{'package':'@huggingface/transformers','class':'Transformers.js Node runtime','available':True,'note':'Requires the separate local Node runtime health check.'},
 'pytorch':{'package':'torch + transformers','class':'Transformers/PyTorch','available':find_spec('torch') is not None and find_spec('transformers') is not None,'note':'Python local model runtime.'},
}
