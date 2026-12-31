"""CampusOps 7 offline management: python -m ops.manage --help."""
from __future__ import annotations

import argparse
import getpass
import json
from pathlib import Path
import sys

from .backup import create_backup, restore_backup, verify_backup, import_phase6_folder
from .diagnostics import get_status


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description='CampusOps 7.0 local maintenance tools')
    sub = parser.add_subparsers(dest='command', required=True)
    backup = sub.add_parser('backup', help='Create AES-256-GCM encrypted, SQLite-safe backup')
    backup.add_argument('--output', type=Path, help='Destination .co7bak path (default: backups/)')
    check = sub.add_parser('verify', help='Verify password, integrity, and SQLite checks')
    check.add_argument('file', type=Path)
    restore = sub.add_parser('restore', help='Restore backup with server stopped, revoke sessions')
    restore.add_argument('file', type=Path)
    restore.add_argument('--yes', action='store_true', help='Skip the interactive RESTORE text confirmation')
    migrate = sub.add_parser('import-phase6', help='Import existing Phase 6 SQLite files into a new Phase 7 folder')
    migrate.add_argument('folder', type=Path, help='Extracted Phase 6 project folder (server must be stopped)')
    doctor = sub.add_parser('doctor', help='Print local status, backup count and data integrity')
    doctor.add_argument('--json', action='store_true', help='Machine-readable JSON output')
    args = parser.parse_args(argv)
    try:
        if args.command == 'doctor':
            status = get_status(deep=True)
            if args.json:
                print(json.dumps(status, indent=2))
            else:
                print('CampusOps 7.0 | Local deployment check')
                print('Python:', status['python'], '| Platform:', status['platform'])
                for db in status['databases']:
                    print(f"  {db['name']}: {'OK' if db['exists'] and db.get('integrity') == 'ok' else 'CHECK'} ({db['size_bytes']:,} bytes)")
                print('Encrypted backup files:', status['backup_count'])
                for problem in status['warnings']:
                    print('  -', problem)
                print('Public deployment: NOT SUPPORTED. Bind only to localhost.')
            return 0 if all(r['exists'] and r.get('integrity') == 'ok' for r in status['databases']) else 1
        if args.command == 'import-phase6':
            if input('Both old and new servers must be stopped. Type IMPORT to continue: ').strip() != 'IMPORT':
                print('Cancelled: no changes made.')
                return 1
            result = import_phase6_folder(args.folder)
            print('Imported', len(result['databases']), 'databases; existing sessions revoked.')
            print('Sign in using your Phase 6 administrator credentials.')
            return 0
        if args.command == 'backup':
            print('Backups are encrypted and contain sensitive account database records.')
            password = getpass.getpass('New backup passphrase (12+ characters): ')
            repeat = getpass.getpass('Confirm passphrase: ')
            if password != repeat:
                raise ValueError('Passphrases do not match')
            result = create_backup(password, args.output)
            print('Encrypted backup saved:', result['path'])
            print('Keep your passphrase safe; there is NO password recovery.')
            return 0
        if args.command == 'verify':
            password = getpass.getpass('Backup passphrase: ')
            result = verify_backup(args.file, password)
            print('VALID encrypted backup:', args.file.name)
            print('Created:', result['created_utc'], '| Databases:', len(result['databases']))
            return 0
        if args.command == 'restore':
            print('IMPORTANT: STOP the CampusOps server before restoring.')
            print('The existing databases will be replaced and all active sessions revoked.')
            if not args.yes and input('Type RESTORE to continue: ').strip() != 'RESTORE':
                print('Cancelled: no changes made.')
                return 1
            password = getpass.getpass('Backup passphrase: ')
            result = restore_backup(args.file, password)
            print('Restore completed. All sessions revoked.')
            if result['safety_backup']:
                print('Encrypted pre-restore safety backup:', result['safety_backup'])
            print('Restart the launcher and sign in using the restored account credentials.')
            return 0
    except (ValueError, OSError, RuntimeError, FileExistsError) as error:
        print('ERROR:', error, file=sys.stderr)
        return 2
    return 2


if __name__ == '__main__':
    raise SystemExit(main())
