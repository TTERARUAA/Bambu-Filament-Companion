"""Conservative accounting estimates; all estimates are explicitly labelled.
No density conversion is applied to data already expressed in grams.
"""
import math

def estimate_by_time(planned_grams,started_at,ended_at,planned_seconds,sample=None,spool_unchanged=True,pause_type=0,now=None):
 """Approximate elapsed/planned; includes preparation and potentially unknown pauses."""
 def number(v):
  try:
   if isinstance(v,bool):return None
   v=float(v);return v if math.isfinite(v) else None
  except (ValueError,TypeError,OverflowError):return None
 grams,start,end,plan=map(number,(planned_grams,started_at,ended_at,planned_seconds))
 if not spool_unchanged or None in (grams,start,end,plan) or grams<=0 or start<=0 or end<=start or plan<600 or plan>604800:return None
 if isinstance(pause_type,bool) or pause_type not in (0,'0'):return None
 now=number(now)
 if now is not None and end>now+120:return None
 elapsed=end-start;ratio=elapsed/plan
 if elapsed<600 or not .15<=ratio<=.85:return None
 if sample:
  state=str(sample.get('state') or '').upper();at=number(sample.get('observed_at'))
  if state not in ('RUNNING','FINISH','FAILED') or at is None or at<start or at>end+30:return None
  layer,total,pct=(number(sample.get(k)) for k in ('layer','total_layers','percent'))
  if layer is not None and layer<0 or total is not None and total<=0 or pct is not None and not 0<=pct<=100:return None
  if layer is not None and total is not None and (layer>total or (pct is not None and 0<pct<100 and abs(layer/total-pct/100)>.30)):return None
  if at>=end-180 and (layer==0 or pct==0):return None
  for observed in ((layer/total if layer is not None and total and layer<=total else None),(pct/100 if pct is not None else None)):
   if observed is not None and observed>ratio+.20:return None
 return {'grams':grams*ratio,'method':'elapsed_ratio','confidence':'очень низкая','ratio':ratio,
         'detail':f'Приблизительно по времени: {elapsed:.0f} с из {plan:.0f} с; подготовка и возможные паузы включены, расход принят равномерным'}

def estimate(planned_grams, sample, ended_at, spool_unchanged=True):
 def number(v):
  try:
   x=float(v)
   return x if math.isfinite(x) else None
  except (TypeError,ValueError):return None
 planned=number(planned_grams);end=number(ended_at)
 if planned is None or planned<=0 or end is None or not spool_unchanged or not sample:return None
 ts=number(sample.get('observed_at'))
 if ts is None or ts>end+30 or end-ts>180 or sample.get('state')!='RUNNING':return None
 layer=number(sample.get('layer'));total=number(sample.get('total_layers'));pct=number(sample.get('percent'))
 if layer is not None and total is not None and total>0 and layer>0 and layer<total:
  ratio=layer/total
  if pct is not None and 0<pct<100 and abs(pct/100-ratio)>.30:return None
  method='layer_ratio';description='Оценка по последнему сообщённому номеру слоя; расход слоёв принят равномерным'
 elif pct is not None and 0<pct<100:
  ratio=pct/100;method='percent_ratio';description='Оценка по проценту выполнения; расход принят равномерным'
 else:return None
 grams=planned*ratio
 if not 0<grams<planned:return None
 return {'grams':grams,'method':method,'confidence':'низкая','detail':description,'ratio':ratio}
