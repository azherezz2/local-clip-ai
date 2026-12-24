#!/usr/bin/env python3
"""Download and validate explicitly selected public local models."""
import argparse, os, shutil, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
MODELS={'qwen':('onnx-community/Qwen3-0.6B-ONNX','qwen3-0.6b'),'whisper':('Systran/faster-whisper-small','faster-whisper-small')}
def load_env():
 p=ROOT/'.env'
 if p.exists():
  for line in p.read_text().splitlines():
   if line.strip() and not line.lstrip().startswith('#') and '=' in line:
    k,v=line.split('=',1);os.environ.setdefault(k.strip(),v.strip().strip('"\''))
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('model',choices=['list','qwen','whisper','all']);ap.add_argument('--directory',type=Path,default=ROOT/'models');a=ap.parse_args();load_env()
 if a.model=='list':
  for k,(repo,name) in MODELS.items():print(f'{k}: {repo} -> {a.directory/name}')
  return 0
 try:from huggingface_hub import snapshot_download
 except ImportError:print('ERROR: install huggingface_hub (python -m pip install huggingface_hub)',file=sys.stderr);return 2
 choices=MODELS if a.model=='all' else {a.model:MODELS[a.model]};a.directory.mkdir(parents=True,exist_ok=True)
 for key,(repo,name) in choices.items():
  dest=(a.directory/name).resolve();dest.parent.mkdir(parents=True,exist_ok=True)
  if dest.exists() and any(dest.iterdir()):print(f'ERROR: destination exists and is non-empty: {dest}; refusing to overwrite',file=sys.stderr);return 2
  if shutil.disk_usage(dest.parent).free<1024**3:print('ERROR: less than 1 GiB free disk space',file=sys.stderr);return 2
  print(f'Downloading {repo} to {dest}',flush=True)
  try:snapshot_download(repo_id=repo,local_dir=str(dest),token=os.getenv('HF_TOKEN'),max_workers=4)
  except Exception as e:print(f'ERROR downloading {repo}: {type(e).__name__}: {e}',file=sys.stderr);return 1
  if key=='qwen' and not (dest/'config.json').is_file():print('ERROR: Qwen download lacks config.json',file=sys.stderr);return 1
  if key=='whisper' and not (dest/'model.bin').is_file():print('ERROR: Whisper download lacks CTranslate2 model.bin',file=sys.stderr);return 1
  print(f'VALIDATED {key}: {dest}')
 return 0
if __name__=='__main__':raise SystemExit(main())
