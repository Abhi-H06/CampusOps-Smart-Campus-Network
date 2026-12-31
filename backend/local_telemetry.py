"""Read-only, on-device network-interface telemetry using psutil.

No scans, pings, packet capture, network requests or privileged OS calls.
Counters describe THIS computer, not campus network devices or internet speed.
"""
from __future__ import annotations

import csv
import io
import math
import os
import socket
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psutil

DEFAULT_DB = Path(os.environ.get('CAMPUSOPS_DATA_DIR') or Path(__file__).resolve().parent / 'data') / 'local_telemetry.sqlite3'
WINDOWS = {'5m': 300, '15m': 900, '1h': 3600, '6h': 21600}
SAMPLE_INTERVAL_SECONDS = 2.0
MAX_STORED_SAMPLES = 24000


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _num(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _virtual_adapter(name: str) -> bool:
    lower = name.lower()
    tokens = ('loopback', 'pseudo', 'isatap', 'teredo', 'virtual', 'vmware',
              'vbox', 'hyper-v', 'vethernet', 'docker', 'wsl', 'tunnel', 'tap-',
              'npcap', 'bluetooth', 'bridge', 'tailscale', 'zerotier')
    return lower == 'lo' or any(token in lower for token in tokens)


class LocalTelemetry:
    """Threaded collector with deterministic, injectable provider for unit tests."""

    def __init__(self, db_path: str | Path = DEFAULT_DB, provider=None, clock=None,
                 interval: float = SAMPLE_INTERVAL_SECONDS):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.provider = provider or psutil
        self.clock = clock or time.monotonic
        self.interval = float(interval)
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._worker: threading.Thread | None = None
        self._prev: dict[str, dict] = {}
        self._latest: list[dict] = []
        self._last_poll = 0.0
        self._error = ''
        self._auto_adapter: str | None = None
        self._started_at = timestamp()
        self._cycles = 0
        self.on_sample = None  # optional, read-only Phase 4 observer callback
        self._observer_error = ''
        self._setup()

    @contextmanager
    def _db(self):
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
        with self._db() as con:
            con.execute('PRAGMA journal_mode=WAL')
            con.executescript('''
                CREATE TABLE IF NOT EXISTS local_config (
                    key TEXT PRIMARY KEY, value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS local_samples (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    recorded_unix REAL NOT NULL,
                    recorded_at TEXT NOT NULL,
                    adapter TEXT NOT NULL,
                    is_up INTEGER NOT NULL,
                    download_mbps REAL NOT NULL,
                    upload_mbps REAL NOT NULL,
                    download_pps REAL NOT NULL,
                    upload_pps REAL NOT NULL,
                    bytes_received INTEGER NOT NULL,
                    bytes_sent INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_local_adapter_time
                    ON local_samples(adapter, recorded_unix);
            ''')
            con.execute("INSERT OR IGNORE INTO local_config(key,value) VALUES ('adapter','auto')")

    def _selection(self) -> str:
        with self._db() as con:
            row = con.execute("SELECT value FROM local_config WHERE key='adapter'").fetchone()
        return row['value'] if row else 'auto'

    def set_adapter(self, adapter: str):
        if not isinstance(adapter, str) or not adapter or len(adapter) > 180:
            raise ValueError('Choose a valid adapter name or auto')
        with self._lock:
            if adapter != 'auto' and adapter not in {r['name'] for r in self._latest}:
                raise ValueError('Unknown local adapter. Refresh and choose an available adapter.')
            with self._db() as con:
                con.execute("UPDATE local_config SET value=? WHERE key='adapter'", (adapter,))
            return {'selection': adapter, 'message': 'Adapter preference saved locally'}

    def _recommend(self, adapters: list[dict]) -> str | None:
        available = [a for a in adapters if a['is_up'] and not a['is_loopback']]
        if not available:
            self._auto_adapter = None
            return None
        available.sort(key=lambda a: (
            a['is_virtual'],
            not any(k in a['name'].lower() for k in ('wi-fi', 'wifi', 'wlan', 'ethernet', 'eth', 'enp')),
            -float(a['speed_mbps'] or 0),
            a['name'].lower()))
        best = available[0]
        previous = next((a for a in available if a['name'] == self._auto_adapter), None)
        # Keep an existing active physical adapter to avoid needless switching,
        # but prefer a newly activated physical adapter over a virtual one.
        self._auto_adapter = (previous['name'] if previous and
                              (not previous['is_virtual'] or best['is_virtual'])
                              else best['name'])
        return self._auto_adapter

    def collect_once(self, force: bool = False) -> bool:
        """Capture interface counters; return whether a new poll was performed."""
        with self._lock:
            t = float(self.clock())
            if not force and self._last_poll and t - self._last_poll < self.interval * .7:
                return False
            try:
                counters = self.provider.net_io_counters(pernic=True) or {}
                stats = self.provider.net_if_stats() or {}
                addresses = self.provider.net_if_addrs() or {}
                result: list[dict] = []
                recorded = timestamp()
                for name, raw in counters.items():
                    inf = stats.get(name)
                    is_up = bool(getattr(inf, 'isup', False))
                    speed = _num(getattr(inf, 'speed', 0))
                    speed = speed if speed > 0 else None
                    ip4 = next((x.address for x in addresses.get(name, [])
                                if x.family == socket.AF_INET), None)
                    recv = _num(getattr(raw, 'bytes_recv', 0))
                    sent = _num(getattr(raw, 'bytes_sent', 0))
                    packets_recv = _num(getattr(raw, 'packets_recv', 0))
                    packets_sent = _num(getattr(raw, 'packets_sent', 0))
                    prev = self._prev.get(name)
                    valid = (prev is not None and t > prev['t'] + .05 and
                             recv >= prev['recv'] and sent >= prev['sent'] and
                             packets_recv >= prev['packets_recv'] and
                             packets_sent >= prev['packets_sent'])
                    dt = t - prev['t'] if valid else 0.0
                    rx_mbps = round((recv - prev['recv']) * 8 / dt / 1_000_000, 4) if valid else 0.0
                    tx_mbps = round((sent - prev['sent']) * 8 / dt / 1_000_000, 4) if valid else 0.0
                    rx_pps = round((packets_recv - prev['packets_recv']) / dt, 1) if valid else 0.0
                    tx_pps = round((packets_sent - prev['packets_sent']) / dt, 1) if valid else 0.0
                    self._prev[name] = dict(t=t, recv=recv, sent=sent,
                                            packets_recv=packets_recv, packets_sent=packets_sent)
                    is_loopback = name.lower() == 'lo' or 'loopback' in name.lower() or ip4 == '127.0.0.1'
                    utilization = (round((rx_mbps + tx_mbps) / speed * 100, 2)
                                   if is_up and speed else None)
                    result.append({
                        'name': name, 'is_up': is_up, 'is_loopback': is_loopback,
                        'is_virtual': _virtual_adapter(name), 'ipv4': ip4,
                        'speed_mbps': speed, 'mtu': _num(getattr(inf, 'mtu', 0)) or None,
                        'download_mbps': rx_mbps if is_up else 0.0,
                        'upload_mbps': tx_mbps if is_up else 0.0,
                        'download_pps': rx_pps if is_up else 0.0,
                        'upload_pps': tx_pps if is_up else 0.0,
                        'bytes_received': recv, 'bytes_sent': sent,
                        'packets_received': packets_recv, 'packets_sent': packets_sent,
                        'errors_in': _num(getattr(raw, 'errin', 0)),
                        'errors_out': _num(getattr(raw, 'errout', 0)),
                        'drops_in': _num(getattr(raw, 'dropin', 0)),
                        'drops_out': _num(getattr(raw, 'dropout', 0)),
                        'link_utilization_pct': utilization,
                        'rate_ready': bool(valid and is_up), 'sampled_at': recorded
                    })
                self._latest = result
                self._last_poll = t
                self._error = '' if result else 'No network adapters were reported by the operating system.'
                self._cycles += 1
                # Store valid samples for any usable adapter. Keep virtual adapters
                # available in history if the user intentionally selects one.
                rows = [r for r in result if r['rate_ready']]
                if rows:
                    unix = time.time()
                    with self._db() as con:
                        con.executemany('''
                            INSERT INTO local_samples(recorded_unix,recorded_at,adapter,is_up,
                              download_mbps,upload_mbps,download_pps,upload_pps,bytes_received,bytes_sent)
                            VALUES(?,?,?,?,?,?,?,?,?,?)''', [
                                (unix, recorded, a['name'], int(a['is_up']),
                                 a['download_mbps'], a['upload_mbps'], a['download_pps'],
                                 a['upload_pps'], a['bytes_received'], a['bytes_sent'])
                                for a in rows
                            ])
                        if self._cycles % 25 == 0:
                            con.execute('''DELETE FROM local_samples WHERE id NOT IN
                              (SELECT id FROM local_samples ORDER BY id DESC LIMIT ?)''',
                              (MAX_STORED_SAMPLES,))
                # Feed the exact OS-counter snapshot to Phase 4. Never create
                # fabricated rate samples or run network probes for detection.
                # Observer errors cannot stop the real counter collector.
                if self.on_sample is not None:
                    try:
                        preference = self._selection()
                        selected = self._selected(preference, result)
                        self.on_sample([dict(a) for a in result], selected, preference)
                        self._observer_error = ''
                    except Exception as observer_exc:
                        self._observer_error = f'{type(observer_exc).__name__}: {observer_exc}'
                return True
            except Exception as exc:
                self._error = f'Unable to read OS interface counters: {type(exc).__name__}: {exc}'
                self._last_poll = t
                return False

    def start(self):
        with self._lock:
            if self._worker and self._worker.is_alive():
                return
            self._stop.clear()
            self.collect_once(force=True)
            self._worker = threading.Thread(target=self._loop, daemon=True,
                                            name='campusops-local-collector')
            self._worker.start()

    def _loop(self):
        while not self._stop.wait(self.interval):
            self.collect_once(force=True)

    def stop(self):
        self._stop.set()
        thread = self._worker
        if thread and thread.is_alive():
            thread.join(timeout=self.interval + 1)
        self._worker = None

    def _selected(self, selection: str, adapters: list[dict]) -> str | None:
        if selection != 'auto':
            return selection if any(a['name'] == selection for a in adapters) else None
        return self._recommend(adapters)

    def status(self, window: str = '15m') -> dict:
        if window not in WINDOWS:
            raise ValueError('Window must be 5m, 15m, 1h, or 6h')
        with self._lock:
            adapters = [dict(x) for x in self._latest]
            selected_pref = self._selection()
            selected = self._selected(selected_pref, adapters)
            current = next((x for x in adapters if x['name'] == selected), None)
            window_seconds = WINDOWS[window]
            history = []
            if selected:
                with self._db() as con:
                    records = con.execute('''
                        SELECT recorded_at,recorded_unix,download_mbps,upload_mbps,
                        download_pps,upload_pps,is_up FROM local_samples
                        WHERE adapter=? AND recorded_unix>=?
                        ORDER BY recorded_unix DESC,id DESC LIMIT 13000''',
                        (selected, time.time() - window_seconds)).fetchall()
                records = list(reversed(records))
                stride = max(1, math.ceil(len(records) / 240))
                history = [dict(r) for r in records[::stride]]
                if records and history[-1]['recorded_unix'] != records[-1]['recorded_unix']:
                    history.append(dict(records[-1]))
            for adapter in adapters:
                adapter['selected'] = adapter['name'] == selected
            adapters.sort(key=lambda x: (not x['selected'], not x['is_up'], x['is_virtual'], x['name'].lower()))
            return {
                'mode': 'REAL LOCAL DEVICE COUNTERS',
                'origin': 'this_computer',
                'data_source': 'psutil / operating system network interface counters',
                'no_scanning': True,
                'sample_interval_seconds': self.interval,
                'collector_running': bool(self._worker and self._worker.is_alive()),
                'started_at': self._started_at,
                'sampled_at': current['sampled_at'] if current else None,
                'selection': selected_pref,
                'selected_adapter': selected,
                'current': current,
                'adapters': adapters,
                'history': history,
                'history_window': window,
                'error': self._error if selected_pref == 'auto' else
                         (self._error or ('' if selected else f'Selected adapter {selected_pref} is unavailable.')),
            }

    def export_csv(self, window: str = '6h') -> str:
        if window not in WINDOWS:
            raise ValueError('Invalid history window')
        with self._lock:
            selected = self._selected(self._selection(), self._latest)
            rows = []
            if selected:
                with self._db() as con:
                    rows = con.execute('''SELECT recorded_at,adapter,download_mbps,upload_mbps,
                          download_pps,upload_pps,bytes_received,bytes_sent,is_up
                        FROM local_samples WHERE adapter=? AND recorded_unix>=?
                        ORDER BY recorded_unix,id LIMIT 15000''',
                        (selected, time.time() - WINDOWS[window])).fetchall()
            file = io.StringIO()
            writer = csv.writer(file)
            writer.writerow(['Timestamp (UTC)', 'Adapter', 'Download (Mbps)', 'Upload (Mbps)',
                             'Packets received/s', 'Packets sent/s', 'Total received bytes',
                             'Total sent bytes', 'Link up'])
            for r in rows:
                writer.writerow([r['recorded_at'], r['adapter'], r['download_mbps'],
                                 r['upload_mbps'], r['download_pps'], r['upload_pps'],
                                 r['bytes_received'], r['bytes_sent'], 'Yes' if r['is_up'] else 'No'])
            return file.getvalue()
