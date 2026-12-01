"""Cloud write coordinator; no call is made until a user confirms a proposal."""
import json, math, os, subprocess, tempfile, uuid
from pathlib import Path
import observer as o, studio_guard

class ReconciliationRequired(Exception): pass

def has_uncertain(db):
 return bool(db.execute("SELECT 1 FROM writes WHERE state='uncertain' UNION ALL SELECT 1 FROM corrections WHERE state='uncertain' LIMIT 1").fetchone())

class Cloud:
 def read(self,spool_id):
  response=o.api('spools'); hits=[s for s in response['hits'] if str(s.get('id'))==str(spool_id)]
  if len(hits)!=1: raise ReconciliationRequired('Катушка отсутствует в облаке или ID неоднозначен')
  return hits[0]
 def write(self,spool,weight):
  # One request only. Any process failure or nonzero status is uncertain.
  sid=str(spool['id']); req={'id':int(sid) if sid.isdigit() else sid,'netWeight':weight,'filamentName':spool.get('filamentName') or spool.get('filamentType') or ''}
  o.DATA.mkdir(parents=True,exist_ok=True)
  fd,p=tempfile.mkstemp(prefix='write_',suffix='.json',dir=o.DATA); os.close(fd)
  fd,out=tempfile.mkstemp(prefix='result_',suffix='.json',dir=o.DATA); os.close(fd)
  try:
   Path(p).write_text(json.dumps(req,ensure_ascii=False),encoding='utf-8')
   c=subprocess.run([str(o.BRIDGE),'update',sid,p,out],capture_output=True,timeout=75,creationflags=o.NO_WINDOW)
   if c.returncode!=0: raise RuntimeError('Сетевой компонент вернул ошибку')
  finally:
   for file in (p,out):
    try:os.unlink(file)
    except OSError:pass

def preview(db,job_id,cloud):
 job=db.execute('SELECT * FROM jobs WHERE id=?',(str(job_id),)).fetchone()
 if not job or not job['spool_id'] or not job['grams']:
  raise ReconciliationRequired('Задание не готово к списанию; нужна сверка')
 partial=(job['status']==3 and job['state'] in ('partial_auto','partial_review'))
 if not partial and not (job['status']==2 and job['state']=='proposed'):
  raise ReconciliationRequired('Задание не готово к списанию; нужна сверка')
 estimate=db.execute('SELECT * FROM estimates WHERE job_id=?',(str(job_id),)).fetchone() if partial else None
 if partial and not estimate:raise ReconciliationRequired('Недостаточно данных для оценки прерванной печати')
 if has_uncertain(db): raise ReconciliationRequired('Есть запись с неизвестным результатом: сначала выполните сверку')
 if db.execute('SELECT 1 FROM writes WHERE job_id=?',(str(job_id),)).fetchone(): raise ReconciliationRequired('Для задания уже есть операция')
 s=cloud.read(job['spool_id']); old=s.get('netWeight')
 if isinstance(old,bool) or not isinstance(old,(float,int)) or not math.isfinite(old) or old<0: raise ReconciliationRequired('Некорректный остаток в облаке')
 if old != int(old): raise ReconciliationRequired('Облако вернуло дробный остаток; требуется ручная сверка')
 old=int(old)
 grams=float(estimate['grams'] if partial else job['grams'])
 if not math.isfinite(grams) or grams<=0: raise ReconciliationRequired('Некорректный расход')
 residual=db.execute('SELECT grams FROM residuals WHERE spool_id=?',(str(job['spool_id']),)).fetchone()
 stored=float(residual[0]) if residual else 0.0
 reference=db.execute('SELECT net_weight FROM spool_reference WHERE spool_id=?',(str(job['spool_id']),)).fetchone()
 reference=float(reference[0]) if reference else None
 before=0.0 if reference is not None and reference!=old else stored
 effective=grams+before
 amount=max(0,math.floor(effective+0.5));after=effective-amount
 if amount>old: raise ReconciliationRequired('Расход превышает остаток')
 return {'job_id':str(job_id),'spool_id':str(job['spool_id']),'old':old,'new':old-amount,'grams':grams,'residual_before':before,'residual_stored':stored,'reference_before':reference,'residual_after':after,'spool':s,'title':job['title'],'partial':partial,'method':estimate['detail'] if partial else 'Расход по слайсеру','job_status':job['status'],'job_planned_grams':job['grams']}

