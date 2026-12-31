"""Encrypted, integrity-checked, SQLite-consistent backups and offline restore.

Never put passwords in arguments or environment variables. The encrypted file
contains account password hashes; treat the passphrase and backup as sensitive.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import secrets
import sqlite3
import tempfile
import zipfile

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .runtime import DB_FILES, RuntimeLock, backups_dir, data_dir

MAGIC = b'CAMPUSOPS7-BACKUP\x00'
MAX_TOTAL_BYTES = 256 * 1024 * 1024
MAX_ENCRYPTED_BYTES = 325 * 1024 * 1024
FORMAT = 'campusops-encrypted-sqlite-v1'


def _key(password: str, salt: bytes) -> bytes:
    if not isinstance(password, str) or len(password) < 12:
        raise ValueError('Backup passphrase must be at least 12 characters')
    return hashlib.scrypt(password.encode('utf-8'), salt=salt, n=2**14, r=8, p=1, dklen=32)


def _valid_db(filename: Path) -> bool:
    with sqlite3.connect(filename.resolve().as_uri() + '?mode=ro', uri=True, timeout=10) as con:
        result = con.execute('PRAGMA integrity_check').fetchone()
        return bool(result and result[0] == 'ok')


def _sqlite_snapshot(source: Path, destination: Path) -> None:
    # SQLite's online backup API includes committed WAL transactions safely.
    with sqlite3.connect(source.resolve().as_uri() + '?mode=ro', uri=True, timeout=20) as src:
        with sqlite3.connect(str(destination), timeout=20) as dest:
            src.backup(dest, pages=200, sleep=0.05)
            dest.execute('PRAGMA journal_mode=DELETE')
    if not _valid_db(destination):
        raise ValueError(f'Database integrity check failed for {source.name}')


def create_backup(password: str, output: str | Path | None = None, *, directory: Path | None = None) -> dict:
    directory = Path(directory) if directory is not None else data_dir()
    missing = [name for name in DB_FILES if not (directory / name).is_file()]
    if missing:
        raise ValueError('Start CampusOps at least once before backup. Missing databases: ' + ', '.join(missing))
    if sum((directory / name).stat().st_size for name in DB_FILES) > MAX_TOTAL_BYTES:
        raise ValueError('Data exceeds the 256 MiB educational backup limit; archive older history first')
    _key(password, b'0' * 16)  # validate before expensive snapshot work
    out_dir = backups_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    if output is None:
        timestamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
        output = out_dir / f'campusops-{timestamp}-{secrets.token_hex(3)}.co7bak'
    output = Path(output).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(f'Backup already exists: {output.name}')
    with tempfile.TemporaryDirectory(prefix='campusops7-snapshots-') as temp:
        temporary = Path(temp)
        records = []
        for name in DB_FILES:
            snapshot = temporary / name
            _sqlite_snapshot(directory / name, snapshot)
            data = snapshot.read_bytes()
            records.append({'name': name, 'size_bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
        manifest = {
            'format': FORMAT, 'app_version': '7.0.0',
            'created_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'databases': records,
            'notes': 'Contains private local account hashes. Sessions are revoked on restore.'
        }
        payload = io.BytesIO()
        with zipfile.ZipFile(payload, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            z.writestr('manifest.json', json.dumps(manifest, indent=2))
            for name in DB_FILES:
                z.write(temporary / name, arcname=f'db/{name}')
        plain = payload.getvalue()
        if len(plain) > MAX_TOTAL_BYTES:
            raise ValueError('Compressed archive exceeds backup size limit')
        salt, nonce = secrets.token_bytes(16), secrets.token_bytes(12)
        ciphertext = AESGCM(_key(password, salt)).encrypt(nonce, plain, MAGIC)
        staged = output.parent / ('.' + output.name + '.partial')
        try:
            with open(staged, 'xb') as f:
                f.write(MAGIC + salt + nonce + ciphertext)
                f.flush()
                os.fsync(f.fileno())
            os.replace(staged, output)
        finally:
            staged.unlink(missing_ok=True)
    try:
        if os.name != 'nt':
            output.chmod(0o600)
    except OSError:
        pass
    return {'path': str(output), 'created_utc': manifest['created_utc'], 'databases': len(DB_FILES),
            'encrypted': True, 'bytes': output.stat().st_size}


def _decode(backup: str | Path, password: str):
    backup = Path(backup).expanduser().resolve()
    if not backup.is_file():
        raise ValueError('Backup file does not exist')
    if backup.stat().st_size > MAX_ENCRYPTED_BYTES:
        raise ValueError('Backup exceeds maximum accepted size')
    raw = backup.read_bytes()
    if not raw.startswith(MAGIC) or len(raw) <= len(MAGIC) + 16 + 12 + 16:
        raise ValueError('Invalid CampusOps 7 encrypted backup format')
    pos = len(MAGIC)
    salt, nonce = raw[pos:pos+16], raw[pos+16:pos+28]
    try:
        plain = AESGCM(_key(password, salt)).decrypt(nonce, raw[pos+28:], MAGIC)
    except Exception as e:
        raise ValueError('Wrong passphrase or modified backup (authentication failed)') from e
    if len(plain) > MAX_TOTAL_BYTES:
        raise ValueError('Decrypted archive exceeds maximum accepted size')
    try:
        with zipfile.ZipFile(io.BytesIO(plain)) as z:
            allowed = {'manifest.json', *(f'db/{name}' for name in DB_FILES)}
            if set(z.namelist()) != allowed or len(z.namelist()) != len(allowed):
                raise ValueError('Backup contains unexpected or missing entries')
            if any(info.file_size > MAX_TOTAL_BYTES for info in z.infolist()):
                raise ValueError('Unreasonable backup entry size')
            manifest = json.loads(z.read('manifest.json'))
            if manifest.get('format') != FORMAT:
                raise ValueError('Unsupported backup version')
            db_records = manifest.get('databases')
            if not isinstance(db_records, list) or {r.get('name') for r in db_records} != set(DB_FILES):
                raise ValueError('Backup manifest does not contain all databases')
            blobs = {}
            for record in db_records:
                name = record['name']
                blob = z.read(f'db/{name}')
                if len(blob) != record.get('size_bytes') or hashlib.sha256(blob).hexdigest() != record.get('sha256'):
                    raise ValueError(f'Backup integrity mismatch: {name}')
                blobs[name] = blob
    except (OSError, zipfile.BadZipFile, KeyError, TypeError, json.JSONDecodeError) as e:
        raise ValueError('Archive content is invalid') from e
    with tempfile.TemporaryDirectory(prefix='campusops7-verify-') as temp:
        for name, blob in blobs.items():
            f = Path(temp) / name
            f.write_bytes(blob)
            if not _valid_db(f):
                raise ValueError(f'Embedded SQLite check failed: {name}')
    return manifest, blobs


def verify_backup(backup: str | Path, password: str) -> dict:
    manifest, _ = _decode(backup, password)
    return {'valid': True, 'created_utc': manifest['created_utc'],
            'databases': [x['name'] for x in manifest['databases']],
            'app_version': manifest.get('app_version'), 'encrypted': True}


def restore_backup(backup: str | Path, password: str, *, directory: Path | None = None,
                   safety_backup: bool = True) -> dict:
    directory = Path(directory) if directory is not None else data_dir()
    manifest, blobs = _decode(backup, password)
    directory.mkdir(parents=True, exist_ok=True)
    # Refuses to proceed while the current app process holds the lock.
    with RuntimeLock(directory):
        existing = [directory / name for name in DB_FILES if (directory / name).exists()]
        if existing and len(existing) != len(DB_FILES):
            raise ValueError('Existing installation has incomplete databases; contact administrator before restore')
        safety_file = None
        if safety_backup and existing:
            recovery_dir = backups_dir()
            recovery_dir.mkdir(parents=True, exist_ok=True)
            safety_file = create_backup(password, recovery_dir / ('pre-restore-' + secrets.token_hex(8) + '.co7bak'), directory=directory)['path']
        with tempfile.TemporaryDirectory(prefix='campusops7-restore-', dir=str(directory)) as temp:
            staged = Path(temp)
            for name, blob in blobs.items():
                target = staged / name
                target.write_bytes(blob)
                if name == 'security.sqlite3':
                    with sqlite3.connect(str(target)) as c:
                        c.execute('DELETE FROM sessions')
                        c.execute('DELETE FROM auth_attempts')
                        c.commit()
                if not _valid_db(target):
                    raise ValueError('Staged database integrity failed')
            old = {}
            try:
                # All four source files are authenticated and validated BEFORE replacements.
                for name in DB_FILES:
                    target = directory / name
                    if target.exists():
                        old[name] = target.read_bytes()
                    os.replace(staged / name, target)
                    for suffix in ('-wal','-shm'):
                        (directory / (name + suffix)).unlink(missing_ok=True)
            except OSError:
                # Best-effort rollback of interrupted rename, retained safety backup is authoritative.
                for name in DB_FILES:
                    if name in old:
                        (directory / name).write_bytes(old[name])
                raise
    return {'restored': True, 'created_utc': manifest['created_utc'],
            'sessions_revoked': True, 'safety_backup': safety_file,
            'message': 'Restart CampusOps and sign in with the restored account credentials.'}


def import_phase6_folder(source_root: str | Path, *, directory: Path | None = None) -> dict:
    """Opt-in one-time database import; destination must be uninitialized.

    Operators must first stop the Phase 6 server, since four independent DBs
    do not form a single global snapshot across a live source instance.
    """
    source_root = Path(source_root).expanduser().resolve()
    src = source_root / 'backend' / 'data' if (source_root / 'backend').is_dir() else source_root
    directory = Path(directory) if directory is not None else data_dir()
    if src.resolve() == directory.resolve():
        raise ValueError('Source and destination data directories must differ')
    for name in DB_FILES:
        if not (src / name).is_file():
            raise ValueError(f'Source is not a complete Phase 6 data folder: missing {name}')
    directory.mkdir(parents=True, exist_ok=True)
    with RuntimeLock(directory):
        if any((directory / name).exists() for name in DB_FILES):
            raise ValueError('Import requires a fresh Phase 7 data folder; no existing databases may be overwritten')
        with tempfile.TemporaryDirectory(prefix='campusops6-import-', dir=str(directory)) as temp:
            staged = Path(temp)
            for name in DB_FILES:
                _sqlite_snapshot(src / name, staged / name)
            with sqlite3.connect(str(staged / 'security.sqlite3')) as c:
                c.execute('DELETE FROM sessions')
                c.execute('DELETE FROM auth_attempts')
                c.commit()
            created = []
            try:
                for name in DB_FILES:
                    target = directory / name
                    os.replace(staged / name, target)
                    created.append(target)
            except OSError:
                for f in created:
                    f.unlink(missing_ok=True)
                raise
    return {'imported': True, 'databases': list(DB_FILES), 'sessions_revoked': True,
            'message': 'Run Phase 7 launcher and sign in with your existing Phase 6 username/password.'}
