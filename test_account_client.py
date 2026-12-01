import io, json, unittest, urllib.error
from account_client import AccountClient, AccountError

class Response(io.BytesIO):
    headers = {}
    def __enter__(self): return self
    def __exit__(self, *args): self.close()

class Fake:
    def __init__(self, body): self.body=body; self.request=None
    def open(self, request, timeout):
        self.request=request
        return Response(json.dumps(self.body).encode())

class AccountTests(unittest.TestCase):
    def test_code_exchange_uses_official_host(self):
        f=Fake({'accessToken':'private','expiresIn':60}); c=AccountClient(f)
        self.assertEqual(c.login_code('a@example.com','123456'),('private',60))
        self.assertEqual(f.request.full_url,'https://api.bambulab.com/v1/user-service/user/login')
        self.assertEqual(json.loads(f.request.data)['code'],'123456')
    def test_missing_token_is_rejected(self):
        with self.assertRaises(AccountError): AccountClient(Fake({'loginType':'tfa'})).login_code('a','1')
    def test_network_errors_do_not_expose_details(self):
        class Bad:
            def open(self,*args,**kwargs): raise urllib.error.URLError('private code 123456')
        with self.assertRaises(AccountError) as error: AccountClient(Bad()).send_code('a')
        self.assertNotIn('123456',str(error.exception))
    def test_cloudflare_denial_is_reported_without_body(self):
        class Bad:
            def open(self,*args,**kwargs):
                raise urllib.error.HTTPError('https://api.bambulab.com',403,'forbidden',{},io.BytesIO(b'{"error_code":1010,"error_name":"browser_signature_banned","secret":"hidden"}'))
        with self.assertRaises(AccountError) as error:AccountClient(Bad()).send_code('a')
        self.assertIn('1010',str(error.exception));self.assertNotIn('hidden',str(error.exception))
    def test_password_challenge_kept_in_memory(self):
        c=AccountClient(Fake({'loginType':'tfa','tfaKey':'challenge'}))
        self.assertEqual(c.login_password('a','p'),{'status':'tfa','challenge':'challenge'})
    def test_read_only_request_uses_fixed_official_host(self):
        f=Fake({'devices':[]});self.assertEqual(AccountClient(f).get('/v1/iot-service/api/user/bind','secret'),{'devices':[]})
        self.assertTrue(f.request.full_url.startswith('https://api.bambulab.com/'))
        with self.assertRaises(ValueError):AccountClient(f).get('https://other.invalid','secret')
    def test_paged_spool_library(self):
        class Pages(AccountClient):
            def get(self,path,token):
                return {'total':101,'hits':[{'id':i} for i in (range(1,101) if 'offset=0&' in path else range(101,102))]}
        r=Pages().spools('test');self.assertEqual(len(r['hits']),101)
    def test_incomplete_library_fails_closed(self):
        class Pages(AccountClient):
            def get(self,path,token):return {'total':2,'hits':[]}
        with self.assertRaises(AccountError):Pages().spools('test')
    def test_duplicate_physical_identifier_fails_closed(self):
        class Pages(AccountClient):
            def get(self,path,token):return {'total':2,'hits':[{'id':1},{'id':'1'}]}
        with self.assertRaises(AccountError):Pages().spools('test')
    def test_missing_physical_identifier_fails_closed(self):
        class Pages(AccountClient):
            def get(self,path,token):return {'total':1,'hits':[{}]}
        with self.assertRaises(AccountError):Pages().spools('test')
    def test_redirect_is_never_followed(self):
        from account_client import NoRedirect
        self.assertIsNone(NoRedirect().redirect_request(None,None,302,'',{},'https://elsewhere.invalid'))
    def test_weight_request_uses_one_put_and_expected_body(self):
        class Ok(Response):status=200
        class Transport:
            calls=[]
            def open(self,request,timeout):self.calls.append(request);return Ok(b'{}')
        t=Transport();AccountClient(t).update_weight('fake',{'id':'123','filamentName':'PETG'},42)
        self.assertEqual(len(t.calls),1);self.assertEqual(t.calls[0].method,'PUT')
        self.assertEqual(json.loads(t.calls[0].data),{'id':123,'filamentName':'PETG','netWeight':42})
    def test_weight_rejects_negative_before_request(self):
        f=Fake({});self.assertRaises(ValueError,AccountClient(f).update_weight,'fake',{'id':'1'},-1);self.assertIsNone(f.request)
