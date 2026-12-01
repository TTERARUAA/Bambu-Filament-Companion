import copy,tempfile,unittest
from pathlib import Path
import observer as o,writer as w
from test_companion_task_snapshot import TASK,A,DEV
class Cloud:
 def __init__(self):self.n=500;self.calls=0
 def read(self,s):return {'id':s,'netWeight':self.n,'filamentName':'PLA'}
 def write(self,s,n):self.n=n;self.calls+=1
class PartialFlow(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.d=o.connect(Path(self.t.name)/'db');self.addCleanup(self.d.close)
  self.start=o.companion.parse_cloud_time(TASK['startTime']);self.end=self.start+1200
  o.process(self.d,[A],[dict(TASK,id=90000,status=2)],self.start-100);o.select_spool(self.d,'1001',self.start-10)
  with self.d:
   o.put(self.d,'partial_mode','auto');o.put(self.d,'partial_auto_since',self.start-20);o.put(self.d,'auto_enabled','1');o.put(self.d,'first_verified','1')
   self.d.execute('insert into progress_samples values(?,?,?,?,?,?,?)',('90001',DEV,self.end-10,5,10,50,'RUNNING'))
  self.task=dict(TASK,status=3,endTime='2026-10-24T08:20:00Z')
 def sync(self):o.process(self.d,[A],[self.task],self.end+1)
 def test_partial_auto_estimate_and_exactly_once(self):
  self.sync();r=self.d.execute('select state from jobs').fetchone();self.assertEqual(r[0],'partial_auto')
  c=Cloud();p=w.preview(self.d,'90001',c);self.assertTrue(p['partial']);self.assertEqual(p['grams'],12)
  w.submit(self.d,p,c,require_auto=True);self.assertEqual(c.n,488);self.sync()
  with self.assertRaises(w.ReconciliationRequired):w.preview(self.d,'90001',c)
  self.assertEqual(c.calls,1)
 def test_off_mode_never_generates_writeable_proposal(self):
  with self.d:o.put(self.d,'partial_mode','off')
  self.sync();self.assertEqual(self.d.execute('select state from jobs').fetchone()[0],'failed')
  with self.assertRaises(w.ReconciliationRequired):w.preview(self.d,'90001',Cloud())
 def test_manual_mode_blocks_auto_but_allows_review(self):
  with self.d:o.put(self.d,'partial_mode','manual')
  self.sync();self.assertEqual(self.d.execute('select state from jobs').fetchone()[0],'partial_review')
  c=Cloud();p=w.preview(self.d,'90001',c)
  with self.assertRaises(w.ReconciliationRequired):w.submit(self.d,p,c,require_auto=True)
  self.assertEqual(c.calls,0)
 def test_lost_connection_stale_progress_no_proposal(self):
  with self.d:self.d.execute('update progress_samples set observed_at=?',(self.start+100,))
  self.sync();self.assertEqual(self.d.execute('select state from jobs').fetchone()[0],'failed')
 def test_spool_swap_during_job_requires_manual(self):
  o.select_spool(self.d,'1001',self.start+200);self.sync();self.assertEqual(self.d.execute('select state from jobs').fetchone()[0],'failed')
 def test_enabling_auto_after_job_does_not_retroactively_debit(self):
  with self.d:o.put(self.d,'partial_auto_since',self.start+1)
  self.sync();self.assertEqual(self.d.execute('select state from jobs').fetchone()[0],'partial_review')
if __name__=='__main__':unittest.main()
