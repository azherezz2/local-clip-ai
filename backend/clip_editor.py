"""Render real vertical MP4 clips and sidecar assets with FFmpeg."""
from pathlib import Path
import json, subprocess, shutil
from backend.services import probe
def render_clip(source:Path,dest:Path,start:float,end:float,*,title='',subtitle_path:Path|None=None,crop='center',width=1080,height=1920,fps=30):
 if start<0 or end<=start:raise ValueError('Clip timestamps are invalid')
 if not shutil.which('ffmpeg'):raise RuntimeError('FFmpeg is required')
 dest.parent.mkdir(parents=True,exist_ok=True)
 vf=f'scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}'
 if subtitle_path:vf+=',subtitles='+str(subtitle_path.resolve()).replace(':',r'\\:')
 p=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-ss',str(start),'-i',str(source),'-t',str(end-start),'-vf',vf,'-r',str(fps),'-c:v','libx264','-preset','veryfast','-crf','23','-c:a','aac','-movflags','+faststart',str(dest)],capture_output=True,text=True,timeout=max(120,(end-start)*20))
 if p.returncode:raise RuntimeError(p.stderr[-2000:])
 info=probe(dest)
 if not info.get('probe_available') or not info.get('duration'):raise RuntimeError('Rendered MP4 failed FFprobe validation')
 thumb=dest.with_suffix('.jpg');subprocess.run(['ffmpeg','-y','-loglevel','error','-ss','1','-i',str(dest),'-frames:v','1',str(thumb)],check=True,capture_output=True)
 meta={'start_time':start,'end_time':end,'duration':end-start,'title':title,'width':width,'height':height,'fps':fps,'video':dest.name}
 dest.with_suffix('.json').write_text(json.dumps(meta,indent=2));return {'video':str(dest),'thumbnail':str(thumb),'metadata':meta,'probe':info}
