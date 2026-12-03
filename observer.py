import json, math, os, sqlite3, subprocess, tempfile, time
from pathlib import Path
from datetime import datetime, timezone
import companion
import partial_estimate, gcode_map, studio_guard

BASE = Path(os.environ.get('BFC_HOME', str(Path(os.environ['LOCALAPPDATA']) / 'BambuFilamentCompanion')))
DATA = BASE / 'data'
DB = DATA / 'observer.sqlite3'
BRIDGE = BASE / 'BambuNetworkBridge.exe'
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)

def now(): return datetime.now(timezone.utc).isoformat()
def connect(path=DB):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    d=sqlite3.connect(path, timeout=20)
    d.row_factory=sqlite3.Row
    d.execute('PRAGMA journal_mode=WAL'); d.execute('PRAGMA synchronous=FULL'); d.execute('PRAGMA foreign_keys=ON')
    d.executescript('''CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS spools (id TEXT PRIMARY KEY, payload TEXT NOT NULL, seen TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS selections (seq INTEGER PRIMARY KEY, spool_id TEXT NOT NULL, chosen_at REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, device_id TEXT NOT NULL, start REAL, title TEXT, status INTEGER, spool_id TEXT, grams REAL, state TEXT NOT NULL, detail TEXT, updated TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, at TEXT NOT NULL, severity TEXT NOT NULL, message TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS writes (job_id TEXT PRIMARY KEY, spool_id TEXT NOT NULL, state TEXT NOT NULL, old_weight REAL, new_weight REAL, created TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS residuals (spool_id TEXT PRIMARY KEY, grams REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS progress_samples (task_id TEXT PRIMARY KEY, device_id TEXT NOT NULL, observed_at REAL NOT NULL, layer INTEGER, total_layers INTEGER, percent INTEGER, state TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS estimates (job_id TEXT PRIMARY KEY, grams REAL NOT NULL, method TEXT NOT NULL, confidence TEXT NOT NULL, detail TEXT NOT NULL, layer INTEGER, total_layers INTEGER, percent INTEGER, observed_at REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS spool_reference (spool_id TEXT PRIMARY KEY, net_weight REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS write_rounding (job_id TEXT PRIMARY KEY, before_grams REAL NOT NULL, after_grams REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS corrections (id TEXT PRIMARY KEY, job_id TEXT NOT NULL, spool_id TEXT NOT NULL, state TEXT NOT NULL, previous_grams REAL NOT NULL, target_grams REAL NOT NULL, old_weight REAL NOT NULL, new_weight REAL NOT NULL, residual_before REAL NOT NULL, residual_after REAL NOT NULL, created TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS gcode_profiles (job_id TEXT PRIMARY KEY, sha256 TEXT NOT NULL, layers_json TEXT NOT NULL, total REAL NOT NULL, diameter REAL NOT NULL, density REAL NOT NULL, source TEXT NOT NULL, created TEXT NOT NULL);
    ''')
    d.commit()
    d.execute("BEGIN IMMEDIATE")
    with d:
        if d.execute("SELECT 1 FROM meta WHERE key='rounding_migrated'").fetchone() is None:
            # Preserve rounding from previously confirmed operations, not uncertain writes.
            for sid,resid in d.execute("SELECT w.spool_id,SUM(j.grams-(w.old_weight-w.new_weight)) FROM writes w JOIN jobs j ON j.id=w.job_id WHERE w.state='applied' AND j.grams IS NOT NULL GROUP BY w.spool_id").fetchall():
                d.execute('INSERT OR IGNORE INTO residuals(spool_id,grams) VALUES (?,?)',(sid,resid))
            d.execute("INSERT OR IGNORE INTO spool_reference(spool_id,net_weight) SELECT w.spool_id,w.new_weight FROM writes w WHERE w.state='applied' AND w.rowid=(SELECT MAX(x.rowid) FROM writes x WHERE x.spool_id=w.spool_id AND x.state='applied')")
            d.execute("INSERT INTO meta(key,value) VALUES ('rounding_migrated','1')")
    return d

def meta(d,k,default=''):
    row=d.execute('SELECT value FROM meta WHERE key=?',(k,)).fetchone(); return row[0] if row else default

def put(d,k,v): d.execute('INSERT OR REPLACE INTO meta(key,value) VALUES (?,?)',(k,str(v)))
def event(d,level,msg): d.execute('INSERT INTO events(at,severity,message) VALUES (?,?,?)',(now(),level,msg[:1000]))

