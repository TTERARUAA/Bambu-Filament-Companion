"""Receive printer status locally through the existing Bambu Studio network plugin."""
import json,os,subprocess,threading,time
from pathlib import Path
import observer as o

class ProgressTracker:
 def __init__(self,db,device):self.db=db;self.device=str(device);self.task='';self.state='';self.layer=None;self.total=None;self.percent=None;self.layer_at=None;self.percent_at=None
 def handle(self,packet,at=None):
  if not isinstance(packet,dict) or not isinstance(packet.get('print'),dict):return False
  p=packet['print'];now=time.time() if at is None else float(at)
  if 'task_id' in p:
   task=str(p['task_id'])
   if not task.isdigit() or int(task)<=0:self.task='';return False
   if task!=self.task:self.task=task;self.layer=self.total=self.percent=None;self.layer_at=self.percent_at=None
  if 'gcode_state' in p:
   state=str(p['gcode_state']).upper()
   if state in ('IDLE','FINISH','FAILED'):self.task='';self.state=state;return False
   self.state=state
   if state!='RUNNING' and self.task:
    with self.db:
     self.db.execute('UPDATE progress_samples SET state=? WHERE task_id=? AND device_id=? AND observed_at<=?',(state,self.task,self.device,now))
  if not self.task or self.state!='RUNNING':return False
  relevant=False
  for source,target in (('layer_num','layer'),('total_layer_num','total'),('mc_percent','percent')):
   if source in p:
    try:
     v=int(p[source]);setattr(self,target,v);relevant |= source in ('layer_num','mc_percent')
     if source=='layer_num':self.layer_at=now
     if source=='mc_percent':self.percent_at=now
    except (ValueError,TypeError,OverflowError):return False
  if not relevant:return False
  if self.layer is not None and self.layer<0:return False
  if self.total is not None and (self.total<=0 or (self.layer is not None and self.layer>self.total)):return False
  if self.percent is not None and not 0<=self.percent<=100:return False
  baseline=int(o.meta(self.db,'baseline','0') or 0);initialized=float(o.meta(self.db,'initialized_at','0') or 0)
  if int(self.task)<=baseline or now<initialized:return False
  with self.db:
   self.db.execute('''INSERT INTO progress_samples(task_id,device_id,observed_at,layer,total_layers,percent,state) VALUES (?,?,?,?,?,?,?)
   ON CONFLICT(task_id) DO UPDATE SET observed_at=excluded.observed_at,layer=excluded.layer,total_layers=excluded.total_layers,percent=excluded.percent,state=excluded.state
   WHERE progress_samples.device_id=excluded.device_id AND excluded.observed_at>=progress_samples.observed_at''',
   (self.task,self.device,now,self.layer if self.layer_at is not None and 0<=now-self.layer_at<=120 else None,self.total,self.percent if self.percent_at is not None and 0<=now-self.percent_at<=120 else None,self.state))
  return True

def run(stop_event):
 exe=o.BASE/'telemetry_listener.exe'
 while not stop_event.is_set():
  db=None;proc=None
  try:
   db=o.connect();selected=o.meta(db,'selected_device_id');devices=[selected] if selected else [r[0] for r in db.execute("SELECT DISTINCT device_id FROM jobs WHERE device_id!=''")]
   if len(devices)!=1 or not exe.exists():raise RuntimeError('Прогресс принтера пока недоступен')
   device=devices[0];tracker=ProgressTracker(db,device)
   with db:o.put(db,'telemetry_status','connecting')
   proc=subprocess.Popen([str(exe),device,str(os.getpid())],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=o.NO_WINDOW)
   reported=False
   for raw in proc.stdout:
    if stop_event.is_set():break
    selected=o.meta(db,'selected_device_id')
    if selected and selected!=device:break
    try:
     packet=json.loads(raw)
     if isinstance(packet,dict) and isinstance(packet.get('print'),dict) and not reported:
      with db:o.put(db,'telemetry_status','connected');o.event(db,'INFO','Канал прогресса принтера подключён')
      reported=True
     tracker.handle(packet)
    except (ValueError,TypeError,OverflowError):continue
  except Exception as e:
   if db:
    try:
     with db:o.put(db,'telemetry_status','error');o.event(db,'WARN','Наблюдение прогресса недоступно')
    except Exception:pass
  finally:
   if proc and proc.poll() is None:proc.terminate()
   if db:
    if not stop_event.is_set():
     try:
      with db:o.put(db,'telemetry_status','error');o.event(db,'WARN','Канал прогресса отключён; повторное подключение через минуту')
     except Exception:pass
    db.close()
  stop_event.wait(60)
