"""Provider discovery for Ollama generation and Faster-Whisper transcription."""
import os
from importlib.util import find_spec
AI_PROVIDER=os.getenv('AI_PROVIDER','ollama').strip().lower()
SUPPORTED={'ollama'}
OLLAMA_CONNECTION_VERIFIED=False
def mark_ollama_verified(value:bool):
 global OLLAMA_CONNECTION_VERIFIED
 OLLAMA_CONNECTION_VERIFIED=bool(value)
def validate_provider(name=None):
 name=(name or AI_PROVIDER).strip().lower()
 if name not in SUPPORTED:raise ValueError(f'Invalid AI_PROVIDER {name!r}; choose ollama')
 return name
def provider_availability():
 configured=bool(os.getenv('OLLAMA_MODEL','').strip() and os.getenv('OLLAMA_API_URL','').strip() and os.getenv('OLLAMA_API_KEY','').strip())
 verified=configured and OLLAMA_CONNECTION_VERIFIED
 state='proxy connection verified' if verified else 'proxy connection not verified'
 result={'ollama':{'available':verified,'configured':configured,'connection_verified':verified,'selected':True,'runtime_url':os.getenv('OLLAMA_API_URL',''),'note':f"Model: {os.getenv('OLLAMA_MODEL','not configured')}; {state}; API key {'configured' if os.getenv('OLLAMA_API_KEY','').strip() else 'missing'}"}}
 result['faster_whisper']={'available':find_spec('faster_whisper') is not None,'selected':False,'note':'Used only to load and transcribe Faster-Whisper models'}
 return result

# Compatibility metadata consumed by the existing Model Hub/API.
PROVIDERS={
 'ollama':{'package':'Ollama API proxy','class':'Ollama','available':False,'configured':bool(os.getenv('OLLAMA_MODEL','').strip() and os.getenv('OLLAMA_API_URL','').strip() and os.getenv('OLLAMA_API_KEY','').strip()),'note':'Configured through OLLAMA_MODEL, OLLAMA_API_URL, and OLLAMA_API_KEY.'},
}
