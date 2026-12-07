import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from flask import Flask, jsonify, request, Response
from flask_login import LoginManager, UserMixin, current_user

ROOT = Path(__file__).resolve().parents[2]
from musicchain.security.tv_device_auth import TVAuthStore


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.now = 1000
        self.store = TVAuthStore(Path(self.temp.name)/'tv.sqlite', clock=lambda:self.now)
    def tearDown(self): self.temp.cleanup()
    def test_pending_approval_claim_and_revocation(self):
        item=self.store.issue('email')
        self.assertEqual(self.store.claim(item['device_code'])['status'],'pending')
        self.assertTrue(self.store.approve(item['user_code'],7,3))
        self.assertFalse(self.store.approve(item['user_code'],8,3))
        result=self.store.claim(item['device_code']); token=result['access_token']
        self.assertEqual(self.store.lookup(token)['user_id'],7)
        self.assertEqual(self.store.lookup(token)['session_version'],3)
        self.assertEqual(self.store.claim(item['device_code'])['status'],'consumed')
        self.assertIsNone(self.store.lookup(item['device_code']))
        with self.store.connect() as conn:
            row=dict(conn.execute('SELECT * FROM tv_devices').fetchone())
            self.assertNotIn(token,row.values()); self.assertNotIn(item['device_code'],row.values())
        self.store.revoke(token);self.assertIsNone(self.store.lookup(token))
    def test_concurrent_poll_can_claim_only_once(self):
        from concurrent.futures import ThreadPoolExecutor
        item=self.store.issue('tv');self.store.approve(item['user_code'],7,0)
        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses=list(pool.map(lambda _:self.store.claim(item['device_code'])['status'],range(2)))
        self.assertEqual(sorted(statuses),['authorized','consumed'])

    def test_expiry_and_rate_limit(self):
        item=self.store.issue('tv');self.now+=601
        self.assertIsNone(self.store.code(item['user_code']))
        self.assertFalse(self.store.approve(item['user_code'],7,0))
        self.assertEqual(self.store.claim(item['device_code'])['status'],'expired')
        self.assertTrue(self.store.allow('test',1));self.assertFalse(self.store.allow('test',1));self.now+=61
        self.assertTrue(self.store.allow('test',1))
    def test_device_isolation_and_access_expiry(self):
        a=self.store.issue('tv');b=self.store.issue('google')
        self.store.approve(a['user_code'],7,0)
        token=self.store.claim(a['device_code'])['access_token']
        self.assertEqual(self.store.claim(b['device_code'])['status'],'pending')
        self.assertEqual(self.store.claim('wrong')['status'],'expired')
        self.now+=30*86400+1;self.assertIsNone(self.store.lookup(token))


class FakeUser(UserMixin):
    id=7;username='tv-test';session_version=3;is_deleted=False;economic_node_state='active'


