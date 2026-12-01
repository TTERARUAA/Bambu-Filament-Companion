import tempfile, unittest
from pathlib import Path
import observer as o, writer as w
class Cloud:
 def __init__(self):self.sp={'id':'2','netWeight':500,'filamentName':'PETG'};self.calls=0;self.timeout=False
 def read(self,s):return dict(self.sp)
 def write(self,s,n):self.calls+=1;self.sp['netWeight']=n; (lambda: (_ for _ in ()).throw(TimeoutError()))() if self.timeout else None
class Tests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.path=Path(self.t.name)/'x.db';self.db=o.connect(self.path);self.addCleanup(lambda:self.db.close());self.cloud=Cloud()
  self.db.execute("insert into jobs values(?,?,?,?,?,?,?,?,?,?)",('1','D',1,'print',2,'2',20.4,'proposed','',o.now()));self.db.commit()
 def test_one_write_and_verified_readback(self):
  p=w.preview(self.db,'1',self.cloud);w.submit(self.db,p,self.cloud)
  self.assertEqual(self.cloud.sp['netWeight'],480);self.assertEqual(self.db.execute('select state from writes').fetchone()[0],'applied')
  with self.assertRaises(w.ReconciliationRequired):w.submit(self.db,p,self.cloud)
  self.assertEqual(self.cloud.calls,1)
 def test_unknown_result_blocks_restart_and_other_jobs(self):
  p=w.preview(self.db,'1',self.cloud);self.cloud.timeout=True
  with self.assertRaises(w.ReconciliationRequired):w.submit(self.db,p,self.cloud)
  self.db.close();self.db=o.connect(self.path)
  self.assertEqual(self.db.execute('select state from writes').fetchone()[0],'uncertain')
  with self.assertRaises(w.ReconciliationRequired):w.submit(self.db,p,self.cloud)
  self.assertEqual(self.cloud.calls,1)
 def test_manual_weight_change_between_preview_and_confirmation(self):
  p=w.preview(self.db,'1',self.cloud);self.cloud.sp['netWeight']=420
  with self.assertRaises(w.ReconciliationRequired):w.submit(self.db,p,self.cloud)
  self.assertEqual(self.cloud.calls,0)
 def test_low_stock_stops(self):
  self.cloud.sp['netWeight']=1
  with self.assertRaises(w.ReconciliationRequired):w.preview(self.db,'1',self.cloud)
 def test_unfinished_or_failed_not_written(self):
  self.db.execute("update jobs set status=3,state='failed'");self.db.commit()
  with self.assertRaises(w.ReconciliationRequired):w.preview(self.db,'1',self.cloud)
 def test_power_loss_after_send_keeps_intent(self):
  p=w.preview(self.db,'1',self.cloud)
  def crash(s,n):self.cloud.calls+=1;self.cloud.sp['netWeight']=n;raise SystemExit('simulated power loss')
  self.cloud.write=crash
  with self.assertRaises(SystemExit):w.submit(self.db,p,self.cloud)
  self.db.close();self.db=o.connect(self.path)
  self.assertEqual(self.db.execute('select state from writes').fetchone()[0],'uncertain')
  with self.assertRaises(w.ReconciliationRequired):w.preview(self.db,'1',self.cloud)
 def test_auto_requires_verified_first_write(self):
  with self.assertRaises(w.ReconciliationRequired):w.set_auto(self.db,True)
  self.assertNotEqual(o.meta(self.db,'auto_enabled'),'1')
 def test_auto_can_be_toggled_after_user_verifies(self):
  p=w.preview(self.db,'1',self.cloud);w.submit(self.db,p,self.cloud);w.confirm_first_check(self.db,'1')
  w.set_auto(self.db,True);self.assertEqual(o.meta(self.db,'auto_enabled'),'1')
  w.set_auto(self.db,False);self.assertEqual(o.meta(self.db,'auto_enabled'),'0')
 def test_uncertain_review_never_enables_retry(self):
  p=w.preview(self.db,'1',self.cloud);self.cloud.timeout=True
  with self.assertRaises(w.ReconciliationRequired):w.submit(self.db,p,self.cloud)
  w.review_uncertain(self.db,'1',self.cloud,True)
  self.assertEqual(self.db.execute('select state from writes').fetchone()[0],'applied')
  with self.assertRaises(w.ReconciliationRequired):w.submit(self.db,p,self.cloud)
 def test_auto_disabled_before_commit_sends_nothing(self):
  p=w.preview(self.db,'1',self.cloud)
  with self.assertRaises(w.ReconciliationRequired):w.submit(self.db,p,self.cloud,require_auto=True)
  self.assertEqual(self.cloud.calls,0);self.assertEqual(self.db.execute('select count(*) from writes').fetchone()[0],0)
if __name__=='__main__':unittest.main()
