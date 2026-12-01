import tempfile,unittest
from pathlib import Path
import observer as o,telemetry
class Telemetry(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.d=o.connect(Path(self.t.name)/'db');self.addCleanup(self.d.close)
  with self.d:o.put(self.d,'baseline',100);o.put(self.d,'initialized_at',10)
  self.x=telemetry.ProgressTracker(self.d,'DEVICE')
 def test_valid_report_persisted(self):
  self.assertTrue(self.x.handle({'print':{'task_id':'101','gcode_state':'RUNNING','layer_num':5,'total_layer_num':20,'mc_percent':25}},100))
  r=self.d.execute('select * from progress_samples').fetchone();self.assertEqual((r['task_id'],r['layer'],r['total_layers'],r['percent']),('101',5,20,25))
 def test_old_task_not_recorded(self):
  self.assertFalse(self.x.handle({'print':{'task_id':'99','gcode_state':'RUNNING','layer_num':2,'total_layer_num':20}},100))
 def test_offline_and_unrelated_reports_do_not_make_stale_fresh(self):
  self.x.handle({'print':{'task_id':'101','gcode_state':'RUNNING','layer_num':5,'total_layer_num':20}},100)
  self.x.handle({'print':{'wifi_signal':'-50'}},200)
  self.assertEqual(self.d.execute('select observed_at from progress_samples').fetchone()[0],100)
 def test_percent_update_does_not_refresh_old_layer(self):
  self.x.handle({'print':{'task_id':'101','gcode_state':'RUNNING','layer_num':5,'total_layer_num':20,'mc_percent':25}},100)
  self.x.handle({'print':{'mc_percent':40}},250)
  r=self.d.execute('select layer,percent from progress_samples').fetchone();self.assertEqual((r['layer'],r['percent']),(None,40))
 def test_paused_or_preparing_not_recorded(self):
  self.assertFalse(self.x.handle({'print':{'task_id':'101','gcode_state':'PAUSE','layer_num':3}},100))
  self.assertFalse(self.x.handle({'print':{'gcode_state':'PREPARE','layer_num':4}},101))
 def test_pause_invalidates_previous_sample_until_fresh_running_progress(self):
  self.x.handle({'print':{'task_id':'101','gcode_state':'RUNNING','layer_num':3,'total_layer_num':20}},100)
  self.x.handle({'print':{'gcode_state':'PAUSE'}},101)
  self.assertEqual(self.d.execute('select state from progress_samples').fetchone()[0],'PAUSE')
  self.x.handle({'print':{'gcode_state':'RUNNING','layer_num':4}},102)
  self.assertEqual(self.d.execute('select state from progress_samples').fetchone()[0],'RUNNING')
 def test_failed_resets_cached_identity_and_preserves_last_valid(self):
  self.x.handle({'print':{'task_id':'101','gcode_state':'RUNNING','layer_num':3,'total_layer_num':20}},100)
  self.x.handle({'print':{'gcode_state':'FAILED','layer_num':0}},101)
  self.assertFalse(self.x.handle({'print':{'gcode_state':'RUNNING','layer_num':1}},102))
  self.assertEqual(self.d.execute('select layer from progress_samples').fetchone()[0],3)
 def test_conflicting_device_never_overwrites(self):
  self.x.handle({'print':{'task_id':'101','gcode_state':'RUNNING','layer_num':3,'total_layer_num':20}},100)
  y=telemetry.ProgressTracker(self.d,'OTHER');y.handle({'print':{'task_id':'101','gcode_state':'RUNNING','layer_num':4,'total_layer_num':20}},101)
  self.assertEqual(self.d.execute('select device_id from progress_samples').fetchone()[0],'DEVICE')
if __name__=='__main__':unittest.main()
