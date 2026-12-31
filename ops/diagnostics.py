"""Redacted local operational health report. Never exposes stored credentials."""
from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import platform
import shutil
import sqlite3
import sys

from .runtime import DB_FILES, backups_dir, data_dir


def get_status(*, directory: Path | None = None, backup_directory: Path | None = None, deep: bool = False) -> dict:
    directory = Path(directory) if directory is not None else data_dir()
    backup_directory = Path(backup_directory) if backup_directory is not None else backups_dir()
    records = []
    problems = []
    for name in DB_FILES:
        path = directory / name
        entry = {'name': name, 'exists': path.is_file(), 'size_bytes': path.stat().st_size if path.is_file() else 0}
        if deep and path.is_file():
            try:
                with sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=5) as c:
                    entry['integrity'] = c.execute('PRAGMA quick_check').fetchone()[0]
            except sqlite3.Error:
                entry['integrity'] = 'error'
            if entry['integrity'] != 'ok':
                problems.append(f'Database check failed: {name}')
        if not entry['exists']:
            problems.append(f'Missing data store: {name}. Start the app to initialize it.')
        records.append(entry)
    try:
        volume = shutil.disk_usage(directory if directory.exists() else directory.parent)
        free_bytes = volume.free
    except OSError:
        free_bytes = None
    if free_bytes is not None and free_bytes < 100 * 1024 * 1024:
        problems.append('Less than 100 MB free on the data volume')
    archives = sorted((f for f in backup_directory.glob('*.co7bak') if f.is_file()),
                      key=lambda f: f.stat().st_mtime, reverse=True) if backup_directory.is_dir() else []
    if not archives:
        problems.append('No encrypted backups yet. Run BACKUP_WINDOWS.bat.')
    mode = os.getenv('CAMPUSOPS_DEPLOYMENT_MODE', 'windows-local')
    return {
        'version': '7.0.0', 'mode': mode, 'localhost_only': True,
        'generated_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'python': platform.python_version(), 'platform': platform.system(),
        'database_count': sum(1 for r in records if r['exists']),
        'databases': records, 'free_bytes': free_bytes,
        'backup_count': len(archives),
        'latest_backup_utc': datetime.fromtimestamp(archives[0].stat().st_mtime, timezone.utc).isoformat(timespec='seconds') if archives else None,
        'backups_encrypted': True, 'backup_restore_cli_only': True,
        'checks': [
            {'name': 'Loopback-bound UI', 'status': 'configured', 'detail': 'Windows launcher binds 127.0.0.1 only'},
            {'name': 'Session and role enforcement', 'status': 'configured', 'detail': 'Protected API routes, HttpOnly cookie, CSRF, RBAC'},
            {'name': 'Response headers', 'status': 'configured', 'detail': 'CSP, frame and MIME protections'},
            {'name': 'Recovery', 'status': 'configured', 'detail': 'AES-256-GCM backup and offline verified restore'},
        ],
        'warnings': problems,
        'limitations': ['Local prototype, not audited for public deployment',
                        'Docker sees container network counters, not the Windows host adapter',
                        'Network anomalies are not confirmed security attacks'],
    }
