import unittest,tempfile
from pathlib import Path
import partial_estimate as p
from test_partial_flow import Cloud
from test_companion_task_snapshot import TASK,A
import observer as o,writer as w

class TimeEstimate(unittest.TestCase):
 def estimate(self,**changes):
  args=dict(planned_grams=20,started_at=1000,ended_at=1900,planned_seconds=1800,sample=None,spool_unchanged=True,pause_type=0,now=1900);args.update(changes);return p.estimate_by_time(**args)
 def test_elapsed_approximation(self):
  e=self.estimate();self.assertEqual(e['grams'],10);self.assertEqual(e['method'],'elapsed_ratio');self.assertIn('паузы',e['detail'])
 def test_cancel_during_prepare_is_rejected(self):self.assertIsNone(self.estimate(ended_at=1050))
 def test_missing_or_invalid_timing_rejected(self):
  for v in (None,0,-1,float('nan'),float('inf'),True):
   with self.subTest(v=v):self.assertIsNone(self.estimate(planned_seconds=v))
 def test_future_and_end_before_start_rejected(self):
  self.assertIsNone(self.estimate(ended_at=2200,now=1900));self.assertIsNone(self.estimate(ended_at=900))
 def test_near_finish_rejected(self):self.assertIsNone(self.estimate(ended_at=2700))
 def test_known_pause_or_spool_change_rejected(self):
  self.assertIsNone(self.estimate(pause_type=2));self.assertIsNone(self.estimate(pause_type=None));self.assertIsNone(self.estimate(spool_unchanged=False));self.assertIsNone(self.estimate(sample={'state':'PAUSE','observed_at':1800}))
 def test_fresh_zero_progress_rejected(self):self.assertIsNone(self.estimate(sample={'state':'RUNNING','observed_at':1880,'layer':0,'total_layers':20,'percent':0}))
 def test_conflicting_observations_rejected(self):
  self.assertIsNone(self.estimate(sample={'state':'RUNNING','observed_at':1500,'layer':19,'total_layers':20,'percent':95}))
  self.assertIsNone(self.estimate(sample={'state':'RUNNING','observed_at':1880,'layer':2,'total_layers':20,'percent':90}))

class TimeFlow(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.d=o.connect(Path(self.t.name)/'db');self.addCleanup(lambda:self.d.close())
  self.start=o.companion.parse_cloud_time(TASK['startTime']);self.end=self.start+1200
  o.process(self.d,[A],[dict(TASK,id=90000,status=2)],self.start-100);o.select_spool(self.d,'1001',self.start-10)
  with self.d:o.put(self.d,'partial_mode','auto');o.put(self.d,'partial_auto_since',self.start-20);o.put(self.d,'time_auto_since',self.start-1);o.put(self.d,'auto_enabled','1');o.put(self.d,'first_verified','1')
  self.task=dict(TASK,status=3,endTime='2026-10-24T08:20:00Z',costTime=2400,pauseType=0)
 def sync(self):o.process(self.d,[A],[self.task],self.end+1)
 def test_time_auto_once_across_restart(self):
  self.sync();self.assertEqual(self.d.execute('select state from jobs').fetchone()[0],'partial_auto')
  e=self.d.execute('select * from estimates').fetchone();self.assertEqual(e['method'],'elapsed_ratio');self.assertEqual(e['grams'],12)
  c=Cloud();plan=w.preview(self.d,'90001',c);w.submit(self.d,plan,c,require_auto=True);self.d.close();self.d=o.connect(self.t.name+'/db');self.sync()
  with self.assertRaises(w.ReconciliationRequired):w.preview(self.d,'90001',c)
  self.assertEqual(c.calls,1)
 def test_old_job_waits_for_review(self):
  with self.d:o.put(self.d,'time_auto_since',self.start+1)
  self.sync();self.assertEqual(self.d.execute('select state from jobs').fetchone()[0],'partial_review')
 def test_pause_hint_blocks(self):
  self.task['pauseType']=1;self.sync();self.assertEqual(self.d.execute('select state from jobs').fetchone()[0],'failed')
 def test_unavailable_gcode_does_not_block_time_fallback(self):
  with self.d:self.d.execute('insert into gcode_profiles values(?,?,?,?,?,?,?,?)',('90001','abc','[1,2]',24,1.75,1.24,'user_confirmed',o.now()))
  self.sync();self.assertEqual(self.d.execute('select method from estimates').fetchone()[0],'elapsed_ratio')
 def test_existing_task_not_auto_without_new_cutoff(self):
  with self.d:self.d.execute("delete from meta where key='time_auto_since'")
  self.sync();self.assertEqual(self.d.execute('select state from jobs').fetchone()[0],'partial_review')

if __name__=='__main__':unittest.main()
