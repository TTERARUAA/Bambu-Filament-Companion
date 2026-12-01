import tempfile,unittest
from pathlib import Path
import observer as o
import writer_experimental as w
class WriterTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.db=o.connect(Path(self.tmp.name)/'db'); self.addCleanup(self.db.close)
 def test_success_and_no_duplicate(self):
  cloud={'x':500}; calls=[]
  def read(s):return cloud[s]
  def write(s,n):calls.append(n); cloud[s]=n
  self.assertEqual(w.submit(self.db,'1','x',500,20,read,write),480)
  with self.assertRaises(w.ReconciliationRequired):w.submit(self.db,'1','x',480,20,read,write)
  self.assertEqual(calls,[480])
 def test_uncertain_result_persists_after_reopen(self):
  p=Path(self.tmp.name)/'db'; calls=[]
  def write(*a):calls.append(a); raise TimeoutError()
  with self.assertRaises(w.ReconciliationRequired):w.submit(self.db,'2','x',500,20,lambda s:500,write)
  other=o.connect(p)
  try:
   with self.assertRaises(w.ReconciliationRequired):w.submit(other,'2','x',500,20,lambda s:500,write)
   self.assertEqual(other.execute('select state from writes').fetchone()[0],'uncertain')
  finally:other.close()
  self.assertEqual(len(calls),1)
 def test_concurrent_change_before_write_blocks(self):
  with self.assertRaises(w.ReconciliationRequired):w.submit(self.db,'3','x',500,20,lambda s:480,lambda *a:self.fail('must not write'))
if __name__=='__main__':unittest.main()
