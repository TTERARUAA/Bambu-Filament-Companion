"""Explicit independent Bambu Cloud transport; never falls back to Studio."""
from account_client import AccountClient,AccountError
from independent_session import IndependentSession

class DirectCloud:
 def __init__(self,path,client=None):
  self.client=client or AccountClient();self.session=IndependentSession(path,self.client)
 def fetch(self,kind,*args):
  token=self.session.token()
  if kind=='spools':return self.client.spools(token)
  if kind=='tasks':return self.client.tasks(token,*args)
  raise ValueError('Неподдерживаемый запрос')
 def read(self,sid):
  matches=[s for s in self.fetch('spools')['hits'] if str(s.get('id'))==str(sid)]
  if len(matches)!=1:raise AccountError('Катушка отсутствует или неоднозначна')
  return matches[0]
 def write(self,spool,weight):self.client.update_weight(self.session.token(),spool,weight)