def api(kind,*args):
    if kind not in ('spools','tasks'): raise ValueError('Только чтение: запись запрещена')
    DATA.mkdir(parents=True,exist_ok=True)
    fd,path=tempfile.mkstemp(prefix='read_',suffix='.json',dir=DATA); os.close(fd)
    try:
        cp=subprocess.run([str(BRIDGE),kind,*map(str,args),path],capture_output=True,timeout=75,creationflags=NO_WINDOW)
        if cp.returncode: raise RuntimeError('Сетевой компонент: код '+str(cp.returncode))
        with open(path,encoding='utf-8-sig') as f: result=json.load(f)
        if not isinstance(result,dict) or not isinstance(result.get('hits'),list): raise ValueError('Некорректный ответ облака')
        return result
    finally:
        try: os.unlink(path)
        except OSError: pass

def select_spool(d, sid, at=None):
    if not d.execute('SELECT 1 FROM spools WHERE id=?',(str(sid),)).fetchone(): raise ValueError('Катушки нет в последнем списке')
    digest=studio_guard.recent_digest() if meta(d,'studio_guard_enabled')=='1' else None
    with d:
        d.execute('INSERT INTO selections(spool_id,chosen_at) VALUES (?,?)',(str(sid),time.time() if at is None else at))
        if meta(d,'ext_sync_enabled')=='1':put(d,'ext_source','manual');put(d,'ext_status','manual')
        if meta(d,'studio_guard_enabled')=='1':
            put(d,'studio_guard_digest',digest or '');put(d,'studio_guard_state','clean' if digest else 'unavailable')
        event(d,'INFO','Выбрана внешняя катушка #'+str(sid))

def choose_device(d,device_id):
    available={r[0] for r in d.execute("SELECT DISTINCT device_id FROM jobs WHERE device_id!=''")}
    available.update(str(s.get('devId')) for r in d.execute('SELECT payload FROM spools') for s in [json.loads(r[0])] if s.get('devId'))
    if str(device_id) not in available:raise ValueError('Принтер не найден в сохранённых облачных данных')
    if d.execute('SELECT 1 FROM jobs WHERE status IN (0,1,4) AND state NOT IN (\'applied\',\'reviewed_no_retry\') LIMIT 1').fetchone():raise ValueError('Дождитесь завершения текущего задания перед сменой принтера')
    with d:
        put(d,'selected_device_id',str(device_id));put(d,'ext_status','unknown');put(d,'ext_source','cloud');put(d,'ext_last_success','')
        d.execute('INSERT INTO selections(spool_id,chosen_at) VALUES (?,?)',('',time.time()))
        event(d,'INFO','Принтер Companion изменён; ожидается подтверждение EXT')

def observe_ext(d,spools,devices,stamp):
    """Use only an explicit cloud physical-ID binding to one known EXT device."""
    previous=meta(d,'ext_last_success');prior=float(previous) if previous else None
    if len(devices)!=1:
        status,sid='ambiguous',''
    else:
        device=next(iter(devices));found=[];uncertain=False
        for s in spools:
            mounted=s.get('inPrinter');dev=str(s.get('devId') or '');slot=str(s.get('slotId') or '')
            if mounted is True and not dev:uncertain=True
            if dev==device and slot=='255':
                if mounted is True:found.append(str(s['id']))
                elif mounted is not False:uncertain=True
                elif mounted is False:uncertain=True
        if uncertain or len(found)>1:status,sid='ambiguous',''
        elif len(found)==1:status,sid='confirmed',found[0]
        else:status,sid='unbound',''
    last=d.execute('SELECT spool_id FROM selections ORDER BY seq DESC LIMIT 1').fetchone()
    current=last[0] if last else ''
    if meta(d,'ext_source')=='manual' and current and (status!='confirmed' or sid!=current):
        put(d,'ext_status','manual');put(d,'ext_last_success',stamp)
        return {'status':'manual','spool_id':current,'prior_seen':prior}
    if current!=sid or meta(d,'ext_source')!='cloud':
        d.execute('INSERT INTO selections(spool_id,chosen_at) VALUES (?,?)',(sid,stamp))
        event(d,'INFO','EXT: облачная привязка обновлена' if sid else 'EXT: привязка отсутствует или неоднозначна')
    put(d,'ext_source','cloud');put(d,'ext_status',status);put(d,'ext_last_success',stamp)
    return {'status':status,'spool_id':sid,'prior_seen':prior}

