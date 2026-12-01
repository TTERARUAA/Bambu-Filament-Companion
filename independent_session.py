"""Independent-account session state; no Studio credentials or fallback."""
import time
from pathlib import Path
import secure_session

class SessionExpired(Exception):pass

class IndependentSession:
 def __init__(self,path,client,clock=time.time):
  self.path=Path(path);self.client=client;self.clock=clock
 def establish(self,token,expires_in=None):
  if expires_in is not None:
   if isinstance(expires_in,bool) or not isinstance(expires_in,(int,float)) or not 0<expires_in<=31536000:raise ValueError('Некорректный срок сессии')
   expires_at=self.clock()+expires_in
  else:expires_at=None
  # Verify that this token belongs to a usable Bambu account before saving.
  profile=self.client.get('/v1/user-service/my/profile',token)
  if not isinstance(profile,dict) or not profile.get('uid'):raise ValueError('Профиль аккаунта не подтверждён')
  secure_session.save(self.path,token,expires_at)
  return profile
 def token(self):
  data=secure_session.load(self.path);expiry=data.get('expires_at')
  if expiry is not None and (isinstance(expiry,bool) or not isinstance(expiry,(int,float)) or self.clock()>=expiry):raise SessionExpired('Требуется повторный вход')
  return data['token']
 def logout(self):
  try:self.path.unlink()
  except FileNotFoundError:pass
