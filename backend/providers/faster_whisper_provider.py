class FasterWhisperProvider:
 def __init__(self):self.model=None;self.path=None
 def load_model(self,path,device='cpu',compute_type='int8',cpu_threads=4):
  from pathlib import Path
  from faster_whisper import WhisperModel
  p=Path(path).resolve()
  if not (p/'model.bin').is_file() or not (p/'config.json').is_file():raise ValueError('Incomplete CTranslate2 model directory')
  self.model=WhisperModel(str(p),device=device,compute_type=compute_type,cpu_threads=max(1,int(cpu_threads)));self.path=str(p)
 def transcribe(self,path,language=None):
  if self.model is None:raise RuntimeError('No Whisper model is loaded')
  segments,info=self.model.transcribe(str(path),language=language or None,vad_filter=True,beam_size=3)
  return {'language':info.language,'language_probability':info.language_probability,'segments':[{'start':float(s.start),'end':float(s.end),'text':s.text.strip()} for s in segments]}
 def unload_model(self):self.model=None
 def get_model_info(self):return {'loaded':self.model is not None,'path':self.path,'task':'speech recognition'}
 def generate(self,*args,**kwargs):raise RuntimeError('Faster-Whisper performs transcription, not text generation')