def attach_gcode(d,job_id,path,confirmed=False):
    if not confirmed:raise ValueError('Требуется явное подтверждение соответствия файла заданию')
    job=d.execute('SELECT * FROM jobs WHERE id=?',(str(job_id),)).fetchone()
    if not job or job['state']!='running' or not job['spool_id']:raise ValueError('Файл можно указать только для активного задания с известной катушкой')
    text,digest=gcode_map.load(path)
    try:profile=gcode_map.analyse(text)
    except gcode_map.UnsupportedGcode:profile=gcode_map.analyse(text,model_only=True)
    if job['grams'] and not .5<=profile['total']/job['grams']<=2:raise ValueError('Расход файла существенно отличается от облачного задания')
    with d:
        current=d.execute('SELECT state,spool_id FROM jobs WHERE id=?',(str(job_id),)).fetchone()
        if not current or current['state']!='running' or current['spool_id']!=job['spool_id']:raise ValueError('Задание изменилось')
        d.execute('INSERT OR REPLACE INTO gcode_profiles VALUES (?,?,?,?,?,?,?,?)',(str(job_id),digest,json.dumps(profile['layers']),profile['total'],profile['diameter'],profile['density'],'user_confirmed_model_only' if profile['model_only'] else 'user_confirmed',now()))
        event(d,'INFO','G-code выбран пользователем; требуется ручная проверка результата')

def assign_for_review(d, job_id, spool_id):
    job=d.execute('SELECT * FROM jobs WHERE id=?',(str(job_id),)).fetchone()
    if not job or job['state']!='review' or job['status']!=2:
        raise ValueError('Выбрать катушку можно только для завершённого задания, ожидающего сверку')
    if not d.execute('SELECT 1 FROM spools WHERE id=?',(str(spool_id),)).fetchone():
        raise ValueError('Катушки нет в списке')
    if job['spool_id'] and job['spool_id']!=str(spool_id):
        raise ValueError('Для задания уже закреплена другая катушка')
    with d:
        d.execute("UPDATE jobs SET spool_id=?, detail=?, updated=? WHERE id=?",(str(spool_id),'Катушка указана вручную; запись в облако недоступна',now(),str(job_id)))
        event(d,'INFO','Ручная сверка задания '+str(job_id))

