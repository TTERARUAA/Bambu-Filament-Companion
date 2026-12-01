"""Experimental independent Bambu authentication; not wired into the app yet."""
import json, urllib.request, urllib.error
from http.cookies import SimpleCookie

class AccountError(Exception):
    pass

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

class AccountClient:
    def __init__(self, opener=None):
        self.opener = opener or urllib.request.build_opener(NoRedirect())

    def _post(self, path, payload, host='https://api.bambulab.com'):
        request = urllib.request.Request(host + path, json.dumps(payload).encode(),
            {'Content-Type': 'application/json', 'Accept': 'application/json'}, method='POST')
        try:
            with self.opener.open(request, timeout=20) as response:
                raw = response.read(1024 * 1024 + 1)
                if len(raw) > 1024 * 1024: raise AccountError('Ответ сервера слишком велик')
                return (json.loads(raw) if raw else {}), response.headers
        except urllib.error.HTTPError as exc:
            if exc.code==403:
                try:
                    body=json.loads(exc.read(8192))
                    if body.get('error_code')==1010 and body.get('error_name')=='browser_signature_banned':
                        raise AccountError('Сервер Bambu отклонил независимый вход: Cloudflare 1010. Повторите позже или обратитесь в поддержку Bambu.') from None
                except (ValueError,TypeError,AttributeError):pass
            raise AccountError('Ошибка подключения или авторизации Bambu Lab') from None
        except (urllib.error.URLError, OSError, ValueError):
            raise AccountError('Ошибка подключения или авторизации Bambu Lab') from None

    def send_code(self, email):
        self._post('/v1/user-service/user/sendemail/code', {'email': email, 'type': 'codeLogin'})

    def login_code(self, email, code):
        result, _ = self._post('/v1/user-service/user/login', {'account': email, 'code': code})
        if not isinstance(result, dict) or not result.get('accessToken'):
            raise AccountError('Код не принят или требуется дополнительная проверка')
        return result['accessToken'], result.get('expiresIn')

    def login_password(self, email, password):
        result, _ = self._post('/v1/user-service/user/login', {'account':email,'password':password,'apiError':''})
        if not isinstance(result,dict):raise AccountError('Неожиданный ответ авторизации')
        if result.get('accessToken'):return {'status':'authenticated','token':result['accessToken'],'expires_in':result.get('expiresIn')}
        if result.get('loginType')=='verifyCode':return {'status':'email_code'}
        if result.get('loginType')=='tfa' and result.get('tfaKey'):return {'status':'tfa','challenge':result['tfaKey']}
        raise AccountError('Неизвестный ответ авторизации')

    def login_tfa(self, challenge, code):
        _, headers = self._post('/api/sign-in/tfa', {'tfaKey':challenge,'tfaCode':code}, host='https://bambulab.com')
        cookies=SimpleCookie()
        for header in headers.get_all('Set-Cookie',[]):cookies.load(header)
        token=cookies.get('token')
        if not token or not token.value:raise AccountError('Код двухфакторной проверки не принят')
        return token.value

    def get(self, path, token):
        if not path.startswith('/v1/') or not isinstance(token,str) or not token:raise ValueError('Некорректный запрос')
        request=urllib.request.Request('https://api.bambulab.com'+path,headers={'Accept':'application/json','Authorization':'Bearer '+token})
        try:
            with self.opener.open(request,timeout=20) as response:
                raw=response.read(1024*1024+1)
                if len(raw)>1024*1024:raise AccountError('Ответ сервера слишком велик')
                return json.loads(raw)
        except (urllib.error.URLError,OSError,ValueError):raise AccountError('Ошибка подключения или авторизации Bambu Lab') from None

    def devices(self,token):
        result=self.get('/v1/iot-service/api/user/bind',token)
        if not isinstance(result,dict) or not isinstance(result.get('devices'),list):raise AccountError('Некорректный список принтеров')
        return result['devices']

    def tasks(self,token,offset=0,limit=100):
        if type(offset)!=int or type(limit)!=int or offset<0 or not 1<=limit<=100:raise ValueError('Некорректная страница заданий')
        result=self.get(f'/v1/user-service/my/tasks?offset={offset}&limit={limit}',token)
        if not isinstance(result,dict) or not isinstance(result.get('hits'),list):raise AccountError('Некорректная история печати')
        return result

    def spools(self,token):
        hits=[]; offset=0; expected_total=None; seen=set()
        while offset<10000:
            result=self.get(f'/v1/design-user-service/my/filament/v2?offset={offset}&limit=100',token)
            if not isinstance(result,dict) or not isinstance(result.get('hits'),list):raise AccountError('Некорректный список катушек')
            page=result['hits'];total=result.get('total')
            if type(total)!=int or total<0 or total>10000 or len(page)>100:raise AccountError('Неизвестный размер библиотеки катушек')
            if expected_total is not None and total!=expected_total:raise AccountError('Библиотека изменилась во время загрузки')
            expected_total=total
            for spool in page:
                if not isinstance(spool,dict) or not str(spool.get('id') or '').isdigit():raise AccountError('Некорректный идентификатор катушки')
                sid=str(spool['id'])
                if sid in seen:raise AccountError('Повтор идентификатора катушки в библиотеке')
                seen.add(sid)
            hits.extend(page);offset+=len(page)
            if offset>total or (not page and offset<total):raise AccountError('Неполная библиотека катушек')
            if offset==total:return {'hits':hits,'total':total}
        raise AccountError('Слишком большая библиотека катушек')

    def update_weight(self,token,spool,weight):
        if type(weight)!=int or weight<0 or not str(spool.get('id','')).isdigit():raise ValueError('Некорректный остаток')
        body={'id':int(spool['id']),'netWeight':weight,'filamentName':spool.get('filamentName') or spool.get('filamentType') or ''}
        request=urllib.request.Request('https://api.bambulab.com/v1/design-user-service/my/filament/v2',json.dumps(body).encode(),{'Authorization':'Bearer '+token,'Content-Type':'application/json'},method='PUT')
        try:
            with self.opener.open(request,timeout=20) as response:
                if response.status!=200:raise AccountError('Результат записи неизвестен')
        except (urllib.error.URLError,OSError):raise AccountError('Результат записи неизвестен') from None
