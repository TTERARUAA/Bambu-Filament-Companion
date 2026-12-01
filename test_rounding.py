import tempfile,unittest
from pathlib import Path
import observer as o,writer as w
class Cloud:
 def __init__(self,n=1000):self.weight=n;self.calls=0
 def read(self,s):return {'id':s,'netWeight':self.weight,'filamentName':'PETG'}
 def write(self,s,n):self.calls+=1;self.weight=n
class Tests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.path=Path(self.t.name)/'x';self.d=o.connect(self.path);self.addCleanup(lambda:self.d.close());self.c=Cloud()
 def job(self,n,g):
  self.d.execute('insert into jobs values(?,?,?,?,?,?,?,?,?,?)',(str(n),'D',n,'p',2,'S',g,'proposed','',o.now()));self.d.commit()
 def test_four_small_jobs_accumulate_without_fake_zero_write(self):
  for n in range(4):
   self.job(n+1,.2);p=w.preview(self.d,str(n+1),self.c);w.submit(self.d,p,self.c)
  self.assertEqual(self.c.weight,999);self.assertEqual(self.c.calls,1);self.assertAlmostEqual(self.d.execute('select grams from residuals').fetchone()[0],-.2)
 def test_historical_actual_write_migrates_residual_once(self):
  self.job(1,10.65);self.d.execute("insert into writes values('1','S','applied',946,935,'t')");self.d.execute("delete from meta where key='rounding_migrated'");self.d.commit();self.d.close();self.d=o.connect(self.path)
  self.assertAlmostEqual(self.d.execute('select grams from residuals').fetchone()[0],-.35)
  self.d.close();self.d=o.connect(self.path);self.assertAlmostEqual(self.d.execute('select grams from residuals').fetchone()[0],-.35)
 def test_zero_write_not_first_verification(self):
  self.job(1,.2);p=w.preview(self.d,'1',self.c);w.submit(self.d,p,self.c)
  with self.assertRaises(w.ReconciliationRequired):w.confirm_first_check(self.d,'1')
 def test_manual_cloud_edit_resets_old_fraction(self):
  self.job(1,.4);w.submit(self.d,w.preview(self.d,'1',self.c),self.c)
  self.assertAlmostEqual(self.d.execute('select grams from residuals').fetchone()[0],.4)
  self.c.weight=900
  self.job(2,.2);w.submit(self.d,w.preview(self.d,'2',self.c),self.c)
  self.assertEqual(self.c.weight,900);self.assertAlmostEqual(self.d.execute('select grams from residuals').fetchone()[0],.2)
 def test_uncertain_result_does_not_advance_fraction(self):
  self.job(1,1.4);p=w.preview(self.d,'1',self.c)
  def fail(*args):raise TimeoutError()
  self.c.write=fail
  with self.assertRaises(w.ReconciliationRequired):w.submit(self.d,p,self.c)
  self.assertIsNone(self.d.execute('select grams from residuals').fetchone())
if __name__=='__main__':unittest.main()
