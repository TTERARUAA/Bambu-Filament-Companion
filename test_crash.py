import os,sys,subprocess,tempfile,unittest
from pathlib import Path
import observer as o
class CrashTest(unittest.TestCase):
 def test_real_abrupt_exit_keeps_uncertain_and_blocks_replay(self):
  with tempfile.TemporaryDirectory() as td:
   path=Path(td)/'journal.sqlite'; d=o.connect(path)
   d.execute("insert into jobs values(?,?,?,?,?,?,?,?,?,?)",('1','D',1,'synthetic',2,'2',20.,'proposed','',o.now()));d.commit();d.close()
   code='''import os,sys; import observer as o,writer as w
class Cloud:
 def read(self,s):return {'id':'2','netWeight':500,'filamentName':'PLA'}
 def write(self,s,n):os._exit(91)
d=o.connect(sys.argv[1]);p=w.preview(d,'1',Cloud());w.submit(d,p,Cloud())'''
   env=os.environ.copy();env['PYTHONPATH']=str(Path(__file__).parent)
   result=subprocess.run([sys.executable,'-c',code,str(path)],env=env,capture_output=True)
   self.assertEqual(result.returncode,91,result.stderr.decode(errors='replace'))
   d=o.connect(path)
   try:
    self.assertEqual(d.execute('pragma integrity_check').fetchone()[0],'ok')
    self.assertEqual(d.execute('select state from writes').fetchone()[0],'uncertain')
    self.assertEqual(d.execute('select state from jobs').fetchone()[0],'uncertain')
   finally:d.close()
if __name__=='__main__':unittest.main()
