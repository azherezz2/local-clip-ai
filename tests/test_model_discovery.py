import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from backend.model_discovery import discover_models
class DiscoveryTests(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def write(self,base,name,data=b'x'):
  p=base/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);return p
 def test_nested_transformers_and_metadata(self):
  d=self.root/'nested'/'qwen';self.write(d,'config.json',json.dumps({'model_type':'qwen2','architectures':['Qwen2ForCausalLM'],'hidden_size':2048,'num_hidden_layers':24,'torch_dtype':'bfloat16'}).encode());self.write(d,'tokenizer.json');self.write(d,'model.safetensors')
  found=discover_models(self.root);self.assertEqual(len(found),1);m=found[0];self.assertEqual(m['classification'],'LLM');self.assertTrue(m['complete']);self.assertEqual(m['metadata']['hidden_size'],2048);self.assertIn(m['status'],('installed','unsupported'))
 def test_gguf_is_not_mislabeled_as_remote_ollama_model(self):
  self.write(self.root/'gguf','local-model.gguf',b'GGUF'+b'x'*16)
  m=discover_models(self.root)[0]
  self.assertEqual(m['format'],'GGUF');self.assertEqual(m['providers'],[]);self.assertEqual(m['status'],'unsupported')
 def test_incomplete_transformers_detected(self):
  d=self.root/'partial';self.write(d,'config.json',b'{"model_type":"llama"}');self.write(d,'tokenizer.json');m=discover_models(self.root)[0];self.assertFalse(m['complete']);self.assertEqual(m['status'],'incomplete')
 def test_pytorch_whisper_checkpoint_directory(self):
  d=self.root/'whisper-small';self.write(d,'config.json',b'{"model_type":"whisper"}');self.write(d,'model.bin',b'weights');self.write(d,'tokenizer.json');self.write(d,'preprocessor_config.json',b'{}');m=discover_models(self.root)[0];self.assertEqual(m['format'],'PyTorch Whisper');self.assertEqual(m['classification'],'Speech Recognition');self.assertTrue(m['complete'])
 def test_dummy_whisper_model_is_detected_even_without_runtime(self):
  d=self.root/'whisper-pytorch-small';self.write(d,'config.json',b'{"model_type":"whisper"}');self.write(d,'model.bin',b'dummy model bytes');self.write(d,'tokenizer.json',b'{}');self.write(d,'preprocessor_config.json',b'{}')
  with patch('backend.model_discovery._spec',return_value=False):m=discover_models(self.root)[0]
  self.assertEqual(m['format'],'PyTorch Whisper');self.assertTrue(m['complete']);self.assertEqual(m['providers'],[]);self.assertEqual(m['status'],'unsupported');self.assertIn('PyTorch Whisper runtime is not installed',m['reason'])
 def test_invalid_metadata_is_not_complete(self):
  d=self.root/'broken';self.write(d,'config.json',b'{');self.write(d,'tokenizer.json');self.write(d,'model.safetensors');m=discover_models(self.root)[0];self.assertFalse(m['complete']);self.assertIn('Invalid config',m['reason'])
 def test_native_checkpoint_requires_implementation(self):
  d=self.root/'raw';self.write(d,'model.pth');m=discover_models(self.root)[0];self.assertFalse(m['complete']);self.assertEqual(m['providers'],[])
 def test_rescan_is_duplicate_free(self):
  d=self.root/'q';self.write(d,'config.json',b'{"model_type":"qwen2","architectures":["Qwen2ForCausalLM"]}');self.write(d,'tokenizer.json');self.write(d,'model.safetensors');a=discover_models(self.root);b=discover_models(self.root);self.assertEqual([x['path'] for x in a],[x['path'] for x in b]);self.assertEqual(len(b),1)
 def test_missing_shards_is_incomplete(self):
  d=self.root/'sharded';self.write(d,'config.json',b'{"model_type":"qwen2"}');self.write(d,'tokenizer.json');self.write(d,'model.safetensors.index.json',b'{"weight_map":{"w":"model-00001-of-00002.safetensors"}}');m=discover_models(self.root)[0];self.assertFalse(m['complete'])
if __name__=='__main__':unittest.main()