def process(d, spools, tasks, stamp=None):
    stamp=time.time() if stamp is None else stamp
    ids=[]
    for t in tasks:
        try: ids.append(int(t['id']))
        except (KeyError,ValueError,TypeError): raise ValueError('Ненадёжный идентификатор задания')
    if len({str(s.get('id','')) for s in spools}) != len(spools) or any(not str(s.get('id','')) for s in spools):
        raise ValueError('Облачный список содержит некорректные идентификаторы катушек')
    devices={str(t.get('deviceId')) for t in tasks if t.get('deviceId')}
    with d:
        d.execute('DELETE FROM spools')
        for s in spools: d.execute('INSERT INTO spools VALUES (?,?,?)',(str(s['id']),json.dumps(s,ensure_ascii=False),now()))
        if not meta(d,'baseline'):
            put(d,'baseline',max(ids,default=0)); put(d,'initialized_at',stamp)
            event(d,'INFO','Наблюдение начато; существующие задания исключены')
        baseline=int(meta(d,'baseline'))
        if meta(d,'studio_guard_enabled')=='1' and not studio_guard.is_current(d,meta):
            if meta(d,'studio_guard_state')=='clean':
                d.execute('INSERT INTO selections(spool_id,chosen_at) VALUES (?,?)',('',stamp))
                event(d,'WARN','В Studio изменился список недавно выбранных катушек или он недоступен; нужна сверка EXT')
            put(d,'studio_guard_state','changed')
        if len(devices)==1:put(d,'known_device_id',next(iter(devices)))
        selected=meta(d,'selected_device_id')
        known={selected} if selected else devices or ({meta(d,'known_device_id')} if meta(d,'known_device_id') else {r[0] for r in d.execute("SELECT DISTINCT device_id FROM jobs WHERE device_id!=''")})
        # A positive, explicit cloud binding for another physical spool is a
        # contradiction even when cloud-based automatic selection is disabled.
        # An unbound or incomplete cloud response is never proof of a choice.
        if meta(d,'ext_sync_enabled')!='1' and len(known)==1:
            device=next(iter(known))
            bound={str(s['id']) for s in spools if s.get('inPrinter') is True and str(s.get('devId') or '')==device and str(s.get('slotId') or '')=='255'}
            last=d.execute('SELECT spool_id FROM selections ORDER BY seq DESC LIMIT 1').fetchone()
            current=last[0] if last else ''
            if bound and (len(bound)!=1 or current not in bound):
                if current:
                    d.execute('INSERT INTO selections(spool_id,chosen_at) VALUES (?,?)',('',stamp))
                    event(d,'WARN','Облачная привязка EXT противоречит выбранной катушке; нужна ручная сверка')
                put(d,'ext_status','conflict')
            elif current and len(bound)==1 and current in bound and meta(d,'ext_status')=='conflict':
                put(d,'ext_status','manual')
        if meta(d,'ext_sync_enabled')=='1' and meta(d,'studio_guard_enabled')=='1' and meta(d,'studio_guard_state')!='clean':
            put(d,'ext_status','ambiguous');put(d,'ext_last_success','');ext={'status':'ambiguous','spool_id':'','prior_seen':None}
        else:ext=observe_ext(d,spools,known,stamp) if meta(d,'ext_sync_enabled')=='1' else None
        for t in sorted(tasks,key=lambda x:int(x['id'])):
            tid=str(t['id']); n=int(tid)
            if n <= baseline: continue
            started=companion.parse_cloud_time(t.get('startTime'))
            dev=str(t.get('deviceId') or '')
            st=companion.as_int(t.get('status'),-1)
            row=d.execute('SELECT * FROM jobs WHERE id=?',(tid,)).fetchone()
            if row and row['state'] in ('confirmed','uncertain','applied','cancelled','reviewed_no_retry'): continue
            # An immutable binding is saved only when selection predates the job.
            sid=row['spool_id'] if row else None
            if not sid and len(known)==1 and dev in known and started and started>=float(meta(d,'initialized_at','0')):
                sel=d.execute('SELECT spool_id FROM selections WHERE chosen_at<=? ORDER BY chosen_at DESC,seq DESC LIMIT 1',(started,)).fetchone()
                if sel: sid=sel[0] or None
                if ext is not None:
                    seen=ext['prior_seen']
                    if ext['status']=='manual':
                        if ext['spool_id']!=sid:sid=None
                    elif ext['status']!='confirmed' or ext['spool_id']!=sid or seen is None or seen>started or started-seen>180:sid=None
                if meta(d,'studio_guard_enabled')=='1' and meta(d,'studio_guard_state')!='clean':sid=None
            usage,warn=companion.extract_usage(t)
            relevant=[u for u in usage if (u['ams'],u['slot'])==(255,0)]
            grams=sum(u['grams'] for u in relevant) if len(usage)==1 and len(relevant)==1 else None
            if st in (0,1): state,detail='running','Печать обнаружена в истории облака'
            elif st==3:
                state,detail='failed','Отмена или ошибка: недостаточно сведений для оценки'
                end=companion.parse_cloud_time(t.get('endTime'))
                sample=d.execute('SELECT * FROM progress_samples WHERE task_id=? AND device_id=?',(tid,dev)).fetchone()
                switches=d.execute('SELECT count(*) FROM selections WHERE chosen_at>?',(started,)).fetchone()[0] if started and end else 1
                stable=not switches and (ext is None or (ext['status'] in ('confirmed','manual') and ext['spool_id']==sid))
                estimate=partial_estimate.estimate(grams,dict(sample) if sample else None,end,stable) if not warn else None
                if estimate is None and not warn and dev and started and started>=float(meta(d,'initialized_at','0')):
                    estimate=partial_estimate.estimate_by_time(grams,started,end,t.get('costTime'),dict(sample) if sample else None,stable,t.get('pauseType'),stamp)
                profile=d.execute('SELECT * FROM gcode_profiles WHERE job_id=?',(tid,)).fetchone()
                map_problem=False
                if estimate and estimate['method']!='elapsed_ratio' and profile and sample and sample['layer'] and sample['total_layers']:
                    layers=json.loads(profile['layers_json']);completed=sample['layer']-1
                    if len(layers)==sample['total_layers'] and .5<=profile['total']/grams<=2 and 0<completed<len(layers):
                        amount=layers[completed-1]
                        if 0<amount<grams*2:
                            estimate={'grams':amount,'method':'gcode_layers','confidence':'низкая','detail':('Приблизительно по завершённым слоям G-code; подготовка и очистка не учтены; ' if profile['source']=='user_confirmed_model_only' else 'Приблизительно по завершённым слоям G-code; ')+'файл указан пользователем, требуется подтверждение'}
                        else:map_problem=True
                    else:map_problem=True
                elif estimate and profile and estimate['method']!='elapsed_ratio':map_problem=True
                if estimate and map_problem:estimate['detail']='G-code не соответствует прогрессу; требуется ручная сверка. '+estimate['detail']
                if estimate and sid and d.execute('SELECT 1 FROM spools WHERE id=?',(sid,)).fetchone():
                    d.execute('''INSERT OR REPLACE INTO estimates(job_id,grams,method,confidence,detail,layer,total_layers,percent,observed_at)
                              VALUES (?,?,?,?,?,?,?,?,?)''',(tid,estimate['grams'],estimate['method'],estimate['confidence'],estimate['detail'],sample['layer'] if sample else None,sample['total_layers'] if sample else None,sample['percent'] if sample else None,sample['observed_at'] if sample else end))
                    mode=meta(d,'partial_mode','off')
                    if (estimate['method']=='gcode_layers' or map_problem) and mode!='off':state='partial_review'
                    elif mode=='auto' and started and started>=float(meta(d,'partial_auto_since','inf')) and (estimate['method']!='elapsed_ratio' or started>=float(meta(d,'time_auto_since','inf'))):state='partial_auto'
                    elif mode=='auto':state='partial_review'
                    elif mode=='manual':state='partial_review'
                    detail=estimate['detail']
                else:
                    d.execute('DELETE FROM estimates WHERE job_id=?',(tid,))
            elif st==2:
                if not dev or not started or started<float(meta(d,'initialized_at','0')): state,detail='review','Не удалось надёжно определить начало задания'
                elif not sid: state,detail='review','Катушка не выбрана до печати или устройств несколько; требуется ручная сверка'
                elif grams is None or not math.isfinite(grams) or grams<=0 or warn: state,detail='review','Нет однозначного расхода для EXT; требуется сверка'
                elif not d.execute('SELECT 1 FROM spools WHERE id=?',(sid,)).fetchone(): state,detail='review','Выбранная катушка отсутствует в облаке'
                elif meta(d,'studio_guard_enabled')=='1' and (meta(d,'studio_guard_state')!='clean' or d.execute('SELECT 1 FROM selections WHERE chosen_at>? AND spool_id!=? LIMIT 1',(started,sid)).fetchone()):state,detail='review','После начала печати изменился выбор или он не подтверждён; требуется сверка'
                elif ext is not None and (ext['status'] not in ('confirmed','manual') or ext['spool_id']!=sid or d.execute('SELECT 1 FROM selections WHERE chosen_at>? AND spool_id!=? LIMIT 1',(started,sid)).fetchone()):state,detail='review','Катушка менялась или привязка не подтверждена; требуется сверка'
                else: state,detail='proposed','Расход по слайсеру, не измеренный фактический расход'
            else: state,detail='review','Неизвестный статус задания'
            d.execute('''INSERT INTO jobs(id,device_id,start,title,status,spool_id,grams,state,detail,updated) VALUES (?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET status=excluded.status, spool_id=COALESCE(jobs.spool_id,excluded.spool_id), grams=excluded.grams, state=excluded.state, detail=excluded.detail, updated=excluded.updated''',
            (tid,dev,started,t.get('title') or '',st,sid,grams,state,detail,now()))
        put(d,'last_sync',now()); put(d,'cloud','ok'); put(d,'last_task_count',len(tasks))

