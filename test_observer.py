import copy,sqlite3,tempfile,time,unittest
from pathlib import Path
import observer as o
from test_companion_task_snapshot import TASK,A,B,DEV

class ObserverSafety(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.path=Path(self.tmp.name)/'db.sqlite'; self.db=o.connect(self.path); self.addCleanup(lambda: self.db.close())
  self.a=copy.deepcopy(A); self.b=copy.deepcopy(B); self.task=copy.deepcopy(TASK); self.start=o.companion.parse_cloud_time(self.task['startTime'])
  o.process(self.db,[self.a,self.b],[dict(self.task,id=89999,status=2)],self.start-200)
 def sync(self,t):o.process(self.db,[self.a,self.b],[t],self.start+100)
 def job(self):return self.db.execute('select * from jobs where id=?',(str(self.task['id']),)).fetchone()
 def test_matching_profile_and_brand_are_not_required(self):
  self.b.update(filamentId='OTHER',filamentVendor='NoName',devId='')
  o.select_spool(self.db,'1002',self.start-30); self.sync(self.task)
  self.assertEqual(self.job()['spool_id'],'1002')
 def test_two_identical_spools_without_choice_are_not_guessed(self):
  self.sync(dict(self.task,status=2)); self.assertIsNone(self.job()['spool_id']); self.assertEqual(self.job()['state'],'review')
 def test_selection_bound_at_start_survives_swap_restart_duplicate(self):
  o.select_spool(self.db,'1002',self.start-20); self.sync(self.task)
  o.select_spool(self.db,'1001',self.start+10); self.db.close(); self.db=o.connect(self.path)
  self.sync(dict(self.task,status=2)); self.sync(dict(self.task,status=2))
  self.assertEqual(self.job()['spool_id'],'1002'); self.assertEqual(self.job()['state'],'proposed'); self.assertEqual(self.db.execute('select count(*) from jobs').fetchone()[0],1)
 def test_initial_jobs_stay_unprocessed(self):
  self.sync(dict(self.task,id=89999,status=2)); self.assertEqual(self.db.execute('select count(*) from jobs').fetchone()[0],0)
 def test_failed_job_is_never_estimated(self):
  o.select_spool(self.db,'1001',self.start-5); self.sync(dict(self.task,status=3)); self.assertEqual(self.job()['state'],'failed')
 def test_reconnection_retrieves_new_task(self):
  def offline(*a):raise TimeoutError('offline')
  with self.assertRaises(TimeoutError):o.poll(self.db,offline)
  self.assertEqual(o.meta(self.db,'cloud'),'error')
  o.select_spool(self.db,'1001',self.start-5)
  def online(k,*args):return {'hits':[self.a,self.b]} if k=='spools' else {'hits':[dict(self.task,status=2)]}
  o.poll(self.db,online); self.assertEqual(self.job()['spool_id'],'1001'); self.assertEqual(o.meta(self.db,'cloud'),'ok')
 def test_incomplete_spool_snapshot_does_not_replace_last_library(self):
  for hits in ([dict(id=f'truncated-{i}',netWeight=1) for i in range(200)],[]):
   def fetch(kind,*args):return {'hits':hits} if kind=='spools' else {'hits':[]}
   with self.assertRaises(ValueError):o.poll(self.db,fetch)
   self.assertEqual({r[0] for r in self.db.execute('SELECT id FROM spools')},{'1001','1002'})
   self.assertEqual(o.meta(self.db,'cloud'),'error')
 def test_manual_cloud_weight_change_stays_untouched(self):
  self.a['netWeight']=123; self.sync(self.task)
  import json
  self.assertEqual(json.loads(self.db.execute('select payload from spools where id=?',('1001',)).fetchone()[0])['netWeight'],123)
 def test_observer_cannot_call_write(self):
  with self.assertRaises(ValueError):o.api('update','1001')
 def test_database_reopen_preserves_selection_and_baseline(self):
  o.select_spool(self.db,'1001',self.start-5); self.db.close(); self.db=o.connect(self.path)
  self.assertEqual(o.meta(self.db,'baseline'),'89999'); self.sync(self.task); self.assertEqual(self.job()['spool_id'],'1001')
 def test_empty_device_needs_review(self):
  o.select_spool(self.db,'1001',self.start-5); self.sync(dict(self.task,status=2,deviceId='')); self.assertEqual(self.job()['state'],'review')
 def test_multiple_devices_cannot_implicitly_bind_selection(self):
  o.select_spool(self.db,'1001',self.start-5)
  other=dict(self.task,id=90002,deviceId='OTHER')
  o.process(self.db,[self.a,self.b],[dict(self.task,status=2),other],self.start+100)
  self.assertEqual(self.job()['state'],'review');self.assertIsNone(self.job()['spool_id'])
if __name__=='__main__':unittest.main()
