"""Phase 7 end-to-end local maintenance and hardening tests."""
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import app as webapp
from backend.security import AuthStore
from ops.backup import create_backup, verify_backup, restore_backup, import_phase6_folder
from ops.diagnostics import get_status
from ops.runtime import DB_FILES, RuntimeLock

PASS = 'Unique-Example-Recovery-Passphrase-2027!'


def seed_databases(folder: Path, value='original'):
    folder.mkdir(parents=True, exist_ok=True)
    for name in DB_FILES:
        with sqlite3.connect(str(folder/name)) as con:
            con.execute('CREATE TABLE evidence (id INTEGER PRIMARY KEY, data TEXT)')
            con.execute('INSERT INTO evidence(data) VALUES (?)', (value,))
            if name == 'security.sqlite3':
                con.execute('CREATE TABLE sessions (token_hash TEXT)')
                con.execute('CREATE TABLE auth_attempts (username TEXT)')
                con.execute("INSERT INTO sessions VALUES ('old-session-token')")
                con.execute("INSERT INTO auth_attempts VALUES ('admin')")


def get_evidence(folder, name='smartcampus.sqlite3'):
    with sqlite3.connect(str(folder/name)) as con:
        return con.execute('SELECT data FROM evidence').fetchone()[0]


class BackupRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source = self.root / 'data'
        self.out = self.root / 'backups'
        self.out.mkdir()
        seed_databases(self.source)
        self.archive = self.out / 'backup.co7bak'

    def tearDown(self):
        self.tmp.cleanup()

    def test_backup_verify_and_password_protection(self):
        result = create_backup(PASS, self.archive, directory=self.source)
        self.assertTrue(result['encrypted'])
        raw = self.archive.read_bytes()
        self.assertNotIn(b'old-session-token', raw)
        self.assertNotIn(b'original', raw)
        self.assertEqual(len(verify_backup(self.archive, PASS)['databases']), 4)
        with self.assertRaisesRegex(ValueError,'Wrong passphrase'):
            verify_backup(self.archive,'Different-Valid-Passphrase!')

    def test_tamper_and_short_password_are_rejected(self):
        with self.assertRaisesRegex(ValueError,'at least 12'):
            create_backup('short', self.archive, directory=self.source)
        create_backup(PASS, self.archive, directory=self.source)
        blob=bytearray(self.archive.read_bytes())
        blob[-11] ^= 1
        self.archive.write_bytes(blob)
        with self.assertRaisesRegex(ValueError,'modified backup'):
            verify_backup(self.archive,PASS)

    def test_restore_revokes_sessions_and_preserves_databases(self):
        create_backup(PASS, self.archive, directory=self.source)
        with sqlite3.connect(str(self.source / 'smartcampus.sqlite3')) as c:
            c.execute("UPDATE evidence SET data='changed-after-backup'")
        with patch('ops.backup.backups_dir', return_value=self.out):
            result = restore_backup(self.archive, PASS, directory=self.source)
        self.assertTrue(result['restored'])
        self.assertTrue(Path(result['safety_backup']).is_file())
        self.assertEqual(get_evidence(self.source), 'original')
        self.assertEqual(verify_backup(result['safety_backup'], PASS)['app_version'], '7.0.0')
        with sqlite3.connect(str(self.source / 'security.sqlite3')) as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM sessions').fetchone()[0],0)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM auth_attempts').fetchone()[0],0)

    def test_restore_is_blocked_while_server_lock_is_held(self):
        create_backup(PASS, self.archive, directory=self.source)
        with RuntimeLock(self.source):
            with self.assertRaisesRegex(RuntimeError,'running'):
                restore_backup(self.archive, PASS, directory=self.source, safety_backup=False)
        self.assertEqual(get_evidence(self.source),'original')

    def test_import_phase6_requires_empty_destination(self):
        other=self.root/'new-data'
        result=import_phase6_folder(self.source, directory=other)
        self.assertTrue(result['sessions_revoked'])
        self.assertEqual(get_evidence(other),'original')
        with sqlite3.connect(str(other / 'security.sqlite3')) as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM sessions').fetchone()[0],0)
        with self.assertRaisesRegex(ValueError,'fresh'):
            import_phase6_folder(self.source, directory=other)

    def test_diagnostics_report_contains_no_password_material(self):
        result=get_status(directory=self.source, backup_directory=self.out, deep=True)
        self.assertEqual(result['database_count'],4)
        self.assertTrue(all(x['integrity']=='ok' for x in result['databases']))
        self.assertNotIn('old-session-token',str(result))
        self.assertEqual(result['mode'] in ('windows-local','docker-local'),True)


class Phase7APITests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.auth = AuthStore(Path(self.tmp.name)/'security.sqlite3')
        self.patcher = patch.object(webapp, 'auth_store', self.auth)
        self.patcher.start()
        self.client=TestClient(webapp.app, base_url='http://127.0.0.1:8001')
        self.marker={'X-CampusOps-Request':'dashboard'}

    def tearDown(self):
        self.client.close()
        self.patcher.stop()
        self.tmp.cleanup()

    def bootstrap(self):
        response=self.client.post('/api/auth/bootstrap',json={
            'username':'admin','password':'A-Unique-Strong-Password-123','display_name':'Main Admin'},
            headers=self.marker)
        self.assertEqual(response.status_code,200,response.text)
        return response.json()['csrf']

    def test_defense_headers_for_success_and_rejection(self):
        for url in ('/', '/api/health', '/api/operations/status'):
            response=self.client.get(url)
            self.assertEqual(response.headers.get('x-frame-options'),'DENY')
            self.assertEqual(response.headers.get('x-content-type-options'),'nosniff')
            self.assertIn("script-src 'self'",response.headers.get('content-security-policy',''))
            self.assertIn('camera=()',response.headers.get('permissions-policy',''))
        self.assertEqual(self.client.get('/api/operations/status').status_code,401)

    def test_operations_api_requires_admin_role(self):
        csrf=self.bootstrap()
        response=self.client.get('/api/operations/status')
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()['version'],'7.0.0')
        self.assertNotIn('password',str(response.json()))
        self.client.post('/api/auth/users',json={
            'username':'observer','display_name':'Read Only','password':'Strong-Viewer-Password-123','role':'viewer'},
            headers={**self.marker,'X-CSRF-Token':csrf})
        self.client.post('/api/auth/logout',headers={**self.marker,'X-CSRF-Token':csrf})
        self.client.post('/api/auth/login',json={'username':'observer','password':'Strong-Viewer-Password-123'}, headers=self.marker)
        self.assertEqual(self.client.get('/api/operations/status').status_code,403)
        self.assertEqual(self.client.get('/api/snapshot').status_code,200)

    def test_bounded_input_cookie_policy_and_host_guard(self):
        result=self.client.post('/api/auth/bootstrap',json={'username':'admin','display_name':'Admin','password':'A-Unique-Strong-Password-123'},headers=self.marker)
        self.assertIn('httponly',result.headers.get('set-cookie','').lower())
        self.assertIn('samesite=strict',result.headers.get('set-cookie','').lower())
        r=self.client.post('/api/auth/login',content=b'x'*66000,headers={**self.marker,'content-type':'application/json'})
        self.assertEqual(r.status_code,413)
        self.assertEqual(self.client.get('/api/health',headers={'host':'evil.example'}).status_code,403)


if __name__=='__main__': unittest.main()
