import tempfile,unittest,math
from pathlib import Path
import gcode_map as g,observer as o
from test_companion_task_snapshot import TASK,A,DEV
HEADER='; filament_diameter = 1.75\n; filament_density = 1.24\n'
FACTOR=math.pi*(1.75/2)**2*1.24/1000

class GcodeMapTests(unittest.TestCase):
 def test_absolute_relative_reset_and_retract(self):
  text=HEADER+'M82\nG92 E0\n; CHANGE_LAYER\nG1 E10\nG1 E8\nG1 E10\nG92 E0\nM83\n; CHANGE_LAYER\nG1 E4\nG1 E-1\nG1 E1\nG1 E2\n'
  m=g.analyse(text);self.assertEqual(len(m['layers']),2);self.assertAlmostEqual(m['layers'][0],10*FACTOR);self.assertAlmostEqual(m['total'],16*FACTOR)
 def test_preparation_and_unequal_layers(self):
  m=g.analyse(HEADER+'M83\nG1 E3\n; CHANGE_LAYER\nG1 E10\n; CHANGE_LAYER\nG1 E1\n; CHANGE_LAYER\nG1 E7\n')
  self.assertAlmostEqual(m['layers'][0],13*FACTOR);self.assertAlmostEqual(m['layers'][1],14*FACTOR);self.assertAlmostEqual(m['total'],21*FACTOR)
 def test_no_density_rejected(self):
  with self.assertRaises(g.UnsupportedGcode):g.analyse('; CHANGE_LAYER\nG1 E4')
 def test_unsupported_firmware_retract_rejected(self):
  with self.assertRaises(g.UnsupportedGcode):g.analyse(HEADER+'G10\n; CHANGE_LAYER\nG1 E4')
 def test_conditional_code_rejected(self):
  with self.assertRaises(g.UnsupportedGcode):g.analyse(HEADER+'M622 J1\n; CHANGE_LAYER\nG1 E4\nM623')
 def test_multitool_rejected(self):
  with self.assertRaises(g.UnsupportedGcode):g.analyse(HEADER+'T1\n; CHANGE_LAYER\nG1 E4')
 def test_unknown_extrusion_command_rejected(self):
  with self.assertRaises(g.UnsupportedGcode):g.analyse(HEADER+'; CHANGE_LAYER\nM999 E10\nG1 E4')
 def test_model_only_excludes_uncertain_preparation(self):
  text=HEADER+'M622 J1\nM83\nG1 E20\nM623\nM83\n; CHANGE_LAYER\nG1 E3\nM622 J1\nG90\nM83\nM623\n; CHANGE_LAYER\nG1 E2\n'
  result=g.analyse(text,model_only=True);self.assertTrue(result['model_only']);self.assertAlmostEqual(result['total'],5*FACTOR)
 def test_conditional_extrusion_inside_layer_is_rejected(self):
  with self.assertRaises(g.UnsupportedGcode):g.analyse(HEADER+'M83\n; CHANGE_LAYER\nM622 J1\nG1 E2\nM623\n',model_only=True)
 def test_conditional_mode_change_inside_layer_is_rejected(self):
  with self.assertRaises(g.UnsupportedGcode):g.analyse(HEADER+'M83\n; CHANGE_LAYER\nM622 J1\nM82\nM623\nG1 E2',model_only=True)
 def test_model_only_requires_relative_mode(self):
  with self.assertRaises(g.UnsupportedGcode):g.analyse(HEADER+'M82\n; CHANGE_LAYER\nG1 E2',model_only=True)
 def test_unknown_file_does_not_attach_without_confirmation(self):
  with tempfile.TemporaryDirectory() as t:
   d=o.connect(Path(t)/'db')
   with self.assertRaises(ValueError):o.attach_gcode(d,'1','unused',False)
   d.close()
 def test_file_must_belong_to_active_job(self):
  with tempfile.TemporaryDirectory() as t:
   d=o.connect(Path(t)/'db')
   with self.assertRaises(ValueError):o.attach_gcode(d,'1','unused',True)
   d.close()

class MapIntegration(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.db=o.connect(Path(self.tmp.name)/'db');self.addCleanup(lambda:self.db.close())
  self.start=o.companion.parse_cloud_time(TASK['startTime']);self.end=self.start+1200
  o.process(self.db,[A],[dict(TASK,id=90000,status=2)],self.start-100);o.select_spool(self.db,'1001',self.start-10)
  with self.db:o.put(self.db,'partial_mode','auto');o.put(self.db,'partial_auto_since',self.start-20)
  o.process(self.db,[A],[TASK],self.start+1)
  self.file=Path(self.tmp.name)/'test.gcode';self.file.write_text(HEADER+'M83\n'+''.join('; CHANGE_LAYER\nG1 E800\n' for _ in range(10)),encoding='utf8')
  with self.db:self.db.execute('insert into progress_samples values(?,?,?,?,?,?,?)',('90001',DEV,self.end-10,5,10,50,'RUNNING'))
 def test_confirmed_map_is_saved_and_only_manual(self):
  o.attach_gcode(self.db,'90001',self.file,True)
  o.process(self.db,[A],[dict(TASK,status=3,endTime='2026-10-24T08:20:00Z')],self.end+1)
  job=self.db.execute('select state from jobs').fetchone();est=self.db.execute('select * from estimates').fetchone()
  self.assertEqual(job[0],'partial_review');self.assertEqual(est['method'],'gcode_layers');self.assertAlmostEqual(est['grams'],3200*FACTOR)
  self.db.close();self.db=o.connect(Path(self.tmp.name)/'db');self.assertEqual(self.db.execute('select count(*) from gcode_profiles').fetchone()[0],1)
 def test_different_layer_count_falls_back_to_ratio(self):
  o.attach_gcode(self.db,'90001',self.file,True)
  with self.db:self.db.execute('update progress_samples set total_layers=20')
  o.process(self.db,[A],[dict(TASK,status=3,endTime='2026-10-24T08:20:00Z')],self.end+1)
  self.assertNotEqual(self.db.execute('select method from estimates').fetchone()[0],'gcode_layers')
  self.assertEqual(self.db.execute('select state from jobs').fetchone()[0],'partial_review')
 def test_wrong_weight_file_rejected(self):
  self.file.write_text(HEADER+'M83\n; CHANGE_LAYER\nG1 E1\n')
  with self.assertRaises(ValueError):o.attach_gcode(self.db,'90001',self.file,True)

if __name__=='__main__':unittest.main()
