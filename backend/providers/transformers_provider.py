"""Lazy, local-only Hugging Face causal language model adapter."""
import gc, threading
class TransformersProvider:
 def __init__(self): self.model=None;self.tokenizer=None;self.path=None;self.device=None;self.lock=threading.RLock()
 def health_check(self):
  try:
   import torch
   return {'available':True,'cuda':bool(torch.cuda.is_available())}
  except ImportError:return {'available':False,'reason':'Install torch and transformers'}
 def load_model(self,path,device='cpu',dtype='auto',context_length=2048):
  from pathlib import Path
  p=Path(path).resolve()
  if not p.is_dir() or not (p/'config.json').is_file():raise ValueError('A local Transformers directory with config.json is required')
  import torch
  from transformers import AutoConfig,AutoTokenizer,AutoModelForCausalLM
  if device=='cuda' and not torch.cuda.is_available():raise RuntimeError('CUDA requested but unavailable')
  cfg=AutoConfig.from_pretrained(str(p),local_files_only=True,trust_remote_code=False)
  tok=AutoTokenizer.from_pretrained(str(p),local_files_only=True,use_fast=True,trust_remote_code=False)
  dtypes={'float32':torch.float32,'float16':torch.float16,'bfloat16':torch.bfloat16,'auto':'auto'}
  if dtype not in dtypes:raise ValueError('Unsupported dtype')
  model=AutoModelForCausalLM.from_pretrained(str(p),config=cfg,local_files_only=True,torch_dtype=dtypes[dtype],low_cpu_mem_usage=True,trust_remote_code=False).to(device).eval()
  with self.lock:self.unload_model();self.model=model;self.tokenizer=tok;self.path=str(p);self.device=device;self.context_length=context_length
 def unload_model(self):
  with self.lock:
   self.model=None;self.tokenizer=None;self.path=None;gc.collect()
   try:
    import torch
    if torch.cuda.is_available():torch.cuda.empty_cache()
   except ImportError:pass
 def generate(self,prompt,max_new_tokens=256):
  if self.model is None:raise RuntimeError('No model loaded')
  with self.lock:
   import torch
   inputs=self.tokenizer(prompt,return_tensors='pt',truncation=True,max_length=self.context_length).to(self.device)
   with torch.inference_mode():out=self.model.generate(**inputs,max_new_tokens=min(int(max_new_tokens),self.context_length),do_sample=False)
   return self.tokenizer.decode(out[0][inputs['input_ids'].shape[1]:],skip_special_tokens=True)
 def get_model_info(self):return {'path':self.path,'device':self.device,'loaded':self.model is not None}
