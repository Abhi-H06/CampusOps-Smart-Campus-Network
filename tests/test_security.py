"""Phase 6 auth and security checks. Each test uses an isolated local DB."""
from pathlib import Path
from unittest.mock import patch
import tempfile
import unittest

from fastapi.testclient import TestClient
from backend.security import AuthStore
from backend import app as webapp


class SecurityStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.db=AuthStore(Path(self.tmp.name)/'auth.sqlite3')
    def tearDown(self): self.tmp.cleanup()
    def seed(self):
        token,csrf,user=self.db.bootstrap('admin','Campus Admin','A-Unique-Strong-Password-123')
        return token,csrf,user

    def test_one_time_setup_and_strong_password(self):
        self.assertFalse(self.db.initialized())
        with self.assertRaises(ValueError):self.db.bootstrap('admin','Admin','short')
        self.seed()
        self.assertTrue(self.db.initialized())
        with self.assertRaisesRegex(ValueError,'already'):self.db.bootstrap('admin2','Admin','Another-Strong-Password-123')

    def test_hash_and_session_revocation(self):
        token,csrf,user=self.seed()
        self.assertEqual(self.db.session(token)['user']['role'],'admin')
        self.assertNotIn('password',str(self.db.users()))
        self.assertIsNone(self.db.session('invalidtoken'))
        self.db.logout(token,user['username'])
        self.assertIsNone(self.db.session(token))

    def test_failed_login_is_counted_and_throttled(self):
        self.seed()
        for _ in range(5):
            with self.assertRaises(PermissionError):self.db.login('admin','wrong-pass-123')
        with self.assertRaisesRegex(PermissionError,'Too many'):self.db.login('admin','A-Unique-Strong-Password-123')
        categories=[r['category'] for r in self.db.events()]
        self.assertIn('login_failed',categories)
        self.assertIn('login_throttled',categories)

    def test_roles_deactivation_password_change(self):
        token,csrf,admin=self.seed()
        viewer=self.db.add_user('admin','viewer1','View Only','Viewer-Strong-Password-123','viewer')
        self.assertEqual(viewer['role'],'viewer')
        with self.assertRaises(ValueError):self.db.add_user('admin','admin2','Other Admin','Viewer-Strong-Password-123','admin')
        viewer_token,_,_=self.db.login('viewer1','Viewer-Strong-Password-123')
        self.db.deactivate(admin,viewer['id'])
        self.assertIsNone(self.db.session(viewer_token))
        self.assertFalse(self.db.users()[1]['active'])
        with self.assertRaises(ValueError):self.db.deactivate(admin,admin['id'])
        self.db.change_password(admin,'A-Unique-Strong-Password-123','New-Strong-Password-123')
        self.assertIsNone(self.db.session(token))
        with self.assertRaises(PermissionError):self.db.login('admin','A-Unique-Strong-Password-123')
        self.assertEqual(self.db.login('admin','New-Strong-Password-123')[2]['role'],'admin')


class SecurityAPITests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.store=AuthStore(Path(self.tmp.name)/'apisecret.sqlite3')
        self.patch=patch.object(webapp,'auth_store',self.store)
        self.patch.start()
        self.client=TestClient(webapp.app,base_url='http://127.0.0.1:8001')
        self.marker={'X-CampusOps-Request':'dashboard'}
    def tearDown(self):
        self.client.close()
        self.patch.stop()
        self.tmp.cleanup()
    def post(self,path,payload=None,csrf=None):
        headers=dict(self.marker)
        if csrf:headers['X-CSRF-Token']=csrf
        return self.client.post(path,json=payload or {},headers=headers)
    def admin(self):
        r=self.post('/api/auth/bootstrap',{'username':'operator','password':'A-Unique-Strong-Password-123','display_name':'Main Admin'})
        self.assertEqual(r.status_code,200,r.text)
        return r.json()['csrf']

    def test_first_run_guard_session_and_logout(self):
        self.assertFalse(self.client.get('/api/auth/state').json()['initialized'])
        self.assertEqual(self.client.get('/api/snapshot').status_code,401)
        self.assertEqual(self.client.get('/docs').status_code,401)
        csrf=self.admin()
        self.assertEqual(self.client.get('/api/snapshot').status_code,200)
        self.assertEqual(self.post('/api/auth/logout',csrf=csrf).status_code,200)
        self.assertEqual(self.client.get('/api/snapshot').status_code,401)

    def test_host_origin_csrf_and_admin_gate(self):
        self.assertEqual(self.client.get('/api/health',headers={'Host':'campus.example.com'}).status_code,403)
        self.assertEqual(self.client.post('/api/auth/bootstrap',json={'username':'test','password':'A-Unique-Strong-Password-123','display_name':'Test'}).status_code,403)
        self.assertEqual(self.client.post('/api/auth/bootstrap',json={'username':'test','password':'A-Unique-Strong-Password-123','display_name':'Test'},headers={**self.marker,'Origin':'https://evil.invalid'}).status_code,403)
        csrf=self.admin()
        self.assertEqual(self.post('/api/auth/users',{'username':'vteam','display_name':'Viewer','password':'Viewer-Strong-Password-123','role':'viewer'}).status_code,403)
        r=self.post('/api/auth/users',{'username':'vteam','display_name':'Viewer','password':'Viewer-Strong-Password-123','role':'viewer'},csrf)
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(self.client.get('/api/auth/users').status_code,200)
        self.assertEqual(self.client.get('/api/security/timeline').status_code,200)

    def test_role_is_enforced_on_api_not_just_in_ui(self):
        csrf=self.admin()
        self.post('/api/auth/users',{'username':'observer','display_name':'Read Only','password':'Viewer-Strong-Password-123','role':'viewer'},csrf)
        self.post('/api/auth/users',{'username':'analyst','display_name':'Lab Analyst','password':'Analyst-Strong-Password-123','role':'analyst'},csrf)
        self.post('/api/auth/logout',csrf=csrf)
        viewer=self.post('/api/auth/login',{'username':'observer','password':'Viewer-Strong-Password-123'})
        self.assertEqual(viewer.status_code,200)
        csrf=viewer.json()['csrf']
        self.assertEqual(self.client.get('/api/ml/status').status_code,200)
        self.assertEqual(self.client.get('/api/local/export.csv').status_code,403)
        self.assertEqual(self.client.get('/api/security/timeline').status_code,403)
        self.assertEqual(self.post('/api/ml/train',csrf=csrf).status_code,403)
        self.assertEqual(self.post('/api/monitor/test-alert',csrf=csrf).status_code,403)
        self.assertEqual(self.post('/api/auth/logout',csrf=csrf).status_code,200)
        self.assertEqual(self.client.get('/api/snapshot').status_code,401)
        analyst=self.post('/api/auth/login',{'username':'analyst','password':'Analyst-Strong-Password-123'})
        self.assertEqual(analyst.status_code,200)
        csrf=analyst.json()['csrf']
        self.assertEqual(self.client.get('/api/security/timeline').status_code,200)
        self.assertEqual(self.client.get('/api/local/export.csv').status_code,200)
        self.assertEqual(self.post('/api/ml/train',csrf=csrf).status_code,403)
        self.assertEqual(self.post('/api/auth/users',{'username':'other','display_name':'Other','password':'Some-Password-123','role':'viewer'},csrf).status_code,403)


if __name__=='__main__':unittest.main()