def submit(db,planned,cloud,require_auto=False):
 # Refresh after the user's confirmation; don't silently rebase on a new value.
 fresh=preview(db,planned['job_id'],cloud)
 if any(fresh[k]!=planned[k] for k in ('spool_id','old','new','grams','residual_before','residual_stored','reference_before','residual_after','partial','method','job_status','job_planned_grams')): raise ReconciliationRequired('Данные изменились; сформируйте новое предложение')
 db.execute('BEGIN IMMEDIATE')
 try:
  if require_auto and (o.meta(db,'auto_enabled')!='1' or o.meta(db,'first_verified')!='1' or (fresh['partial'] and o.meta(db,'partial_mode','off')!='auto')): raise ReconciliationRequired('Автоматический учёт выключен')
  if require_auto and not studio_guard.is_current(db,o.meta):raise ReconciliationRequired('Выбор катушки в Studio изменился или недоступен; нужна сверка')
  current=db.execute('SELECT state,status,spool_id,grams FROM jobs WHERE id=?',(fresh['job_id'],)).fetchone()
  expected_states=('partial_auto','partial_review') if fresh['partial'] else ('proposed',)
  if not current or current['state'] not in expected_states or current['status']!=fresh['job_status'] or str(current['spool_id'])!=fresh['spool_id'] or current['grams']!=fresh['job_planned_grams']: raise ReconciliationRequired('Задание изменилось до отправки')
  if require_auto and o.meta(db,'ext_sync_enabled')=='1' and o.meta(db,'ext_source')=='cloud':
   device=db.execute('SELECT device_id FROM jobs WHERE id=?',(fresh['job_id'],)).fetchone()[0];sp=fresh['spool']
   if o.meta(db,'ext_status')!='confirmed' or sp.get('inPrinter') is not True or str(sp.get('devId') or '')!=device or str(sp.get('slotId') or '')!='255':raise ReconciliationRequired('Облачная привязка EXT изменилась; нужна сверка')
  if require_auto and fresh['partial'] and current['state']!='partial_auto':raise ReconciliationRequired('Требуется ручное подтверждение')
  if fresh['partial']:
   est=db.execute('SELECT grams,detail FROM estimates WHERE job_id=?',(fresh['job_id'],)).fetchone()
   if not est or est['grams']!=fresh['grams'] or est['detail']!=fresh['method']:raise ReconciliationRequired('Оценка изменилась до отправки')
  previous=db.execute('SELECT grams FROM residuals WHERE spool_id=?',(fresh['spool_id'],)).fetchone()
  if abs((float(previous[0]) if previous else 0.0)-fresh['residual_stored'])>1e-9: raise ReconciliationRequired('Округление изменилось до отправки')
  reference=db.execute('SELECT net_weight FROM spool_reference WHERE spool_id=?',(fresh['spool_id'],)).fetchone()
  if (float(reference[0]) if reference else None)!=fresh['reference_before']: raise ReconciliationRequired('Базовый остаток изменился до отправки')
  if has_uncertain(db): raise ReconciliationRequired('Другая запись ожидает сверки')
  if db.execute('SELECT 1 FROM writes WHERE job_id=?',(fresh['job_id'],)).fetchone(): raise ReconciliationRequired('Повторная запись запрещена')
  db.execute('INSERT INTO writes(job_id,spool_id,state,old_weight,new_weight,created) VALUES (?,?,?,?,?,?)',(fresh['job_id'],fresh['spool_id'],'uncertain',fresh['old'],fresh['new'],o.now()))
  db.execute('INSERT INTO write_rounding(job_id,before_grams,after_grams) VALUES (?,?,?)',(fresh['job_id'],fresh['residual_before'],fresh['residual_after']))
  if fresh['old']==fresh['new']:
   db.execute("UPDATE writes SET state='applied' WHERE job_id=?",(fresh['job_id'],))
   db.execute('INSERT OR REPLACE INTO residuals(spool_id,grams) VALUES (?,?)',(fresh['spool_id'],fresh['residual_after']))
   db.execute('INSERT OR REPLACE INTO spool_reference(spool_id,net_weight) VALUES (?,?)',(fresh['spool_id'],fresh['new']))
   db.execute("UPDATE jobs SET state='applied',detail=? WHERE id=?",('Дробный расход сохранён; облачный остаток не изменился',fresh['job_id']))
   db.commit();return fresh
  db.execute("UPDATE jobs SET state='uncertain',detail=? WHERE id=?",('Облачная запись отправляется; повторная отправка заблокирована',fresh['job_id']))
  db.commit()
 except BaseException:
  db.rollback(); raise
 try:
  cloud.write(fresh['spool'],fresh['new'])
  after=cloud.read(fresh['spool_id']).get('netWeight')
  if after!=fresh['new']: raise ReconciliationRequired('Повторное чтение не подтвердило остаток')
 except Exception as e:
  with db:o.event(db,'ERROR','Результат записи неясен; требуется сверка')
  raise ReconciliationRequired('Результат неясен. Повторная отправка заблокирована; проверьте остаток вручную.') from e
 with db:
  db.execute("UPDATE writes SET state='applied' WHERE job_id=?",(fresh['job_id'],))
  db.execute('INSERT OR REPLACE INTO residuals(spool_id,grams) VALUES (?,?)',(fresh['spool_id'],fresh['residual_after']))
  db.execute('INSERT OR REPLACE INTO spool_reference(spool_id,net_weight) VALUES (?,?)',(fresh['spool_id'],fresh['new']))
  db.execute("UPDATE jobs SET state='applied',detail=? WHERE id=?",(('Оценочное списание: '+fresh['method']) if fresh['partial'] else 'Значение подтверждено чтением облака; проверьте Bambu Studio и Handy',fresh['job_id']))
  o.event(db,'INFO','Облачная запись подтверждена повторным чтением')
 return fresh


