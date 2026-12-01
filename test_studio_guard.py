import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import observer as o,writer as w,studio_guard as g
from test_companion_task_snapshot import TASK,A,DEV

class StudioGuard(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.d=o.connect(Path(self.tmp.name)/'db');self.addCleanup(self.d.close)
  self.start=o.companion.parse_cloud_time(TASK['startTime']);o.process(self.d,[A],[dict(TASK,id=89999,status=2)],self.start-200)
  with self.d:o.put(self.d,'studio_guard_enabled','1');o.put(self.d,'studio_guard_digest','before');o.put(self.d,'studio_guard_state','clean')
 def test_parse_and_no_tokens_in_digest(self):
  p=Path(self.tmp.name)/'conf';p.write_text('{"filament_mgr_recent_spools":"1001\\n1002"}',encoding='utf8');a=g.recent_digest(p);self.assertEqual(len(a),64);self.assertNotIn('1001',a)
  p.write_text('{"filament_mgr_recent_spools":"invalid"}',encoding='utf8');self.assertIsNone(g.recent_digest(p))
 def test_change_blocks_automatic_binding(self):
  with patch.object(g,'recent_digest',return_value='before'):o.select_spool(self.d,'1001',self.start-30)
  with patch.object(g,'recent_digest',return_value='after'):o.process(self.d,[A],[dict(TASK,status=2)],self.start+5)
  row=self.d.execute('select spool_id,state from jobs').fetchone();self.assertEqual(tuple(row),(None,'review'));self.assertEqual(o.meta(self.d,'studio_guard_state'),'changed')
 def test_manual_selection_acknowledges_current_list(self):
  with patch.object(g,'recent_digest',return_value='after'):o.select_spool(self.d,'1001',self.start-5)
  self.assertEqual(o.meta(self.d,'studio_guard_state'),'clean');self.assertEqual(o.meta(self.d,'studio_guard_digest'),'after')
 def test_race_before_auto_write_is_blocked(self):
  with patch.object(g,'recent_digest',return_value='before'):
   o.select_spool(self.d,'1001',self.start-30);o.process(self.d,[A],[dict(TASK,status=2)],self.start+5)
  with self.d:o.put(self.d,'auto_enabled','1');o.put(self.d,'first_verified','1')
  class Cloud:
   calls=0
   def read(self,s):return {'id':s,'netWeight':500}
   def write(self,*a):self.calls+=1
  c=Cloud();plan=w.preview(self.d,'90001',c)
  with patch.object(g,'recent_digest',return_value='after'):
   with self.assertRaises(w.ReconciliationRequired):w.submit(self.d,plan,c,require_auto=True)
  self.assertEqual(c.calls,0)
 def test_missing_file_blocks_auto(self):
  with patch.object(g,'recent_digest',return_value=None):self.assertFalse(g.is_current(self.d,o.meta))
 def test_changed_local_signal_does_not_restore_stale_cloud_binding(self):
  a=dict(A,inPrinter=True,devId=DEV,slotId='255')
  with self.d:o.put(self.d,'ext_sync_enabled','1')
  with patch.object(g,'recent_digest',return_value='before'):o.process(self.d,[a],[],self.start-30)
  with patch.object(g,'recent_digest',return_value='after'):o.process(self.d,[a],[dict(TASK,status=2)],self.start+5)
  self.assertEqual(o.meta(self.d,'ext_status'),'ambiguous')
  self.assertEqual(self.d.execute('select spool_id from selections order by seq desc limit 1').fetchone()[0],'')
  self.assertEqual(self.d.execute('select state from jobs').fetchone()[0],'review')

if __name__=='__main__':unittest.main()
