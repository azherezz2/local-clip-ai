"""Local media primitives. Optional heavy runtimes are imported only at use time."""
from pathlib import Path
import json, os, shutil, subprocess, uuid
from typing import Any
VIDEO_EXTENSIONS={'.mp4','.mov','.mkv','.webm','.m4v','.avi'}
ROOT=Path(os.getenv('LOCAL_CLIPPER_MEDIA','./data/media')).resolve();ROOT.mkdir(parents=True,exist_ok=True)

def safe_media_path(name:str)->Path:
    path=(ROOT/name).resolve()
    if ROOT not in path.parents: raise ValueError('Invalid media path')
    return path

def probe(path:Path)->dict:
    ffprobe=shutil.which('ffprobe')
    if not ffprobe: return {'duration':None,'width':None,'height':None,'probe_available':False}
    result=subprocess.run([ffprobe,'-v','error','-show_entries','format=duration:stream=codec_type,width,height','-of','json',str(path)],capture_output=True,text=True,timeout=30)
    if result.returncode: raise RuntimeError(result.stderr[-1000:])
    data=json.loads(result.stdout); video=next((x for x in data.get('streams',[]) if x.get('codec_type')=='video'),{})
    return {'duration':float(data.get('format',{}).get('duration',0)),'width':video.get('width'),'height':video.get('height'),'probe_available':True}

def transcribe(path:Path,opts:dict)->dict:
    from backend.providers.torch_whisper_provider import TorchWhisperProvider
    provider=TorchWhisperProvider()
    provider.load_model(opts.get('model_size','small'),device=opts.get('device','cpu'))
    try:return provider.transcribe(path,opts.get('language'))
    finally:provider.unload_model()

def render_cut(source:Path,out:Path,start:float,end:float,progress=None,ratio='9:16',framing='crop',visual_style='natural')->None:
    ffmpeg=shutil.which('ffmpeg')
    if not ffmpeg: raise RuntimeError('FFmpeg is required for rendering')
    if start<0 or end<=start: raise ValueError('Invalid clip timestamps')
    out.parent.mkdir(parents=True,exist_ok=True)
    width,height=(720,1280) if ratio=='9:16' else ((1280,720) if ratio=='16:9' else (720,720))
    framing=framing if framing in ('crop','blur','contain') else 'crop'
    visual_style=visual_style if visual_style in ('natural','warm','cinematic','monochrome') else 'natural'
    color={'natural':'null','warm':'eq=saturation=1.2','cinematic':'eq=contrast=1.12:saturation=0.86','monochrome':'hue=s=0'}[visual_style]
    if framing=='blur':
        filter_graph=f'[0:v]split[background][foreground];[background]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},boxblur=24:2[blurred];[foreground]scale={width}:{height}:force_original_aspect_ratio=decrease[fit];[blurred][fit]overlay=(W-w)/2:(H-h)/2,{color},setsar=1[outv]'
        vf_args=['-filter_complex',filter_graph,'-map','[outv]']
    else:
        geometry=f'scale={width}:{height}:force_original_aspect_ratio='+('increase,crop='+str(width)+':'+str(height) if framing=='crop' else 'decrease,pad='+str(width)+':'+str(height)+':(ow-iw)/2:(oh-ih)/2:black')
        vf_args=['-vf',geometry+','+color+',setsar=1']
    cmd=[ffmpeg,'-hide_banner','-y','-ss',str(start),'-i',str(source),'-t',str(end-start),*vf_args,'-map','0:a?','-c:v','libx264','-preset','veryfast','-crf','23','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart',str(out)]
    proc=subprocess.run(cmd,capture_output=True,text=True,timeout=max(120,(end-start)*12))
    if proc.returncode: raise RuntimeError(proc.stderr[-2500:])

def render_remotion(source:Path,out:Path,start:float,end:float,ratio='9:16',captions=None,title='',font_size=48,transition='fade',fps=30,framing='crop',visual_style='natural')->None:
    """Render a real source clip through the bundled Remotion composition."""
    import json, subprocess, tempfile
    root=Path(__file__).resolve().parents[1]
    cli=root/'frontend'/'node_modules'/'@remotion'/'cli'/'remotion-cli.js'
    if not cli.is_file():raise RuntimeError('Remotion CLI is not installed; run npm install in the project directory')
    fps=max(1,int(fps));duration=max(1,round((end-start)*fps));width,height=(720,1280) if ratio=='9:16' else ((1280,720) if ratio=='16:9' else (720,720))
    out.parent.mkdir(parents=True,exist_ok=True)
    props={'src':str(source.resolve()),'startTime':start,'captions':captions or [],'title':str(title)[:300],'fontSize':max(24,min(96,int(font_size))),'transition':transition if transition in ('cut','fade','slide') else 'fade','ratio':ratio,'framing':framing if framing in ('crop','blur','contain') else 'crop','visualStyle':visual_style if visual_style in ('natural','warm','cinematic','monochrome') else 'natural'}
    propfile=out.with_suffix('.props.json');propfile.write_text(json.dumps(props),encoding='utf8')
    try:
        cmd=['node',str(cli),'render','src/remotion/entry.tsx','BasicShorts',str(out),'--props',str(propfile),'--duration-in-frames',str(duration),'--width',str(width),'--height',str(height),'--fps',str(fps),'--codec','h264','--crf','23','--concurrency','1']
        result=subprocess.run(cmd,cwd=root/'frontend',capture_output=True,text=True,timeout=max(300,(end-start)*30))
        if result.returncode:raise RuntimeError((result.stderr+'\n'+result.stdout)[-4000:])
    finally:propfile.unlink(missing_ok=True)

def validate_highlights(items,duration,count):
    valid=[]
    for item in items:
        try: start=max(0.0,float(item['start_time']));end=min(float(duration),float(item['end_time']));score=max(1.0,min(10.0,float(item['score'])))
        except (KeyError,TypeError,ValueError):continue
        if end<=start:continue
        valid.append({'title':str(item.get('title','Highlight'))[:160],'start_time':start,'end_time':end,'score':score,'hook_sentence':str(item.get('hook_sentence',''))[:500],'reason':str(item.get('reason',''))[:1000]})
    valid.sort(key=lambda x:x['score'],reverse=True);out=[]
    for x in valid:
        if all(min(x['end_time'],y['end_time'])-max(x['start_time'],y['start_time']) < min(x['end_time']-x['start_time'],y['end_time']-y['start_time'])*.5 for y in out):out.append(x)
        if len(out)>=count:break
    return out