def confirm_first_check(db,job_id):
 row=db.execute("SELECT state,old_weight,new_weight FROM writes WHERE job_id=?",(str(job_id),)).fetchone()
 if not row or row[0]!='applied' or row[1]==row[2]: raise ReconciliationRequired('Нет подтверждённой записи для проверки')
 with db:
  o.put(db,'first_verified','1'); o.event(db,'INFO','Пользователь подтвердил совпадение остатков в Studio и Handy')

def set_auto(db,enabled):
 if enabled and o.meta(db,'first_verified')!='1': raise ReconciliationRequired('Сначала проверьте первую запись в Studio и Handy')
 if enabled and has_uncertain(db): raise ReconciliationRequired('Сначала разберите неясную запись')
 with db:
  o.put(db,'auto_enabled','1' if enabled else '0');o.event(db,'INFO','Автоматический учёт '+('включён' if enabled else 'выключен'))

def review_uncertain(db,job_id,cloud,applied):
 row=db.execute("SELECT * FROM writes WHERE job_id=? AND state='uncertain'",(str(job_id),)).fetchone()
 if not row:raise ReconciliationRequired('Неясная операция не найдена')
 actual=cloud.read(row['spool_id']).get('netWeight')
 if applied and actual!=row['new_weight']:raise ReconciliationRequired('Остаток не совпал с ожидаемым после списания')
 if not applied and actual!=row['old_weight']:raise ReconciliationRequired('Остаток не совпал с исходным; нужна ручная проверка в Studio')
 # Both choices are terminal and can never issue this request again.
 status='applied' if applied else 'reviewed_no_retry'
 with db:
  if applied:
   rounding=db.execute('SELECT after_grams FROM write_rounding WHERE job_id=?',(str(job_id),)).fetchone()
   if rounding:
    db.execute('INSERT OR REPLACE INTO residuals(spool_id,grams) VALUES (?,?)',(row['spool_id'],rounding[0]))
    db.execute('INSERT OR REPLACE INTO spool_reference(spool_id,net_weight) VALUES (?,?)',(row['spool_id'],row['new_weight']))
  db.execute('UPDATE writes SET state=? WHERE job_id=?',(status,str(job_id)))
  db.execute('UPDATE jobs SET state=?,detail=? WHERE id=?',(status,'Проверено пользователем; повторная отправка заблокирована',str(job_id)))
  o.event(db,'WARN','Пользователь завершил сверку неясной записи')

def correction_preview(db,job_id,target_grams,cloud):
 try: target=float(str(target_grams).replace(',','.'))
 except (TypeError,ValueError): raise ReconciliationRequired('Введите расход в граммах')
 if not math.isfinite(target) or target<0 or target>100000:raise ReconciliationRequired('Некорректный расход')
 if has_uncertain(db):raise ReconciliationRequired('Сначала разберите операцию с неизвестным результатом')
 row=db.execute("SELECT j.*,w.state AS write_state FROM jobs j JOIN writes w ON w.job_id=j.id WHERE j.id=?",(str(job_id),)).fetchone()
 if not row or row['write_state']!='applied':raise ReconciliationRequired('Можно исправлять только подтверждённое списание')
 latest=db.execute("SELECT id,target_grams FROM corrections WHERE job_id=? AND state='applied' ORDER BY rowid DESC LIMIT 1",(str(job_id),)).fetchone()
 est=db.execute('SELECT grams FROM estimates WHERE job_id=?',(str(job_id),)).fetchone() if row['status']==3 else None
 if not latest and row['status']==3 and not est:raise ReconciliationRequired('Исходная оценка прерванной печати неизвестна; нужна ручная сверка')
 previous=float(latest['target_grams'] if latest else (est['grams'] if est else row['grams']))
 if abs(target-previous)<1e-9:raise ReconciliationRequired('Этот расход уже учтён')
 s=cloud.read(row['spool_id']);old=s.get('netWeight')
 if isinstance(old,bool) or not isinstance(old,(int,float)) or not math.isfinite(old) or old<0 or old!=int(old):raise ReconciliationRequired('Некорректный остаток катушки')
 old=int(old)
 ref=db.execute('SELECT net_weight FROM spool_reference WHERE spool_id=?',(row['spool_id'],)).fetchone()
 if ref and ref[0]!=old:raise ReconciliationRequired('Остаток изменён извне; сначала выполните ручную сверку')
 resid=db.execute('SELECT grams FROM residuals WHERE spool_id=?',(row['spool_id'],)).fetchone();before=float(resid[0]) if resid else 0.0
 delta=target-previous;effective=before+delta;amount=math.floor(effective+0.5);after=effective-amount;new=old-amount
 if new<0:raise ReconciliationRequired('Расход превышает остаток катушки')
 capacity=s.get('totalNetWeight')
 if isinstance(capacity,(int,float)) and not isinstance(capacity,bool) and math.isfinite(capacity) and capacity>0 and new>capacity:raise ReconciliationRequired('Полученный остаток превышает вместимость катушки')
 return dict(job_id=str(job_id),spool_id=str(row['spool_id']),title=row['title'],previous=previous,target=target,old=old,new=new,before=before,after=after,revision=latest['id'] if latest else None,reference=ref[0] if ref else None,spool=s)

