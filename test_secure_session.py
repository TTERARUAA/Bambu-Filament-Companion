import os,tempfile,unittest
from pathlib import Path
import secure_session as s

@unittest.skipUnless(os.name=='nt','Windows DPAPI required')
class SessionTests(unittest.TestCase):
 def test_encrypted_roundtrip_and_overwrite(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'session';s.save(p,'synthetic-secret',123)
   self.assertNotIn(b'synthetic-secret',p.read_bytes());self.assertEqual(s.load(p)['token'],'synthetic-secret')
   s.save(p,'replacement');self.assertEqual(s.load(p)['token'],'replacement')
 def test_corruption_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'session';p.write_bytes(b'broken')
   with self.assertRaises((OSError,ValueError)):s.load(p)
