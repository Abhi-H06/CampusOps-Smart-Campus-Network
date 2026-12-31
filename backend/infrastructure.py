"""CampusOps Phase 5: explicit opt-in checks of named, authorized private-IP devices.

NO auto-discovery, network sweeps, packet capture, DNS resolution or SNMP writes.
ICMP is a single echo request. Optional SNMPv3 is authenticated+encrypted read-only GET.
"""
from __future__ import annotations

import asyncio
from contextlib import contextmanager
import csv
from datetime import datetime, timezone
import io
import ipaddress
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import threading
import time

DEFAULT_DB = Path(os.environ.get('CAMPUSOPS_DATA_DIR') or Path(__file__).resolve().parent / 'data') / 'infrastructure.sqlite3'
ALLOWED = tuple(ipaddress.ip_network(v) for v in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', '127.0.0.0/8'))
KINDS = {'router', 'switch', 'access-point', 'server', 'other'}
METHODS = {'icmp', 'snmpv3'}
MAX_TARGETS = 8
POLL_SECONDS = 30
PING_RE = re.compile(r'(?:time|tempo)\s*[=<]\s*([0-9]+(?:[.,][0-9]+)?)\s*ms', re.I)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def valid_ip(value: str) -> str:
    """No arbitrary Internet endpoints, hostnames, broadcast/multicast or CIDR inputs."""
    if not isinstance(value, str) or not value or value.strip() != value:
        raise ValueError('Enter a private IPv4 address such as 192.168.1.1')
    try:
        a = ipaddress.IPv4Address(value)
    except (ipaddress.AddressValueError, TypeError) as error:
        raise ValueError('Use a numeric private IPv4 address, not a hostname or CIDR range') from error
    if not any(a in cidr for cidr in ALLOWED):
        raise ValueError('Only explicitly authorized private IPv4 or 127.0.0.1 targets are supported')
    if a.is_multicast or a.is_unspecified or int(a) & 255 == 255 or a == ipaddress.IPv4Address('127.255.255.255'):
        raise ValueError('That IP address cannot be used as a monitoring target')
    return str(a)


def ping_once(ip: str) -> dict:
    """Non-shell ping of ONE user-registered IP. No network enumeration."""
    ip = valid_ip(ip)
    windows = sys.platform.startswith('win')
    args = ['ping', '-n', '1', '-w', '1200', ip] if windows else ['ping', '-n', '-c', '1', '-W', '1', ip]
    try:
        result = subprocess.run(args, capture_output=True, text=True, errors='replace', timeout=3.0, check=False,
                                stdin=subprocess.DEVNULL)
        if result.returncode != 0:
            return {'result': 'no_reply', 'latency_ms': None, 'detail': 'No ICMP echo reply; firewalls may block ping',
                    'sys_name': None, 'sys_uptime': None}
        match = PING_RE.search(result.stdout)
        ms = float(match.group(1).replace(',', '.')) if match else None
        return {'result': 'reachable', 'latency_ms': ms,
                'detail': 'Single ICMP echo reply received', 'sys_name': None, 'sys_uptime': None}
    except (OSError, subprocess.TimeoutExpired):
        return {'result': 'unavailable', 'latency_ms': None, 'detail': 'OS ping command unavailable or timed out',
                'sys_name': None, 'sys_uptime': None}


def snmp_ready() -> bool:
    return bool(os.getenv('CAMPUSOPS_SNMP_USER') and os.getenv('CAMPUSOPS_SNMP_AUTH_PASS') and
                os.getenv('CAMPUSOPS_SNMP_PRIV_PASS'))


async def _snmp_get(ip: str) -> dict:
    """GET two standard, fixed OIDs; no arbitrary OID, SET, WALK or v2c fallback."""
    from pysnmp.hlapi.v3arch.asyncio import (SnmpEngine, UsmUserData, UdpTransportTarget,
                                             ContextData, ObjectType, ObjectIdentity, get_cmd,
                                             usmHMAC192SHA256AuthProtocol, usmAesCfb128Protocol)
    engine = SnmpEngine()
    try:
        user = UsmUserData(os.environ['CAMPUSOPS_SNMP_USER'],
                           authKey=os.environ['CAMPUSOPS_SNMP_AUTH_PASS'],
                           privKey=os.environ['CAMPUSOPS_SNMP_PRIV_PASS'],
                           authProtocol=usmHMAC192SHA256AuthProtocol,
                           privProtocol=usmAesCfb128Protocol)
        result = await get_cmd(engine, user, await UdpTransportTarget.create((ip, 161), timeout=1, retries=0),
                               ContextData(),
                               ObjectType(ObjectIdentity('1.3.6.1.2.1.1.5.0')),  # sysName.0
                               ObjectType(ObjectIdentity('1.3.6.1.2.1.1.3.0')))  # sysUpTime.0
        err, status, _, bindings = result
        if err or status:
            return {'result': 'no_reply', 'latency_ms': None,
                    'detail': 'No valid SNMPv3 response; check device access, credentials and UDP 161',
                    'sys_name': None, 'sys_uptime': None}
        names = [str(row[1])[:120] for row in bindings]
        return {'result': 'reachable', 'latency_ms': None, 'detail': 'Authenticated SNMPv3 read-only GET succeeded',
                'sys_name': names[0] if names else None, 'sys_uptime': names[1] if len(names) > 1 else None}
    finally:
        engine.close_dispatcher()


def snmp_once(ip: str) -> dict:
    valid_ip(ip)
    if not snmp_ready():
        return {'result': 'not_configured', 'latency_ms': None,
                'detail': 'Set SNMPv3 environment credentials first; no request sent',
                'sys_name': None, 'sys_uptime': None}
    try:
        return asyncio.run(asyncio.wait_for(_snmp_get(ip), timeout=4.0))
    except (ImportError, ModuleNotFoundError):
        return {'result': 'not_configured', 'latency_ms': None,
                'detail': 'Optional PySNMP dependency not installed; no request sent',
                'sys_name': None, 'sys_uptime': None}
    except Exception:
        # Never echo library errors that could embed credential material.
        return {'result': 'no_reply', 'latency_ms': None,
                'detail': 'SNMPv3 request failed; check read-only user, firewall and supported SHA-256/AES-128',
                'sys_name': None, 'sys_uptime': None}


class InfrastructureMonitor:
    def __init__(self, db_path: str | Path = DEFAULT_DB, ping=ping_once, snmp=snmp_once,
                 interval: int = POLL_SECONDS, monotonic=time.monotonic):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.ping = ping
        self.snmp = snmp
        self.interval = interval
        self.clock = monotonic
        self.lock = threading.RLock()
        self.stop_event = threading.Event()
        self.worker: threading.Thread | None = None
        self.error = None
        self.last_check = {}
        self._setup()

    @contextmanager
    def db(self):
        con = sqlite3.connect(str(self.db_path), timeout=15)
        con.row_factory = sqlite3.Row
        try:
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    def _setup(self):
        with self.db() as c:
            c.execute('PRAGMA journal_mode=WAL')
            c.executescript('''
                CREATE TABLE IF NOT EXISTS infra_targets (
                  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
                  ip TEXT NOT NULL UNIQUE, kind TEXT NOT NULL, method TEXT NOT NULL,
                  enabled INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL,
                  last_check_at TEXT, last_result TEXT DEFAULT 'pending',
                  last_latency_ms REAL, last_detail TEXT,
                  sys_name TEXT, sys_uptime TEXT, consecutive_fails INTEGER NOT NULL DEFAULT 0);
                CREATE TABLE IF NOT EXISTS infra_checks (
                  id INTEGER PRIMARY KEY AUTOINCREMENT, target_id INTEGER NOT NULL,
                  recorded_at TEXT NOT NULL, result TEXT NOT NULL,
                  latency_ms REAL, detail TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS infra_checks_target ON infra_checks(target_id,id DESC);
                CREATE TABLE IF NOT EXISTS infra_alerts (
                  id INTEGER PRIMARY KEY AUTOINCREMENT, target_id INTEGER NOT NULL,
                  created_at TEXT NOT NULL, title TEXT NOT NULL,
                  detail TEXT NOT NULL, acknowledged_at TEXT, resolved_at TEXT);
            ''')
            # After process crash, a former open event is not proof of a current outage.
            c.execute("UPDATE infra_alerts SET resolved_at=? WHERE resolved_at IS NULL", (utc_now(),))

    def add_target(self, name: str, ip: str, kind: str, method: str, authorized: bool) -> dict:
        if authorized is not True:
            raise ValueError('Confirm that you own or have permission to monitor this exact device')
        ip = valid_ip(ip)
        if not isinstance(name, str) or not 2 <= len(name.strip()) <= 60:
            raise ValueError('Device name must be 2 to 60 characters')
        if kind not in KINDS or method not in METHODS:
            raise ValueError('Unsupported device type or monitoring method')
        with self.lock:
            with self.db() as c:
                if c.execute('SELECT COUNT(*) FROM infra_targets').fetchone()[0] >= MAX_TARGETS:
                    raise ValueError('Maximum 8 manually authorized targets in this local prototype')
                try:
                    cur = c.execute('''INSERT INTO infra_targets
                        (name,ip,kind,method,enabled,created_at,last_result)
                        VALUES (?,?,?,?,1,?,?)''', (name.strip(), ip, kind, method, utc_now(), 'pending'))
                except sqlite3.IntegrityError as error:
                    raise ValueError('This IP address is already configured') from error
                return {'id': cur.lastrowid, 'name': name.strip(), 'ip': ip, 'kind': kind, 'method': method,
                        'enabled': True, 'last_result': 'pending'}

    def remove_target(self, target_id: int) -> dict:
        with self.lock:
            with self.db() as c:
                if not c.execute('SELECT id FROM infra_targets WHERE id=?', (target_id,)).fetchone():
                    raise KeyError('Device not found')
                c.execute('DELETE FROM infra_targets WHERE id=?', (target_id,))
                c.execute('DELETE FROM infra_checks WHERE target_id=?', (target_id,))
                c.execute('DELETE FROM infra_alerts WHERE target_id=?', (target_id,))
                self.last_check.pop(target_id, None)
                return {'ok': True}

    def set_enabled(self, target_id: int, enabled: bool) -> dict:
        if type(enabled) is not bool:
            raise ValueError('enabled must be true or false')
        with self.lock:
            with self.db() as c:
                if not c.execute('SELECT id FROM infra_targets WHERE id=?', (target_id,)).fetchone():
                    raise KeyError('Device not found')
                c.execute('UPDATE infra_targets SET enabled=?, last_result=? WHERE id=?',
                          (int(enabled), 'pending' if enabled else 'paused', target_id))
                if not enabled:
                    c.execute('UPDATE infra_alerts SET resolved_at=? WHERE target_id=? AND resolved_at IS NULL',
                              (utc_now(), target_id))
                self.last_check.pop(target_id, None)
                return {'ok': True, 'enabled': enabled}

    def _run_target(self, row, bypass=False) -> dict:
        target_id = int(row['id'])
        with self.lock:
            if not row['enabled']:
                return {'id': target_id, 'result': 'paused'}
            now = float(self.clock())
            if not bypass and now - self.last_check.get(target_id, -1e12) < 8:
                return {'id': target_id, 'result': 'rate_limited', 'detail': 'Wait before checking again'}
            self.last_check[target_id] = now
        runner = self.ping if row['method'] == 'icmp' else self.snmp
        try:
            probe = runner(row['ip'])
        except Exception:
            probe = {'result': 'unavailable', 'detail': 'Probe could not run', 'latency_ms': None,
                     'sys_name': None, 'sys_uptime': None}
        result = probe.get('result')
        if result not in ('reachable', 'no_reply', 'unavailable', 'not_configured'):
            result = 'unavailable'
        now_iso = utc_now()
        with self.lock:
            with self.db() as c:
                # Check that target still exists and isn't paused while probe ran.
                current = c.execute('SELECT enabled,consecutive_fails,name FROM infra_targets WHERE id=?',
                                    (target_id,)).fetchone()
                if not current or not current['enabled']:
                    return {'id': target_id, 'result': 'paused'}
                fails = current['consecutive_fails'] + 1 if result == 'no_reply' else 0
                detail = str(probe.get('detail') or '')[:180]
                c.execute('''UPDATE infra_targets SET last_check_at=?, last_result=?,
                    last_latency_ms=?,last_detail=?,sys_name=?,sys_uptime=?,consecutive_fails=? WHERE id=?''',
                          (now_iso, result, probe.get('latency_ms'), detail,
                           probe.get('sys_name'), probe.get('sys_uptime'), fails, target_id))
                c.execute('''INSERT INTO infra_checks(target_id,recorded_at,result,latency_ms,detail)
                             VALUES(?,?,?,?,?)''', (target_id, now_iso, result, probe.get('latency_ms'), detail))
                c.execute('DELETE FROM infra_checks WHERE id NOT IN (SELECT id FROM infra_checks ORDER BY id DESC LIMIT 10000)')
                open_alert = c.execute('''SELECT id FROM infra_alerts WHERE target_id=? AND resolved_at IS NULL
                                          ORDER BY id DESC LIMIT 1''', (target_id,)).fetchone()
                if result == 'no_reply' and fails >= 2 and not open_alert:
                    c.execute('''INSERT INTO infra_alerts(target_id,created_at,title,detail)
                                 VALUES(?,?,?,?)''', (target_id, now_iso,
                                    'Repeated check failure', f'{current["name"]}: two or more checks received no reply; this is not proof that the device is offline.'))
                elif result == 'reachable' and open_alert:
                    c.execute('UPDATE infra_alerts SET resolved_at=? WHERE id=?', (now_iso, open_alert['id']))
        return {'id': target_id, 'result': result, 'latency_ms': probe.get('latency_ms'), 'detail': detail}

    def check_target(self, target_id: int) -> dict:
        with self.db() as c:
            row = c.execute('SELECT * FROM infra_targets WHERE id=?', (target_id,)).fetchone()
        if row is None:
            raise KeyError('Target not found')
        return self._run_target(row)

    def run_cycle(self):
        with self.db() as c:
            targets = c.execute('SELECT * FROM infra_targets WHERE enabled=1 ORDER BY id LIMIT ?',
                                (MAX_TARGETS,)).fetchall()
        for row in targets:
            if self.stop_event.is_set():
                break
            self._run_target(row)

    def _loop(self):
        while not self.stop_event.is_set():
            start = self.clock()
            try:
                self.run_cycle()
                self.error = None
            except Exception:
                self.error = 'Collector loop error (check the application logs)'
            self.stop_event.wait(max(2.0, self.interval - (self.clock() - start)))

    def start(self):
        if self.worker is None or not self.worker.is_alive():
            self.stop_event.clear()
            self.worker = threading.Thread(target=self._loop, daemon=True, name='infra-monitor')
            self.worker.start()

    def stop(self):
        self.stop_event.set()
        if self.worker:
            self.worker.join(timeout=5)

    def status(self, target_id: int | None = None) -> dict:
        with self.db() as c:
            targets = [dict(x) for x in c.execute('SELECT * FROM infra_targets ORDER BY id').fetchall()]
            alerts = [dict(x) for x in c.execute('''SELECT a.*,t.name,t.ip FROM infra_alerts a
                JOIN infra_targets t ON t.id=a.target_id ORDER BY a.id DESC LIMIT 100''').fetchall()]
            checks = [dict(x) for x in c.execute('''SELECT recorded_at,result,latency_ms,detail
                           FROM infra_checks WHERE target_id=? ORDER BY id DESC LIMIT 80''', (target_id,)).fetchall()] if target_id else []
        for t in targets:
            t['enabled'] = bool(t['enabled'])
            t['source'] = 'authorized-device'   # never mix with local-PC or virtual campus labels
        return {'source': 'approved private IPv4 targets', 'max_targets': MAX_TARGETS,
                'interval_seconds': self.interval, 'targets': targets, 'alerts': alerts,
                'history': list(reversed(checks)),
                'summary': {'total': len(targets), 'responding': sum(x['last_result']=='reachable' for x in targets),
                            'no_reply': sum(x['last_result']=='no_reply' for x in targets),
                            'active_alerts': sum(a['resolved_at'] is None for a in alerts)},
                'snmp': {'configured': snmp_ready(), 'available': self._snmp_installed()},
                'error': self.error}

    @staticmethod
    def _snmp_installed() -> bool:
        import importlib.util
        return importlib.util.find_spec('pysnmp') is not None

    def acknowledge(self, alert_id: int) -> dict:
        with self.db() as c:
            row = c.execute('SELECT id FROM infra_alerts WHERE id=?', (alert_id,)).fetchone()
            if not row:
                raise KeyError('Alert not found')
            c.execute('UPDATE infra_alerts SET acknowledged_at=COALESCE(acknowledged_at,?) WHERE id=?',
                      (utc_now(), alert_id))
        return {'ok': True}

    def csv_export(self) -> str:
        with self.db() as c:
            rows = c.execute('''SELECT t.name,t.ip,t.method,c.recorded_at,c.result,c.latency_ms,c.detail
                               FROM infra_checks c JOIN infra_targets t ON t.id=c.target_id
                               ORDER BY c.id DESC LIMIT 10000''').fetchall()
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(['name', 'private_ipv4', 'method', 'timestamp_utc', 'result', 'latency_ms', 'detail'])
        for row in rows:
            w.writerow(list(row))
        return out.getvalue()