def poll(d, fetch=api):
    try:
        response=fetch('spools');sp=response['hits']; tasks=[]; offset=0; baseline=int(meta(d,'baseline','0') or 0)
        total=response.get('total')
        if total is not None:
            try:total=int(total)
            except (TypeError,ValueError):raise ValueError('Неизвестный размер облачной библиотеки')
            if total<0 or total!=len(sp):raise ValueError('Облачная библиотека загружена не полностью')
        elif len(sp)>=200:
            raise ValueError('Ответ достиг предела списка катушек; полнота не подтверждена')
        elif not sp and d.execute('SELECT 1 FROM spools LIMIT 1').fetchone():
            raise ValueError('Пустой ответ не подтверждает удаление сохранённой библиотеки')
        while True:
            page=fetch('tasks',offset,100); hit=page['hits']; tasks.extend(hit)
            if not baseline or not hit or len(hit)<100 or any(int(x.get('id',0))<=baseline for x in hit): break
            offset+=100
            if offset>=2000: raise RuntimeError('История слишком большая для безопасной синхронизации')
        process(d,sp,tasks)
    except Exception as e:
        with d:
            put(d,'cloud','error'); put(d,'last_error',str(e)); event(d,'ERROR',str(e))
            if meta(d,'ext_sync_enabled')=='1':
                if meta(d,'ext_source')=='cloud' and meta(d,'ext_status')!='offline':
                    d.execute('INSERT INTO selections(spool_id,chosen_at) VALUES (?,?)',('',time.time()))
                put(d,'ext_status','offline');put(d,'ext_last_success','')
        raise
