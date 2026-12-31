"""Cross-platform, advisory data-directory lock.

The running FastAPI lifespan holds the lock; a restore must acquire it before
replacing databases. The same lock file is used by CLI and server process.
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_FILES = ('smartcampus.sqlite3', 'local_telemetry.sqlite3', 'infrastructure.sqlite3', 'security.sqlite3')


def data_dir() -> Path:
    return Path(os.environ.get('CAMPUSOPS_DATA_DIR') or ROOT / 'backend' / 'data').expanduser().resolve()


def backups_dir() -> Path:
    return Path(os.environ.get('CAMPUSOPS_BACKUP_DIR') or ROOT / 'backups').expanduser().resolve()


class RuntimeLock:
    """An OS-level exclusive one-byte lock; works across processes on Windows/Linux."""
    def __init__(self, directory: Path | None = None):
        self.directory = Path(directory) if directory is not None else data_dir()
        self.handle = None

    def acquire(self):
        self.directory.mkdir(parents=True, exist_ok=True)
        handle = open(self.directory / '.campusops-running.lock', 'a+b')
        try:
            handle.seek(0, 2)
            if handle.tell() < 1:
                handle.write(b'0')
                handle.flush()
            handle.seek(0)
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (OSError, BlockingIOError) as e:
            handle.close()
            raise RuntimeError('CampusOps is running or the data folder is locked. Stop the server before restore.') from e
        self.handle = handle
        return self

    def release(self):
        if not self.handle:
            return
        handle, self.handle = self.handle, None
        try:
            handle.seek(0)
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        finally:
            handle.close()

    def __enter__(self):
        return self.acquire()

    def __exit__(self, *_):
        self.release()
