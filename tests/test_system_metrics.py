import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend import main


class SystemMetricsTests(unittest.TestCase):
 def test_proc_cpu_delta(self):
  with tempfile.TemporaryDirectory() as folder:
   path=Path(folder)/'stat';path.write_text('cpu 100 0 50 850 0\ncpu0 50 0 25 425 0\n')
   before=main._read_proc_cpu(path);path.write_text('cpu 150 0 50 900 0\ncpu0 75 0 25 450 0\n')
   after=main._read_proc_cpu(path)
  self.assertEqual(before,(1000,850));self.assertEqual(after,(1100,900));self.assertEqual(main._cpu_delta_percent(before,after),50.0)

 def test_termux_top_cpu_summary(self):
  self.assertEqual(main._parse_top_cpu('800%cpu 100%user 0%nice 100%sys 600%idle 0%iow'),25.0)
  self.assertEqual(main._parse_top_cpu('%Cpu(s):  8.0 us, 2.0 sy, 90.0 id'),10.0)

 def test_proc_memory_percent_and_bytes(self):
  with tempfile.TemporaryDirectory() as folder:
   path=Path(folder)/'meminfo';path.write_text('MemTotal: 8192 kB\nMemAvailable: 2048 kB\nMemFree: 1000 kB\n')
   data=main._read_proc_memory(path)
  self.assertEqual(data,{'memory_percent':75.0,'memory_available_bytes':2097152,'memory_used_bytes':6291456})

 def test_health_uses_proc_fallback_when_psutil_is_missing(self):
  with patch.object(main,'psutil',None),patch.object(main,'_cpu_previous',(100,50)),patch.object(main,'_read_proc_cpu',return_value=(200,100)),patch.object(main,'_read_proc_memory',return_value={'memory_percent':64.0,'memory_available_bytes':360,'memory_used_bytes':640}):
   result=main.health()
  self.assertEqual(result['cpu_percent'],50.0);self.assertEqual(result['memory_percent'],64.0);self.assertEqual(result['memory_available_bytes'],360)


if __name__=='__main__':unittest.main()
