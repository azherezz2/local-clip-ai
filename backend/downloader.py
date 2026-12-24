"""Safe yt-dlp integration for authorized public YouTube videos."""
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import re
from backend.services import probe
ALLOWED_HOSTS={'youtube.com','www.youtube.com','m.youtube.com','youtu.be'}
def validate_youtube_url(url:str)->str:
 p=urlparse(url)
 if p.scheme not in ('http','https') or (p.hostname or '').lower() not in ALLOWED_HOSTS:raise ValueError('Provide a supported YouTube URL')
 vid=p.path.strip('/').split('/')[-1] if p.hostname=='youtu.be' else parse_qs(p.query).get('v',[''])[0]
 if not re.fullmatch(r'[A-Za-z0-9_-]{6,20}',vid):raise ValueError('Could not identify a YouTube video ID')
 return vid
def metadata(url:str)->dict:
 vid=validate_youtube_url(url)
 try:import yt_dlp
 except ImportError as e:raise RuntimeError('yt-dlp is not installed; install requirements.txt') from e
 with yt_dlp.YoutubeDL({'quiet':True,'no_warnings':True,'skip_download':True,'noplaylist':True}) as ydl:info=ydl.extract_info(url,download=False)
 return {'id':vid,'title':info.get('title'),'channel':info.get('channel') or info.get('uploader'),'duration':info.get('duration'),'thumbnail':info.get('thumbnail'),'webpage_url':info.get('webpage_url')}
def download(url:str,dest:Path,progress=None)->dict:
 vid=validate_youtube_url(url);dest.mkdir(parents=True,exist_ok=True)
 try:import yt_dlp
 except ImportError as e:raise RuntimeError('yt-dlp is not installed; install requirements.txt') from e
 def hook(d):
  if progress and d.get('status')=='downloading':progress({'percent':d.get('_percent_str','').strip(),'speed':d.get('_speed_str','').strip(),'eta':d.get('_eta_str','').strip()})
 with yt_dlp.YoutubeDL({'format':'bv*+ba/b','merge_output_format':'mp4','outtmpl':str(dest/f'{vid}.%(ext)s'),'noplaylist':True,'continuedl':True,'progress_hooks':[hook],'quiet':True}) as ydl:
  info=ydl.extract_info(url,download=True);file=Path(ydl.prepare_filename(info)).with_suffix('.mp4')
 if not file.is_file() or file.stat().st_size<1024:raise RuntimeError('yt-dlp completed without a valid media file')
 media=probe(file)
 if not media.get('probe_available') or not media.get('duration'):raise RuntimeError('Downloaded file failed FFprobe validation')
 return {'id':vid,'path':str(file.resolve()),'size_bytes':file.stat().st_size,**media}
