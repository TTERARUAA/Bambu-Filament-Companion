"""Per-user Windows DPAPI storage for experimental cloud sessions."""
import ctypes, json, os, tempfile
from ctypes import wintypes
from pathlib import Path

class Blob(ctypes.Structure):
 _fields_=[('size',wintypes.DWORD),('data',ctypes.POINTER(ctypes.c_ubyte))]

def transform(data,protect):
 if os.name!='nt':raise OSError('Windows DPAPI недоступен')
 raw=bytes(data); buf=(ctypes.c_ubyte*len(raw)).from_buffer_copy(raw);src=Blob(len(raw),buf);dst=Blob()
 crypt=ctypes.windll.crypt32;kernel=ctypes.windll.kernel32
 kernel.LocalFree.argtypes=[ctypes.c_void_p];kernel.LocalFree.restype=ctypes.c_void_p
 if protect:ok=crypt.CryptProtectData(ctypes.byref(src),None,None,None,None,1,ctypes.byref(dst))
 else:ok=crypt.CryptUnprotectData(ctypes.byref(src),None,None,None,None,1,ctypes.byref(dst))
 if not ok:raise OSError('Не удалось обработать защищённую сессию')
 try:return ctypes.string_at(dst.data,dst.size)
 finally:kernel.LocalFree(dst.data)

def save(path,token,expires_at=None):
 if not isinstance(token,str) or not token:raise ValueError('Пустой токен')
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 ciphertext=transform(json.dumps({'token':token,'expires_at':expires_at}).encode(),True)
 fd,tmp=tempfile.mkstemp(prefix='.session-',dir=path.parent)
 try:
  with os.fdopen(fd,'wb') as f:f.write(ciphertext);f.flush();os.fsync(f.fileno())
  os.replace(tmp,path)
 finally:
  if os.path.exists(tmp):os.unlink(tmp)

def load(path):
 raw=Path(path).read_bytes()
 if len(raw)>1024*1024:raise ValueError('Повреждённая сессия')
 value=json.loads(transform(raw,False))
 if not isinstance(value,dict) or not isinstance(value.get('token'),str) or not value['token']:raise ValueError('Повреждённая сессия')
 return value
