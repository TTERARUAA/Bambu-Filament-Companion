"""Read-only warning signal; Studio's recent list is not a slot binding."""
import hashlib,json,os,re
from pathlib import Path

def recent_digest(path=None):
 try:
  path=Path(path) if path else Path(os.environ['APPDATA'])/'BambuStudio'/'BambuStudio.conf'
  if path.stat().st_size>10_000_000:return None
  text=path.read_text(encoding='utf-8-sig')
  found=re.findall(r'"filament_mgr_recent_spools"\s*:\s*("(?:\\.|[^"\\])*")',text)
  if len(found)!=1:return None
  value=json.loads(found[0]);ids=value.splitlines()
  if not ids or len(ids)>20 or any(not x.isdigit() for x in ids):return None
  return hashlib.sha256(('\n'.join(ids)).encode('ascii')).hexdigest()
 except (OSError,ValueError,KeyError,UnicodeError):return None

def is_current(db,meta,path=None):
 if meta(db,'studio_guard_enabled')!='1':return True
 digest=recent_digest(path);return bool(digest and digest==meta(db,'studio_guard_digest') and meta(db,'studio_guard_state')=='clean')
