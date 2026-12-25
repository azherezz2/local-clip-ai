import json
import sqlite3
import subprocess
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from backend import main
from backend.services import ROOT,render_cut,render_remotion


class RenderPipelineTests(unittest.TestCase):
 def test_remotion_export_receives_ai_edit_props_and_fps(self):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);source=root/'source.mp4';output=root/'edited.mp4';source.touch();captured={}
   def fake_run(command,**kwargs):
    props_path=Path(command[command.index('--props')+1]);captured['props']=json.loads(props_path.read_text());captured['command']=command
    return subprocess.CompletedProcess(command,0,'','')
   with patch('backend.services.subprocess.run',side_effect=fake_run):
    render_remotion(source,output,2,8,ratio='9:16',captions=[{'start':0,'end':1,'text':'Hook'}],title='Overlay',font_size=56,transition='slide',fps=25,framing='blur',visual_style='cinematic')
   self.assertEqual(captured['props']['captions'],[{'start':0,'end':1,'text':'Hook'}])
   self.assertEqual(captured['props']['title'],'Overlay');self.assertEqual(captured['props']['fontSize'],56)
   self.assertEqual(captured['props']['framing'],'blur');self.assertEqual(captured['props']['visualStyle'],'cinematic')
   self.assertEqual(captured['props']['transition'],'slide');self.assertEqual(captured['command'][captured['command'].index('--fps')+1],'25')
   self.assertEqual(captured['command'][captured['command'].index('--frames')+1],'0-149')

 def test_remotion_failure_falls_back_to_ffmpeg_and_records_renderer(self):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);database=root/'jobs.sqlite3';source=root/'source.mp4';source.touch();job_id='remotion-fallback';output_name='fallback.mp4'
   with sqlite3.connect(database) as connection:
    connection.execute('CREATE TABLE jobs(id TEXT PRIMARY KEY,kind TEXT,status TEXT,progress INTEGER,error TEXT,renderer TEXT)')
    connection.execute('CREATE TABLE videos(id TEXT PRIMARY KEY,path TEXT,duration REAL)')
    connection.execute('INSERT INTO jobs(id,kind,status,progress) VALUES(?,?,?,?)',(job_id,'render','queued',0))
    connection.execute('INSERT INTO videos(id,path,duration) VALUES(?,?,?)',('video',str(source),10))
   with patch.object(main,'DB',database),patch.object(main,'effective_renderer',return_value='remotion'),patch.object(main,'render_remotion',side_effect=RuntimeError('Chromium shared library is missing')),patch.object(main,'render_cut') as fallback:
    main.run_render(job_id,main.RenderRequest(video_id='video',start_time=0,end_time=5),output_name)
   fallback.assert_called_once()
   with sqlite3.connect(database) as connection:
    status,renderer=connection.execute('SELECT status,renderer FROM jobs WHERE id=?',(job_id,)).fetchone()
    events=connection.execute('SELECT message FROM job_events WHERE job_id=?',(job_id,)).fetchall()
   self.assertEqual((status,renderer),('complete','ffmpeg-fallback'))
   self.assertTrue(any('FFmpeg fallback' in row[0] for row in events))

 def test_configured_remotion_render_produces_playable_mp4_on_current_runtime(self):
  ffmpeg=subprocess.run(['ffmpeg','-version'],capture_output=True)
  if ffmpeg.returncode: self.skipTest('FFmpeg is not installed')
  token=uuid.uuid4().hex;source=ROOT/f'qa-source-{token}.mp4';output_name=f'qa-output-{token}.mp4';output=ROOT/output_name
  try:
   subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','testsrc2=size=640x360:rate=24','-f','lavfi','-i','sine=frequency=440:sample_rate=44100','-t','2','-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac',str(source)],check=True,timeout=60)
   with tempfile.TemporaryDirectory() as folder:
    database=Path(folder)/'jobs.sqlite3';job_id=token
    with sqlite3.connect(database) as connection:
     connection.execute('CREATE TABLE jobs(id TEXT PRIMARY KEY,kind TEXT,status TEXT,progress INTEGER,error TEXT,renderer TEXT)')
     connection.execute('CREATE TABLE videos(id TEXT PRIMARY KEY,path TEXT,duration REAL)')
     connection.execute('INSERT INTO jobs(id,kind,status,progress) VALUES(?,?,?,?)',(job_id,'render','queued',0))
     connection.execute('INSERT INTO videos(id,path,duration) VALUES(?,?,?)',(token,str(source),2))
    with patch.object(main,'DB',database),patch.dict('os.environ',{'LOCAL_CLIPPER_RENDERER':'remotion'}):
     main.run_render(job_id,main.RenderRequest(video_id=token,start_time=0,end_time=1.5,title='test',framing='blur',visual_style='warm'),output_name)
    with sqlite3.connect(database) as connection:status,renderer=connection.execute('SELECT status,renderer FROM jobs WHERE id=?',(job_id,)).fetchone()
    self.assertEqual(status,'complete');self.assertIn(renderer,('remotion','ffmpeg-fallback'));self.assertTrue(output.is_file())
    probe=subprocess.run(['ffprobe','-v','error','-show_entries','format=duration:stream=codec_name','-of','json',str(output)],capture_output=True,text=True,check=True,timeout=30)
    data=json.loads(probe.stdout);self.assertTrue(any(x.get('codec_name')=='h264' for x in data['streams']));self.assertGreater(float(data['format']['duration']),1)
  finally:
   source.unlink(missing_ok=True);output.unlink(missing_ok=True)

 def test_unsupported_visual_preset_is_rejected(self):
  with self.assertRaises(main.HTTPException) as error:
   main.enqueue_render(main.RenderRequest(video_id='v',start_time=0,end_time=1,visual_style='arbitrary-filter'))
  self.assertEqual(error.exception.status_code,422)

 def test_ffmpeg_framing_presets_produce_vertical_mp4(self):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);source=root/'source.mp4'
   subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','lavfi','-i','testsrc2=size=320x180:rate=12','-t','1','-c:v','libx264','-pix_fmt','yuv420p',str(source)],check=True,timeout=30)
   for framing in ('crop','blur','contain'):
    output=root/f'{framing}.mp4';render_cut(source,output,0,.8,framing=framing,visual_style='monochrome')
    probe=subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','json',str(output)],capture_output=True,text=True,check=True,timeout=30)
    stream=json.loads(probe.stdout)['streams'][0]
    self.assertEqual((stream['width'],stream['height']),(720,1280),framing)


if __name__=='__main__':unittest.main()
