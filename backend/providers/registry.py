from importlib.util import find_spec
PROVIDERS={
 'transformers':{'package':'transformers','class':'AutoModelForCausalLM + AutoTokenizer','available':bool(find_spec('transformers')),'note':'Local Hugging Face config and weights required; no downloads.'},
 'pytorch':{'package':'torch','class':'torch','available':bool(find_spec('torch')),'note':'Requires a compatible local model implementation; does not load arbitrary state dicts.'},
 'tensorrt':{'package':'tensorrt','class':'TensorRT engine runtime','available':bool(find_spec('tensorrt')),'note':'Optional CUDA/TensorRT engine; unavailable gracefully on CPU-only systems.'}}
# Resolved at startup and again by model discovery: availability is runtime evidence.
def provider_availability():
 result={k:v for k,v in PROVIDERS.items() if k!='tensorrt'}
 try: import faster_whisper  # noqa: F401
 except Exception: pass
 else: result['faster-whisper']={'package':'faster-whisper','available':True,'note':'CTranslate2 model directories only'}
 try: import llama_cpp  # noqa: F401
 except Exception:pass
 else: result['llama.cpp']={'package':'llama-cpp-python','available':True,'note':'GGUF files only'}
 return result
