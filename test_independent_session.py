import tempfile,unittest,os
from pathlib import Path
from independent_session import IndependentSession,SessionExpired

@unittest.skipUnless(os.name=='nt','Windows DPAPI required')
class Tests(unittest.TestCase):
 def test_restart_expiry_and_logout(self):
  class Client:
   def get(self,path,token):return {'uid':1}
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'session';s=IndependentSession(p,Client(),lambda:100)
   s.establish('synthetic',60);self.assertEqual(IndependentSession(p,Client(),lambda:159).token(),'synthetic')
   with self.assertRaises(SessionExpired):IndependentSession(p,Client(),lambda:160).token()
   s.logout();self.assertFalse(p.exists())
 def test_invalid_profile_not_saved(self):
  class Client:
   def get(self,*args):return {}
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'session';s=IndependentSession(p,Client())
   with self.assertRaises(ValueError):s.establish('synthetic',60)
   self.assertFalse(p.exists())