class RouteTests(unittest.TestCase):
    def setUp(self):
        from routes.auth import tv_auth_routes as routes
        self.routes=routes;self.temp=tempfile.TemporaryDirectory();self.user=FakeUser()
        self.app=Flask('tv-tests',template_folder=str(ROOT/'templates'))
        self.app.config.update(SECRET_KEY='test-only',TESTING=True,TV_AUTH_STORE_PATH=str(Path(self.temp.name)/'tv.sqlite'))
        login=LoginManager(self.app)
        login.user_loader(lambda uid:self.user if uid=='7' else None)
        self.patch=patch.object(routes,'user_lookup',lambda uid:self.user if uid==7 else None);self.patch.start()
        self.version_patch=patch.object(routes,'version',lambda user:user.session_version);self.version_patch.start()
        self.app.register_blueprint(routes.tv_auth_bp)
        @self.app.get('/api/check-auth')
        def check(): return jsonify(authenticated=current_user.is_authenticated,session_cookie='must-never-reach-tv')
        @self.app.get('/api/search')
        def search():return jsonify(tracks=[])
        @self.app.get('/dashboard')
        def dashboard():return 'dashboard'
        @self.app.get('/api/media/ticket/<int:track_id>')
        def ticket(track_id):
            if track_id == 13: return jsonify(error='Track not found'),404
            if not current_user.is_authenticated: return jsonify(error='login required'),401
            return jsonify(ticket='native-ticket',stream_url='/stream/media/native-ticket/'+str(track_id))
        @self.app.get('/stream/media/<ticket>/<int:track_id>')
        def stream(ticket,track_id):
            if not current_user.is_authenticated or ticket != 'native-ticket': return '',403
            if request.headers.get('Range') == 'bytes=0-3':
                return Response(b'abcd',206,headers={'Content-Range':'bytes 0-3/8','Accept-Ranges':'bytes'},mimetype='audio/mpeg')
            return Response(b'abcdefgh',mimetype='audio/mpeg')
        self.client=self.app.test_client()
    def tearDown(self):
        self.patch.stop();self.version_patch.stop();self.temp.cleanup()
    def begin(self,method='tv'):
        response=self.client.post('/api/tv/auth/start',json={'method':method})
        self.assertEqual(response.status_code,200);return response.get_json()
    def signin(self):
        with self.client.session_transaction() as sess:sess['_user_id']='7';sess['_fresh']=True
    def grant(self):
        item=self.begin()
        with self.app.app_context():self.routes.store().approve(item['user_code'],7,3)
        data=self.client.post('/api/tv/auth/poll',headers={'Authorization':'Bearer '+item['device_code']}).get_json()
        return data['access_token']
    def test_all_methods_and_invalid_method(self):
        for method in ['email','tv','phone','google']:
            data=self.begin(method);self.assertTrue(data['verification_uri'].startswith('https://musicchaini3.com/tv/activate?'))
        self.assertEqual(self.client.post('/api/tv/auth/start',json={'method':'invalid'}).status_code,400)
    def test_csrf_and_explicit_approval(self):
        item=self.begin();self.signin()
        page=self.client.get('/tv/activate?code='+item['user_code'])
        self.assertIn(b'Approve this TV',page.data)
        self.assertEqual(self.client.post('/tv/activate',data={'code':item['user_code']}).status_code,400)
        import re
        csrf=re.search(rb'name="csrf_token" value="([^"]+)"',page.data)[1].decode()
        approved=self.client.post('/tv/activate',data={'code':item['user_code'],'csrf_token':csrf})
        self.assertIn(b'Your TV is connected',approved.data)
        result=self.client.post('/api/tv/auth/poll',headers={'Authorization':'Bearer '+item['device_code']})
        self.assertEqual(result.get_json()['status'],'authorized')
    def test_bearer_only_version_revocation_and_token_scrubbing(self):
        token=self.grant();self.signin()
        self.assertEqual(self.client.get('/api/tv/auth/me').status_code,401)
        headers={'Authorization':'Bearer '+token}
        self.assertEqual(self.client.get('/api/tv/auth/me',headers=headers).get_json()['user']['id'],7)
        response=self.client.get('/api/tv/backend/api/check-auth',headers=headers)
        self.assertTrue(response.get_json()['authenticated'])
        self.assertNotIn('session_cookie',response.get_json())
        self.assertEqual(self.client.get('/api/tv/backend/logout',headers=headers).status_code,403)
        self.user.session_version=4
        self.assertEqual(self.client.get('/api/tv/auth/me',headers=headers).status_code,401)
    def test_google_return_and_method_switch(self):
        item=self.begin('phone')
        response=self.client.get('/tv/activate?code='+item['user_code']+'&method=email')
        self.assertIn(b'<form id="tv-email" >',response.data)
        self.signin()
        response=self.client.get('/dashboard')
        self.assertEqual(response.status_code,302);self.assertIn('/tv/activate?',response.location)
    def test_media_capability_plays_without_bearer_or_browser_cookie_and_supports_range(self):
        token=self.grant()
        ticket=self.client.get('/api/tv/backend/api/media/ticket/1',headers={'Authorization':'Bearer '+token})
        self.assertEqual(ticket.status_code,200)
        url=ticket.get_json()['stream_url']
        self.assertNotIn(token,url)
        anonymous=self.app.test_client(use_cookies=False)
        response=anonymous.get(url,headers={'Range':'bytes=0-3'})
        self.assertEqual(response.status_code,206)
        self.assertEqual(response.data,b'abcd')
        self.assertEqual(response.headers['Content-Range'],'bytes 0-3/8')
        self.assertEqual(anonymous.get(url.rsplit('/',1)[0]+'/2').status_code,403)
        self.user.session_version=4
        self.assertEqual(anonymous.get(url).status_code,401)

    def test_media_permissions_expiry_and_session_revocation(self):
        token=self.grant();headers={'Authorization':'Bearer '+token}
        self.assertEqual(self.client.get('/api/tv/backend/api/media/ticket/13',headers=headers).status_code,404)
        data=self.client.get('/api/tv/backend/api/media/ticket/1',headers=headers).get_json()
        anonymous=self.app.test_client(use_cookies=False)
        with self.app.app_context():
            row=self.routes.store().lookup(token)
            from unittest.mock import patch
            with patch('itsdangerous.timed.time.time',return_value=1):
                expired=self.routes.media_signer().dumps({'track_id':1,'access_hash':row['access_hash'],'ticket':'native-ticket'})
        self.assertEqual(anonymous.get('/api/tv/media/'+expired+'/1').status_code,403)
        self.client.post('/api/tv/auth/logout',headers=headers)
        self.assertEqual(anonymous.get(data['stream_url']).status_code,401)

    def test_tv_landing_page(self):
        response=self.client.get('/app/tv')
        self.assertEqual(response.status_code,200)
        self.assertIn(b'/app/tv/download',response.data)
        self.assertIn(b'/tv/activate',response.data)

    def test_logout_and_preflight(self):
        token=self.grant();headers={'Authorization':'Bearer '+token}
        response=self.client.options('/api/tv/auth/me')
        self.assertIn(response.status_code, (200,204))
        self.assertEqual(response.headers['Cache-Control'],'no-store')
        self.client.post('/api/tv/auth/logout',headers=headers)
        self.assertEqual(self.client.get('/api/tv/auth/me',headers=headers).status_code,401)

if __name__=='__main__':unittest.main()
