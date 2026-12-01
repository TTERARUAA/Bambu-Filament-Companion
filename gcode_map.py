"""Build a conservative single-extruder mass map from a user-confirmed slice.

The map is planned extrusion, not a measurement. Unknown extrusion commands,
firmware retraction, volumetric E and multi-tool files are rejected.
"""
import hashlib,math,re,zipfile
from pathlib import Path

class UnsupportedGcode(ValueError):pass

def load(path):
 p=Path(path)
 if p.stat().st_size>64*1024*1024:raise UnsupportedGcode('Файл слишком большой')
 data=p.read_bytes()
 if zipfile.is_zipfile(p):
  with zipfile.ZipFile(p) as z:
   entries=[i for i in z.infolist() if re.fullmatch(r'Metadata/plate_\d+\.gcode',i.filename,re.I)]
   if len(entries)!=1 or entries[0].file_size>64*1024*1024:raise UnsupportedGcode('Нужен архив с одной пластиной')
   data=z.read(entries[0])
 try:text=data.decode('utf-8-sig')
 except UnicodeDecodeError as e:raise UnsupportedGcode('Неверная кодировка G-code') from e
 return text,hashlib.sha256(data).hexdigest()

def analyse(text, model_only=False):
 def meta(name):
  matches=re.findall(r'^;\s*'+name+r'\s*=\s*([^\r\n;]+)',text,re.M|re.I)
  if not matches:return None
  try:
   if ',' in matches[-1] or ';' in matches[-1]:return None
   x=float(matches[-1].strip());return x if math.isfinite(x) and x>0 else None
  except ValueError:return None
 diameter=meta('filament_diameter');density=meta('filament_density')
 if not diameter or not density or not 1<=diameter<=4 or not .1<=density<=4:raise UnsupportedGcode('Нет однозначного диаметра и плотности')
 factor=math.pi*(diameter/2)**2*density/1000
 absolute=True;position=0.;debt=0.;used=0.;layer=-1;bounds=[];moves=0;conditional=[];mode_seen=False;ended_tool=False
 for raw in text.splitlines():
  comment=raw.strip().upper()
  if re.match(r'^;\s*(CHANGE_LAYER|LAYER_CHANGE)\s*$',comment):
   if conditional or ended_tool:raise UnsupportedGcode('Неоднозначная смена слоя')
   if model_only and layer<0 and (not mode_seen or absolute):raise UnsupportedGcode('Для анализа без подготовки нужен подтверждённый относительный режим E')
   if layer>=0:bounds.append(used*factor)
   layer+=1;continue
  cmd=raw.split(';',1)[0].strip().upper()
  if not cmd:continue
  cmd=re.sub(r'\*\d+\s*$','',cmd);cmd=re.sub(r'^N\d+\s+','',cmd)
  m=re.match(r'^([GMT]\d+(?:\.\d+)?)(?:\s|$)',cmd)
  if not m:
   if re.search(r'(?<![A-Z])E\s*[-+\d.]',cmd):raise UnsupportedGcode('Неизвестная команда экструзии')
   continue
  op=m.group(1);args=cmd[m.end():]
  if model_only and layer<0:
   if op=='M83':absolute=False;mode_seen=True
   elif op in ('M82','G90','G91'):absolute=True;mode_seen=False
   continue
  if model_only and op=='M622':
   current=conditional[-1][1] if conditional else absolute
   conditional.append([current,current]);continue
  if model_only and op=='M623':
   if not conditional:raise UnsupportedGcode('Некорректные условные блоки')
   entry,final=conditional.pop()
   if final!=entry:raise UnsupportedGcode('Условный блок меняет режим E')
   continue
  if conditional:
   if op in ('M17','M201','M203','M205','M984','M1006'):continue
   if op in ('G90','G91','M82','M83'):
    conditional[-1][1]=op in ('G90','M82');continue
   if op=='G92' and not conditional[-1][1]:continue
   if re.search(r'(?<![A-Z])E\s*[-+\d.]',args) or op in ('G92','M221','G10','G11') or op.startswith('T'):raise UnsupportedGcode('Экструзия или её режим в условном блоке')
   continue
  if model_only and op=='T255':ended_tool=True;continue
  if op in ('G10','G11','M200','M567','M622','M623','M98','M99') or (op.startswith('T') and op!='T0'):raise UnsupportedGcode('Условные команды или неподдерживаемый режим экструдера')
  if op=='M221':
   if not re.search(r'(?:^|\s)S100(?:\.0+)?(?:\s|$)',args):raise UnsupportedGcode('Масштаб экструзии отличается от 100%')
   continue
  vals=re.findall(r'(?<![A-Z])E\s*([-+]?(?:\d+(?:\.\d*)?|\.\d+))',args)
  if not vals and re.search(r'(?<![A-Z])E(?=\s|$)',args) and op not in ('M17','M201','M203','M205','M984','M1006'):raise UnsupportedGcode('Неопределённая команда с параметром E')
  if len(vals)>1:raise UnsupportedGcode('Неоднозначный параметр E')
  if op=='M82':absolute=True;continue
  if op=='M83':absolute=False;continue
  if op=='G90':absolute=True;continue
  if op=='G91':absolute=False;continue
  if op=='G92':
   if vals:position=float(vals[0])
   continue
  if vals and op in ('M17','M201','M203','M205','M984','M1006'):continue
  if vals and op not in ('G0','G1','G2','G3'):raise UnsupportedGcode('Неизвестная команда с параметром E')
  if not vals:continue
  if ended_tool:raise UnsupportedGcode('Экструзия после смены инструмента')
  e=float(vals[0]);delta=e-position if absolute else e
  if absolute:position=e
  if not math.isfinite(delta) or abs(delta)>10000:raise UnsupportedGcode('Некорректная экструзия')
  if delta<0:debt-=delta
  else:
   refeed=min(debt,delta);debt-=refeed;used+=delta-refeed
  moves+=1
 if conditional or layer<0 or not moves or used<=0:raise UnsupportedGcode('Нет слоёв, расхода или закрытия условного блока')
 bounds.append(used*factor)
 return {'layers':bounds,'diameter':diameter,'density':density,'total':used*factor,'model_only':model_only}
