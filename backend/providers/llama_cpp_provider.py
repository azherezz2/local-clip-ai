class LlamaCppProvider:
 def __init__(self):self.model=None;self.path=None
 def load_model(self,path,n_ctx=2048,n_threads=4):
  from pathlib import Path
  from llama_cpp import Llama
  p=Path(path).resolve()
  if p.suffix.lower()!='.gguf' or not p.is_file():raise ValueError('llama.cpp requires a GGUF file')
  self.model=Llama(model_path=str(p),n_ctx=max(512,int(n_ctx)),n_threads=max(1,int(n_threads)),verbose=False);self.path=str(p)
 def generate(self,prompt,max_new_tokens=256):
  if self.model is None:raise RuntimeError('No GGUF model loaded')
  return self.model(prompt,max_tokens=min(1024,int(max_new_tokens)),temperature=0)['choices'][0]['text']
 def unload_model(self):self.model=None
 def get_model_info(self):return {'loaded':self.model is not None,'path':self.path,'format':'GGUF'}