def correction_submit(db,plan,cloud):
 fresh=correction_preview(db,plan['job_id'],plan['target'],cloud)
 keys=('spool_id','previous','target','old','new','before','after','revision','reference')
 if any(plan[k]!=fresh[k] for k in keys):raise ReconciliationRequired('Данные изменились; выполните проверку заново')
 cid=uuid.uuid4().hex
 db.execute('BEGIN IMMEDIATE')
 try:
  if has_uncertain(db):raise ReconciliationRequired('Операция ожидает сверки')
  row=db.execute("SELECT id,target_grams FROM corrections WHERE job_id=? AND state='applied' ORDER BY rowid DESC LIMIT 1",(fresh['job_id'],)).fetchone()
  if (row['id'] if row else None)!=fresh['revision']:raise ReconciliationRequired('Корректировка уже выполнена или данные изменились')
  r=db.execute('SELECT grams FROM residuals WHERE spool_id=?',(fresh['spool_id'],)).fetchone();ref=db.execute('SELECT net_weight FROM spool_reference WHERE spool_id=?',(fresh['spool_id'],)).fetchone()
  if (float(r[0]) if r else 0.0)!=fresh['before'] or (ref[0] if ref else None)!=fresh['reference']:raise ReconciliationRequired('Остаток или округление изменились')
  db.execute('INSERT INTO corrections VALUES (?,?,?,?,?,?,?,?,?,?,?)',(cid,fresh['job_id'],fresh['spool_id'],'uncertain',fresh['previous'],fresh['target'],fresh['old'],fresh['new'],fresh['before'],fresh['after'],o.now()))
  if fresh['old']==fresh['new']:
   _finish_correction(db,cid,fresh);db.commit();return fresh
  db.commit()
 except BaseException:db.rollback();raise
 try:
  cloud.write(fresh['spool'],fresh['new'])
  if cloud.read(fresh['spool_id']).get('netWeight')!=fresh['new']:raise ReconciliationRequired('Остаток не подтверждён')
 except Exception as e:
  with db:o.event(db,'ERROR','Результат корректировки неизвестен; требуется сверка')
  raise ReconciliationRequired('Результат корректировки неизвестен; повторная отправка заблокирована') from e
 with db:_finish_correction(db,cid,fresh)
 return fresh

def _finish_correction(db,cid,plan):
 db.execute("UPDATE corrections SET state='applied' WHERE id=? AND state='uncertain'",(cid,))
 db.execute('INSERT OR REPLACE INTO residuals VALUES (?,?)',(plan['spool_id'],plan['after']))
 db.execute('INSERT OR REPLACE INTO spool_reference VALUES (?,?)',(plan['spool_id'],plan['new']))
 o.event(db,'INFO','Корректировка расхода подтверждена: '+plan['job_id'])

def correction_review(db,job_id,cloud,applied):
 row=db.execute("SELECT * FROM corrections WHERE job_id=? AND state='uncertain'",(str(job_id),)).fetchone()
 if not row:raise ReconciliationRequired('Неясная корректировка не найдена')
 actual=cloud.read(row['spool_id']).get('netWeight');expected=row['new_weight'] if applied else row['old_weight']
 if actual!=expected:raise ReconciliationRequired('Остаток не совпадает с выбранным вариантом; нужна ручная сверка')
 with db:
  if applied:_finish_correction(db,row['id'],{'spool_id':row['spool_id'],'after':row['residual_after'],'new':row['new_weight'],'job_id':row['job_id']})
  else:db.execute("UPDATE corrections SET state='reviewed_no_retry' WHERE id=?",(row['id'],));o.event(db,'WARN','Неясная корректировка проверена без повторной отправки')
