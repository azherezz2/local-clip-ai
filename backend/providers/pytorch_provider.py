"""Native PyTorch adapter requires a local Python module implementing load_model()."""
import importlib.util, pathlib, torch
class PyTorchProvider:
 def __init__(self):self.model=None;self.tokenizer=None;self.path=None;self.device='cpu'
 def health_check(self):return {'available':True,'cuda':torch.cuda.is_available()}
 def load_model(self,path,device='cpu',threads=4):
  p=pathlib.Path(path).resolve();module=p/'local_clip_model.py'
  if not module.is_file():raise ValueError('PyTorch model folder must include local_clip_model.py with load_model(path, device)')
  if device=='cuda' and not torch.cuda.is_available():raise RuntimeError('CUDA requested but unavailable')
  torch.set_num_threads(max(1,int(threads)));spec=importlib.util.spec_from_file_location('local_clip_custom_model',module);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
  obj=mod.load_model(str(p),device)
  if not hasattr(obj,'generate'):raise ValueError('Compatible model must implement generate(prompt)')
  self.model=obj;self.path=str(p);self.device=device
 def generate(self,prompt,**kw):
  if self.model is None:raise RuntimeError('No model loaded')
  return str(self.model.generate(prompt,**kw))
 def unload_model(self):self.model=None;self.tokenizer=None;torch.cuda.empty_cache() if torch.cuda.is_available() else None
 def get_model_info(self):return {'loaded':self.model is not None,'path':self.path,'device':self.device}
