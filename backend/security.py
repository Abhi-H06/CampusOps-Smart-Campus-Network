"""Local-only CampusOps accounts, session cookies, RBAC and audit history.

Never stores plaintext passwords or session tokens. The bootstrap flow is single-use.
This is a localhost classroom prototype, not an Internet-exposed identity provider.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import hmac
from pathlib import Path
import re
import secrets
import sqlite3
import threading
import time

ITERATIONS = 600_000
SESSION_SECONDS = 12 * 3600
ROLES = {'admin': 3, 'analyst': 2, 'viewer': 1}
USER_PATTERN = re.compile(r'^[a-z][a-z0-9_.-]{2,31}$')


def stamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def validate_password(password: str) -> None:
    if not isinstance(password, str) or not 12 <= len(password) <= 128:
        raise ValueError('Password must contain 12 to 128 characters')
    if any(ord(c) < 32 for c in password):
        raise ValueError('Password may not contain control characters')


def validate_username(username: str) -> str:
    if not isinstance(username, str) or not USER_PATTERN.fullmatch(username.lower()):
        raise ValueError('Username must be 3–32 characters: letters, digits, _, - or .')
    return username.lower()


def public_user(row) -> dict:
    return {k: row[k] for k in ('id', 'username', 'display_name', 'role', 'active', 'created_at')}


class AuthStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        with self.db() as c:
            c.executescript('''
                CREATE TABLE IF NOT EXISTS accounts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    display_name TEXT NOT NULL,
                    role TEXT NOT NULL,
                    salt BLOB NOT NULL,
                    password_hash BLOB NOT NULL,
                    active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    csrf TEXT NOT NULL,
                    expires_at REAL NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(user_id) REFERENCES accounts(id)
                );
                CREATE TABLE IF NOT EXISTS auth_attempts (
                    username TEXT PRIMARY KEY,
                    failures INTEGER NOT NULL,
                    since REAL NOT NULL,
                    locked_until REAL NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS security_audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    occurred_at TEXT NOT NULL,
                    category TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    description TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_security_audit_id ON security_audit(id DESC);
            ''')

    def db(self):
        return _Connection(self.path)

    def initialized(self) -> bool:
        with self.db() as c:
            return c.execute('SELECT 1 FROM accounts LIMIT 1').fetchone() is not None

    def audit(self, category: str, severity: str, actor: str, description: str) -> None:
        with self.db() as c:
            c.execute('''INSERT INTO security_audit(occurred_at, category, severity, actor, description)
                         VALUES(?,?,?,?,?)''', (stamp(), category[:45], severity[:16], actor[:64], description[:180]))
            c.execute('DELETE FROM security_audit WHERE id NOT IN (SELECT id FROM security_audit ORDER BY id DESC LIMIT 3000)')

    @staticmethod
    def _hash(password: str, salt: bytes) -> bytes:
        return hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, ITERATIONS)

    def bootstrap(self, username: str, display_name: str, password: str):
        username = validate_username(username)
        validate_password(password)
        if not isinstance(display_name, str) or not 2 <= len(display_name.strip()) <= 70:
            raise ValueError('Enter a display name (2–70 characters)')
        salt = secrets.token_bytes(24)
        digest = self._hash(password, salt)
        with self.lock, self.db() as c:
            if c.execute('SELECT 1 FROM accounts LIMIT 1').fetchone():
                raise ValueError('Setup has already been completed')
            c.execute('''INSERT INTO accounts(username,display_name,role,salt,password_hash,created_at)
                         VALUES(?,?,?,?,?,?)''', (username, display_name.strip(), 'admin', salt, digest, stamp()))
        self.audit('auth_setup', 'info', username, 'Initial local administrator created')
        return self.login(username, password)

    def login(self, username: str, password: str):
        username = str(username or '').strip().lower()[:32]
        now = time.time()
        error = None
        result = None
        with self.lock, self.db() as c:
            attempt = c.execute('SELECT * FROM auth_attempts WHERE username=?', (username,)).fetchone()
            if attempt and attempt['locked_until'] > now:
                error = 'Too many attempts. Try again in a few minutes'
                category = 'login_throttled'
            else:
                account = c.execute('SELECT * FROM accounts WHERE username=?', (username,)).fetchone()
                # Unknown usernames receive a comparable hashing workload.
                digest = self._hash(password if isinstance(password, str) else '', account['salt'] if account else b'0' * 24)
                valid = bool(account and account['active'] and hmac.compare_digest(account['password_hash'], digest))
                if not valid:
                    old_count = attempt['failures'] if attempt and now-attempt['since'] < 600 else 0
                    failures = old_count + 1
                    lock_until = now + 120 if failures >= 5 else 0
                    c.execute('''INSERT INTO auth_attempts(username,failures,since,locked_until)
                                 VALUES(?,?,?,?) ON CONFLICT(username) DO UPDATE SET
                                 failures=excluded.failures,since=excluded.since,locked_until=excluded.locked_until''',
                              (username, failures, attempt['since'] if old_count and attempt else now, lock_until))
                    error = 'Invalid username or password'
                    category = 'login_failed'
                else:
                    c.execute('DELETE FROM auth_attempts WHERE username=?', (username,))
                    c.execute('DELETE FROM sessions WHERE expires_at<?', (now,))
                    token = secrets.token_urlsafe(36)
                    csrf = secrets.token_urlsafe(24)
                    c.execute('''INSERT INTO sessions(token_hash,user_id,csrf,expires_at,created_at)
                                 VALUES(?,?,?,?,?)''', (hashlib.sha256(token.encode()).hexdigest(), account['id'], csrf,
                                                           now+SESSION_SECONDS, stamp()))
                    result = (token, csrf, public_user(account))
            if error:
                c.execute('''INSERT INTO security_audit(occurred_at,category,severity,actor,description)
                             VALUES(?,?,?,?,?)''', (stamp(),category,'warning',username,'Rejected login attempt'))
        if error:
            raise PermissionError(error)
        self.audit('login_success', 'info', username, 'Signed in to local CampusOps')
        return result

    def session(self, raw_token: str | None):
        if not raw_token:
            return None
        token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
        with self.db() as c:
            row = c.execute('''SELECT s.csrf,s.expires_at,u.* FROM sessions s
                               JOIN accounts u ON u.id=s.user_id WHERE s.token_hash=?''', (token_hash,)).fetchone()
        if not row or row['expires_at'] <= time.time() or not row['active']:
            return None
        return {'user': public_user(row), 'csrf': row['csrf'], 'token_hash': token_hash}

    def logout(self, raw_token: str, actor: str):
        digest = hashlib.sha256(raw_token.encode()).hexdigest()
        with self.db() as c:
            c.execute('DELETE FROM sessions WHERE token_hash=?', (digest,))
        self.audit('logout', 'info', actor, 'Signed out')

    def users(self) -> list[dict]:
        with self.db() as c:
            return [public_user(r) for r in c.execute('SELECT * FROM accounts ORDER BY id')]

    def add_user(self, actor: str, username: str, display_name: str, password: str, role: str):
        username = validate_username(username)
        validate_password(password)
        if role not in ROLES or role == 'admin':
            raise ValueError('Create Analyst or Viewer accounts from the dashboard')
        if not isinstance(display_name, str) or not 2 <= len(display_name.strip()) <= 70:
            raise ValueError('Enter a display name (2–70 characters)')
        salt = secrets.token_bytes(24)
        with self.db() as c:
            try:
                c.execute('''INSERT INTO accounts(username,display_name,role,salt,password_hash,created_at)
                             VALUES (?,?,?,?,?,?)''', (username, display_name.strip(), role, salt, self._hash(password, salt), stamp()))
            except sqlite3.IntegrityError as e:
                raise ValueError('Username is already taken') from e
            row = c.execute('SELECT * FROM accounts WHERE username=?', (username,)).fetchone()
        self.audit('user_created', 'info', actor, f'Created {role} account: {username}')
        return public_user(row)

    def deactivate(self, actor: dict, target_id: int):
        if actor['id'] == target_id:
            raise ValueError('You cannot deactivate your own account')
        with self.lock, self.db() as c:
            target = c.execute('SELECT * FROM accounts WHERE id=?', (target_id,)).fetchone()
            if not target:
                raise KeyError('User not found')
            if target['role'] == 'admin':
                raise ValueError('Administrator account cannot be deactivated')
            c.execute('UPDATE accounts SET active=0 WHERE id=?', (target_id,))
            c.execute('DELETE FROM sessions WHERE user_id=?', (target_id,))
        self.audit('user_deactivated', 'warning', actor['username'], f'Deactivated: {target["username"]}')
        return {'ok': True}

    def change_password(self, user: dict, old: str, new: str):
        validate_password(new)
        with self.lock, self.db() as c:
            current = c.execute('SELECT salt,password_hash FROM accounts WHERE id=?', (user['id'],)).fetchone()
            if not current or not hmac.compare_digest(self._hash(old, current['salt']), current['password_hash']):
                raise PermissionError('Current password is incorrect')
            salt = secrets.token_bytes(24)
            c.execute('UPDATE accounts SET salt=?,password_hash=? WHERE id=?', (salt, self._hash(new,salt), user['id']))
            c.execute('DELETE FROM sessions WHERE user_id=?', (user['id'],))
        self.audit('password_changed', 'info', user['username'], 'Password updated; sessions revoked')
        return {'ok': True}

    def events(self, limit: int = 80) -> list[dict]:
        limit = max(1, min(200, int(limit)))
        with self.db() as c:
            return [dict(r) for r in c.execute('''SELECT id,occurred_at,category,severity,actor,description
                         FROM security_audit ORDER BY id DESC LIMIT ?''', (limit,))]


class _Connection:
    def __init__(self, path): self.path = str(path)
    def __enter__(self):
        self.c = sqlite3.connect(self.path, timeout=15)
        self.c.row_factory = sqlite3.Row
        self.c.execute('PRAGMA busy_timeout=15000')
        return self.c
    def __exit__(self, exc_type, exc, tb):
        if exc_type: self.c.rollback()
        else: self.c.commit()
        self.c.close()
