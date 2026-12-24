from importlib.util import find_spec
PROVIDERS={
 'transformers':{'package':'transformers','class':'AutoModelForCausalLM + AutoTokenizer','available':bool(find_spec('transformers')),'note':'Local Hugging Face config and weights required; no downloads.'},
 'pytorch':{'package':'torch','class':'torch','available':bool(find_spec('torch')),'note':'Requires a compatible local model implementation; does not load arbitrary state dicts.'},
 'tensorrt':{'package':'tensorrt','class':'TensorRT engine runtime','available':bool(find_spec('tensorrt')),'note':'Optional CUDA/TensorRT engine; unavailable gracefully on CPU-only systems.'}}
