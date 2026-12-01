import tempfile,unittest
from pathlib import Path
import observer as o,writer as w
from test_writer import Cloud

class Corrections(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.path=Path(self.t.name)/'db';self.d=o.connect(self.path);self.addCleanup(lambda:self.d.close());self.c=Cloud()
  with self.d:self.d.execute('insert into jobs values(?,?,?,?,?,?,?,?,?,?)',('1','D',1,'print',2,'2',25.0,'proposed','',o.now()))
  w.submit(self.d,w.preview(self.d,'1',self.c),self.c)
 def correction(self,target):return w.correction_submit(self.d,w.correction_preview(self.d,'1',target,self.c),self.c)
 def test_return_difference_and_repeat_rejected(self):
  self.correction(18);self.assertEqual(self.c.sp['netWeight'],482)
  with self.assertRaises(w.ReconciliationRequired):w.correction_preview(self.d,'1',18,self.c)
  self.assertEqual(self.c.calls,2)
 def test_increase_and_repeated_corrections(self):
  self.correction(18);self.correction(22);self.assertEqual(self.c.sp['netWeight'],478)
  self.assertEqual(self.d.execute('select count(*) from corrections').fetchone()[0],2)
 def test_fractional_residuals(self):
  self.correction(24.8);self.assertEqual(self.c.sp['netWeight'],475)
  self.correction(24.4);self.assertEqual(self.c.sp['netWeight'],476)
  self.assertAlmostEqual(self.d.execute('select grams from residuals').fetchone()[0],.4)
 def test_changed_cloud_between_preview_and_submit(self):
  p=w.correction_preview(self.d,'1',18,self.c);self.c.sp['netWeight']=450
  with self.assertRaises(w.ReconciliationRequired):w.correction_submit(self.d,p,self.c)
  self.assertEqual(self.c.calls,1)
 def test_crash_blocks_all_until_review(self):
  p=w.correction_preview(self.d,'1',18,self.c)
  def crash(s,n):self.c.calls+=1;self.c.sp['netWeight']=n;raise SystemExit()
  self.c.write=crash
  with self.assertRaises(SystemExit):w.correction_submit(self.d,p,self.c)
  self.d.close();self.d=o.connect(self.path);self.assertTrue(w.has_uncertain(self.d))
  with self.assertRaises(w.ReconciliationRequired):w.correction_preview(self.d,'1',18,self.c)
  w.correction_review(self.d,'1',self.c,True);self.assertFalse(w.has_uncertain(self.d));self.assertEqual(self.c.sp['netWeight'],482)
 def test_stale_confirmation_not_applied_twice(self):
  p=w.correction_preview(self.d,'1',18,self.c);w.correction_submit(self.d,p,self.c)
  with self.assertRaises(w.ReconciliationRequired):w.correction_submit(self.d,p,self.c)
  self.assertEqual(self.c.calls,2)
 def test_manual_cloud_edit_blocks_correction(self):
  self.c.sp['netWeight']=420
  with self.assertRaises(w.ReconciliationRequired):w.correction_preview(self.d,'1',18,self.c)
 def test_subgram_no_cloud_write(self):
  self.correction(24.9);self.assertEqual(self.c.calls,1);self.assertEqual(self.c.sp['netWeight'],475)
 def test_above_spool_capacity_rejected(self):
  old_read=self.c.read
  self.c.read=lambda sid:dict(old_read(sid),totalNetWeight=480)
  with self.assertRaises(w.ReconciliationRequired):w.correction_preview(self.d,'1',0,self.c)
 def test_timeout_blocks_unrelated_job_and_auto_enable(self):
  self.c.timeout=True;p=w.correction_preview(self.d,'1',18,self.c)
  with self.assertRaises(w.ReconciliationRequired):w.correction_submit(self.d,p,self.c)
  with self.d:self.d.execute('insert into jobs values(?,?,?,?,?,?,?,?,?,?)',('2','D',2,'new',2,'2',2,'proposed','',o.now()));o.put(self.d,'first_verified','1')
  with self.assertRaises(w.ReconciliationRequired):w.preview(self.d,'2',self.c)
  with self.assertRaises(w.ReconciliationRequired):w.set_auto(self.d,True)
 def test_manual_review_not_applied_keeps_fraction_and_closes_record(self):
  p=w.correction_preview(self.d,'1',18.2,self.c)
  def fail(s,n):raise TimeoutError()
  self.c.write=fail
  with self.assertRaises(w.ReconciliationRequired):w.correction_submit(self.d,p,self.c)
  w.correction_review(self.d,'1',self.c,False)
  self.assertFalse(w.has_uncertain(self.d));self.assertAlmostEqual(self.d.execute('select grams from residuals').fetchone()[0],0)

if __name__=='__main__':unittest.main()
