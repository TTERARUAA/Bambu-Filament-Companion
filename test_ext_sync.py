import copy,tempfile,unittest
from pathlib import Path
import observer as o
import writer as w
from test_companion_task_snapshot import TASK,A,B,DEV

class ExtSync(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.d=o.connect(Path(self.tmp.name)/'db');self.addCleanup(self.d.close)
  self.start=o.companion.parse_cloud_time(TASK['startTime']);self.a=dict(A,inPrinter=True,devId=DEV,slotId='255');self.b=dict(B,inPrinter=False,devId='',slotId='')
  o.process(self.d,[self.a,self.b],[dict(TASK,id=89999,status=2)],self.start-300)
  with self.d:o.put(self.d,'ext_sync_enabled','1')
 def sync(self,spools,tasks=(),at=None):o.process(self.d,spools,list(tasks),self.start-30 if at is None else at)
 def latest(self):
  r=self.d.execute('select spool_id from selections order by seq desc limit 1').fetchone();return r[0] if r else None
 def test_selects_exact_cloud_id_and_changes(self):
  self.sync([self.a,self.b]);self.assertEqual(self.latest(),'1001');self.assertEqual(o.meta(self.d,'ext_status'),'confirmed')
  a=dict(self.a,inPrinter=False,devId='',slotId='');b=dict(self.b,inPrinter=True,devId=DEV,slotId='255');self.sync([a,b],at=self.start-5);self.assertEqual(self.latest(),'1002')
 def test_unbound_and_ambiguous_clear_previous(self):
  self.sync([self.a,self.b]);self.sync([dict(self.a,inPrinter=False,devId='',slotId=''),self.b]);self.assertEqual(self.latest(),'');self.assertEqual(o.meta(self.d,'ext_status'),'unbound')
  self.sync([self.a,dict(self.b,inPrinter=True,devId=DEV,slotId='255')]);self.assertEqual(self.latest(),'');self.assertEqual(o.meta(self.d,'ext_status'),'ambiguous')
 def test_missing_device_does_not_guess(self):
  self.sync([dict(self.a,devId=''),self.b]);self.assertEqual(o.meta(self.d,'ext_status'),'ambiguous');self.assertEqual(self.latest(),'')
 def test_swap_immediately_before_start_is_not_backdated(self):
  self.sync([self.a,self.b]);a=dict(self.a,inPrinter=False,devId='',slotId='');b=dict(self.b,inPrinter=True,devId=DEV,slotId='255')
  self.sync([a,b],[TASK],self.start+5);r=self.d.execute('select spool_id from jobs').fetchone();self.assertIsNone(r[0])
 def test_stable_observation_pins_then_swap_blocks_finished(self):
  self.sync([self.a,self.b]);self.sync([self.a,self.b],[TASK],self.start+5)
  self.assertEqual(self.d.execute('select spool_id from jobs').fetchone()[0],'1001')
  a=dict(self.a,inPrinter=False,devId='',slotId='');b=dict(self.b,inPrinter=True,devId=DEV,slotId='255')
  self.sync([a,b],[dict(TASK,status=2)],self.start+200);r=self.d.execute('select spool_id,state from jobs').fetchone();self.assertEqual(tuple(r),('1001','review'))
 def test_stale_prior_observation_cannot_bind(self):
  self.sync([self.a,self.b],at=self.start-181);self.sync([self.a,self.b],[TASK],self.start+5);self.assertIsNone(self.d.execute('select spool_id from jobs').fetchone()[0])
 def test_multiple_devices_no_guess(self):
  other=dict(TASK,id=90002,deviceId='OTHER');self.sync([self.a,self.b],[TASK,other],self.start+5);self.assertEqual(o.meta(self.d,'ext_status'),'ambiguous')
 def test_manual_fallback_when_cloud_has_no_binding(self):
  self.sync([dict(self.a,inPrinter=False,devId='',slotId=''),self.b]);o.select_spool(self.d,'1002',self.start-10)
  self.sync([dict(self.a,inPrinter=False,devId='',slotId=''),self.b],[TASK],self.start+5)
  self.assertEqual(o.meta(self.d,'ext_status'),'manual');self.assertEqual(self.d.execute('select spool_id from jobs').fetchone()[0],'1002')
 def test_manual_choice_is_not_overwritten_by_stale_cloud(self):
  self.sync([self.a,self.b]);o.select_spool(self.d,'1002',self.start-10)
  self.sync([self.a,self.b],at=self.start-5)
  self.assertEqual(self.latest(),'1002');self.assertEqual(o.meta(self.d,'ext_status'),'manual')
 def test_disabled_auto_rejects_conflicting_confirmed_cloud_spool(self):
  with self.d:o.put(self.d,'ext_sync_enabled','0')
  o.select_spool(self.d,'1002',self.start-10)
  self.sync([self.a,self.b],at=self.start-5)
  self.assertEqual(self.latest(),'');self.assertEqual(o.meta(self.d,'ext_status'),'conflict')
 def test_disabled_auto_keeps_manual_spool_when_cloud_has_no_binding(self):
  with self.d:o.put(self.d,'ext_sync_enabled','0')
  o.select_spool(self.d,'1002',self.start-10)
  self.sync([dict(self.a,inPrinter=False,devId='',slotId=''),self.b],at=self.start-5)
  self.assertEqual(self.latest(),'1002')
 def test_disabled_auto_accepts_explicit_matching_manual_choice(self):
  with self.d:o.put(self.d,'ext_sync_enabled','0')
  o.select_spool(self.d,'1002',self.start-10);self.sync([self.a,self.b],at=self.start-5)
  o.select_spool(self.d,'1001',self.start-4);self.sync([self.a,self.b],at=self.start-3)
  self.assertEqual(self.latest(),'1001');self.assertEqual(o.meta(self.d,'ext_status'),'manual')
 def test_cloud_takes_over_after_manual_choice_is_confirmed(self):
  self.sync([self.a,self.b]);o.select_spool(self.d,'1002',self.start-10)
  a=dict(self.a,inPrinter=False,devId='',slotId='');b=dict(self.b,inPrinter=True,devId=DEV,slotId='255')
  self.sync([a,b],at=self.start-5)
  self.assertEqual(self.latest(),'1002');self.assertEqual(o.meta(self.d,'ext_status'),'confirmed')
 def test_offline_marks_unconfirmed_then_recovers(self):
  self.sync([self.a,self.b])
  with self.assertRaises(TimeoutError):o.poll(self.d,lambda *a:(_ for _ in ()).throw(TimeoutError('offline')))
  self.assertEqual(o.meta(self.d,'ext_status'),'offline')
  self.sync([self.a,self.b],at=self.start+10);self.assertEqual(o.meta(self.d,'ext_status'),'confirmed')
 def test_offline_during_job_invalidates_automatic_booking(self):
  self.sync([self.a,self.b]);self.sync([self.a,self.b],[TASK],self.start+5)
  with self.assertRaises(TimeoutError):o.poll(self.d,lambda *a:(_ for _ in ()).throw(TimeoutError('offline')))
  self.sync([self.a,self.b],[dict(TASK,status=2)],self.start+300)
  self.assertEqual(tuple(self.d.execute('select spool_id,state from jobs').fetchone()),('1001','review'))
 def test_incomplete_cloud_library_marks_offline(self):
  def fetch(kind,*args):return {'hits':[self.a],'total':2} if kind=='spools' else {'hits':[]}
  with self.assertRaises(ValueError):o.poll(self.d,fetch)
  self.assertEqual(o.meta(self.d,'ext_status'),'offline')
 def test_fast_swap_back_keeps_previous_job_on_review(self):
  self.sync([self.a,self.b]);self.sync([self.a,self.b],[TASK],self.start+5)
  a=dict(self.a,inPrinter=False,devId='',slotId='');b=dict(self.b,inPrinter=True,devId=DEV,slotId='255')
  self.sync([a,b],[TASK],self.start+10);self.sync([self.a,self.b],[dict(TASK,status=2)],self.start+20)
  self.assertEqual(tuple(self.d.execute('select spool_id,state from jobs').fetchone()),('1001','review'))
 def test_cloud_binding_changed_before_write_is_blocked(self):
  self.sync([self.a,self.b]);self.sync([self.a,self.b],[dict(TASK,status=2)],self.start+5)
  with self.d:o.put(self.d,'auto_enabled','1');o.put(self.d,'first_verified','1')
  class Cloud:
   def __init__(self):self.calls=0;self.bound=True
   def read(self,s):return {'id':s,'netWeight':500,'inPrinter':self.bound,'devId':DEV,'slotId':'255'}
   def write(self,*args):self.calls+=1
  c=Cloud();p=w.preview(self.d,'90001',c);c.bound=False
  with self.assertRaises(w.ReconciliationRequired):w.submit(self.d,p,c,require_auto=True)
  self.assertEqual(c.calls,0)
 def test_selected_device_ignores_other_history(self):
  with self.d:o.put(self.d,'selected_device_id',DEV)
  other=dict(TASK,id=90002,deviceId='OTHER');self.sync([self.a,self.b],[TASK,other],self.start+5)
  self.assertEqual(o.meta(self.d,'ext_status'),'confirmed');self.assertIsNone(self.d.execute("select spool_id from jobs where id='90002'").fetchone()[0])
 def test_cannot_change_device_during_print(self):
  self.sync([self.a,self.b]);self.sync([self.a,self.b],[TASK],self.start+5)
  with self.assertRaises(ValueError):o.choose_device(self.d,DEV)
if __name__=='__main__':unittest.main()
