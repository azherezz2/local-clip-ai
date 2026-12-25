import tempfile,unittest
from pathlib import Path
from backend.services import safe_media_path,validate_highlights,VIDEO_EXTENSIONS
from backend.providers.registry import PROVIDERS,provider_availability,mark_ollama_verified
import os
from unittest.mock import patch
class ServiceTests(unittest.TestCase):
 def test_highlight_timestamps_are_clamped_and_ordered(self):
  got=validate_highlights([{'title':'ok','start_time':-3,'end_time':200,'score':12},{'start_time':4,'end_time':4,'score':4}],100,5)
  self.assertEqual(len(got),1);self.assertEqual(got[0]['start_time'],0);self.assertEqual(got[0]['end_time'],100);self.assertEqual(got[0]['score'],10)
 def test_highlights_remove_duplicates_and_limit(self):
  xs=[{'title':str(i),'start_time':0,'end_time':10,'score':i+1} for i in range(5)]
  got=validate_highlights(xs,20,2);self.assertEqual(len(got),1);self.assertEqual(got[0]['title'],'4')
 def test_media_path_blocks_traversal(self):
  with self.assertRaises(ValueError):safe_media_path('../secret')
 def test_provider_registry_reports_all(self):
  self.assertEqual(set(PROVIDERS),{'ollama'});self.assertIn('available',PROVIDERS['ollama'])
 def test_ollama_is_configured_but_not_available_before_remote_probe(self):
  mark_ollama_verified(False)
  with patch.dict(os.environ,{'OLLAMA_MODEL':'opencoder:latest','OLLAMA_API_URL':'https://proxy.example','OLLAMA_API_KEY':'test-secret'}):
   provider=provider_availability()['ollama'];self.assertTrue(provider['configured']);self.assertFalse(provider['available']);self.assertFalse(provider['connection_verified'])
 def test_upload_extensions(self):self.assertIn('.mp4',VIDEO_EXTENSIONS);self.assertNotIn('.exe',VIDEO_EXTENSIONS)
if __name__=='__main__':unittest.main()
