"""Phase 4 read-only local interface monitoring, robust baselines and SQLite alerts.

Never probes remote machines, inspects packet contents or guesses a data source.
The detector evaluates the local adapter byte counters sampled by LocalTelemetry.
The statistical rolling median / MAD is not a trained ML model or a security IDS.
"""
from __future__ import annotations

from collections import defaultdict, deque
from contextlib import contextmanager
from datetime import datetime, timezone
import csv
import io
import json
import math
from pathlib import Path
import sqlite3
import statistics
import threading
import time
from typing import Any

DEFAULT_RULES = {
    'enabled': True,
    'spike_enabled': True,
    'spike_min_excess_mbps': 3.0,
    'spike_min_ratio': 3.0,
    'spike_sensitivity': 5.0,
    'high_util_enabled': True,
    'high_util_pct': 85,
    'link_down_enabled': True,
    'error_enabled': True,
    'error_delta_limit': 3,
    'cooldown_seconds': 90,
}
MIN_BASELINE = 12
BASELINE_POINTS = 90
RULE_LABELS = {
    'traffic_spike': 'Unusual traffic increase',
    'high_utilization': 'High interface utilization',
    'link_down': 'Network adapter disconnected',
    'interface_errors': 'Interface error burst',
    'test_signal': 'Test alert — not real telemetry',
}
RULE_CONFIG = {
    'traffic_spike': 'spike_enabled',
    'high_utilization': 'high_util_enabled',
    'link_down': 'link_down_enabled',
    'interface_errors': 'error_enabled',
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def validated_rules(value: dict, original: dict | None = None) -> dict:
    if not isinstance(value, dict):
        raise ValueError('Rules must be a JSON object')
    if set(value) - set(DEFAULT_RULES):
        raise ValueError('Unknown monitoring rule setting')
    updated = dict(original or DEFAULT_RULES)
    updated.update(value)
    for key, default in DEFAULT_RULES.items():
        new_value = updated[key]
        if isinstance(default, bool):
            if type(new_value) is not bool:
                raise ValueError(f'{key} must be true or false')
        elif not isinstance(new_value, (int, float)) or isinstance(new_value, bool) or not math.isfinite(float(new_value)):
            raise ValueError(f'{key} must be a finite number')
    bounds = {
        'spike_min_excess_mbps': (0.2, 200.0),
        'spike_min_ratio': (1.5, 25.0),
        'spike_sensitivity': (2.0, 15.0),
        'high_util_pct': (10, 100),
        'error_delta_limit': (1, 500),
        'cooldown_seconds': (10, 3600),
    }
    for key, (lower, upper) in bounds.items():
        number = updated[key]
        if not lower <= number <= upper:
            raise ValueError(f'{key} must be between {lower} and {upper}')
        if isinstance(DEFAULT_RULES[key], int) and type(number) is not int:
            raise ValueError(f'{key} must be a whole number')
    return updated


class LocalMonitor:
    """Deterministic monitor; process() receives measurements from LocalTelemetry.

    clock is injectable to support deterministic tests; wall-clock UTC is used
    only for records and user presentation.
    """

    def __init__(self, db_path: str | Path, clock=None):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.clock = clock or time.monotonic
        self._lock = threading.RLock()
        self._baselines = defaultdict(lambda: deque(maxlen=BASELINE_POINTS))
        self._frames: dict[str, dict] = {}
        self._streaks = defaultdict(int)
        self._clears = defaultdict(int)
        self._last_open: dict[tuple[str, str], float] = {}
        self._silenced: set[tuple[str, str]] = set()
        self._active_adapter: str | None = None
        self._last_observed: dict | None = None
        self._error = ''
        self._samples = 0
        self._initialize()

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

    def _initialize(self):
        with self._db() as con:
            con.execute('PRAGMA journal_mode=WAL')
            con.executescript('''
                CREATE TABLE IF NOT EXISTS monitor_config (
                  key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS monitor_alerts (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  rule_id TEXT NOT NULL,
                  adapter TEXT NOT NULL,
                  source TEXT NOT NULL,
                  severity TEXT NOT NULL,
                  title TEXT NOT NULL,
                  detail TEXT NOT NULL,
                  evidence_json TEXT NOT NULL,
                  created_at TEXT NOT NULL,
                  created_unix REAL NOT NULL,
                  acknowledged_at TEXT,
                  resolved_at TEXT,
                  resolution TEXT);
                CREATE INDEX IF NOT EXISTS idx_monitor_created
                  ON monitor_alerts(created_unix DESC);
                CREATE UNIQUE INDEX IF NOT EXISTS idx_monitor_one_open
                  ON monitor_alerts(rule_id, adapter, source)
                  WHERE resolved_at IS NULL;
            ''')
            con.execute('INSERT OR IGNORE INTO monitor_config(key,value) VALUES (?,?)',
                        ('rules', json.dumps(DEFAULT_RULES)))
            row = con.execute('SELECT value FROM monitor_config WHERE key=?', ('rules',)).fetchone()
            self._rules = validated_rules(json.loads(row['value']))
            # A previous crash cannot prove that an alert remains active. Carry
            # old events as historical incidents rather than perpetual alarms.
            con.execute('''UPDATE monitor_alerts SET resolved_at=?,resolution='Collector restarted'
                       WHERE resolved_at IS NULL AND source='real' ''', (now_iso(),))

    def rules(self) -> dict:
        with self._lock:
            return dict(self._rules)

    def save_rules(self, updates: dict) -> dict:
        with self._lock:
            new_rules = validated_rules(updates, self._rules)
            with self._db() as con:
                con.execute('UPDATE monitor_config SET value=? WHERE key=?',
                            (json.dumps(new_rules), 'rules'))
                if not new_rules['enabled']:
                    con.execute('''UPDATE monitor_alerts SET resolved_at=?,resolution='Monitoring paused'
                                 WHERE resolved_at IS NULL AND source='real' ''', (now_iso(),))
                else:
                    for rule, field in RULE_CONFIG.items():
                        if not new_rules[field]:
                            con.execute('''UPDATE monitor_alerts SET resolved_at=?,resolution='Rule disabled'
                                           WHERE resolved_at IS NULL AND source='real' AND rule_id=?''',
                                        (now_iso(), rule))
            self._rules = new_rules
            self._streaks.clear()
            self._clears.clear()
            self._silenced.clear()
            return dict(self._rules)

    def _insert(self, rule: str, adapter: str, severity: str, detail: str,
                evidence: dict, source='real') -> int | None:
        key = (adapter, rule)
        if source == 'real' and key in self._silenced:
            return None
        if source == 'real' and self.clock() - self._last_open.get(key, -float('inf')) < self._rules['cooldown_seconds']:
            return None
        with self._db() as con:
            existing = con.execute('''SELECT id FROM monitor_alerts WHERE rule_id=? AND adapter=?
                                        AND source=? AND resolved_at IS NULL''', (rule, adapter, source)).fetchone()
            if existing:
                return existing['id']
            ts = now_iso()
            cur = con.execute('''INSERT INTO monitor_alerts
                   (rule_id,adapter,source,severity,title,detail,evidence_json,created_at,created_unix)
                    VALUES (?,?,?,?,?,?,?,?,?)''', (rule, adapter, source, severity,
                    RULE_LABELS.get(rule, rule), detail, json.dumps(evidence), ts, time.time()))
            alert_id = cur.lastrowid
        if source == 'real':
            self._last_open[key] = self.clock()
        return alert_id

    def _close(self, rule: str, adapter: str, why: str = 'Measurements returned to normal'):
        with self._db() as con:
            con.execute('''UPDATE monitor_alerts SET resolved_at=?, resolution=? WHERE rule_id=?
                            AND adapter=? AND source='real' AND resolved_at IS NULL''',
                        (now_iso(), why, rule, adapter))

    def _evaluate(self, adapter: str, rule: str, condition: bool, severity: str,
                  detail: str, evidence: dict, confirms: int = 1, clears: int = 2):
        key = (adapter, rule)
        if condition:
            self._streaks[key] += 1
            self._clears[key] = 0
            if self._streaks[key] == confirms:
                self._insert(rule, adapter, severity, detail, evidence)
        else:
            self._streaks[key] = 0
            self._clears[key] += 1
            if self._clears[key] >= clears:
                self._close(rule, adapter)
                self._silenced.discard(key)

    def process(self, adapters: list[dict], selected: str | None, preference: str = 'auto') -> None:
        """Call once for each OS poll; all measurements are from the collector."""
        with self._lock:
            all_adapters = {a['name']: a for a in adapters}
            if not selected and preference == 'auto' and self._active_adapter:
                # An active link may disappear from the OS interface inventory;
                # that is a verifiable missing-adapter signal, not fake traffic.
                selected = self._active_adapter
            if not selected and preference != 'auto':
                selected = preference
            if selected and selected not in all_adapters:
                all_adapters[selected] = {
                    'name': selected, 'is_up': False, 'rate_ready': False,
                    'missing': True, 'speed_mbps': None,
                    'download_mbps': 0, 'upload_mbps': 0,
                    'link_utilization_pct': None, 'errors_in': 0, 'errors_out': 0,
                }
            if selected != self._active_adapter and self._active_adapter:
                for rule in RULE_CONFIG:
                    self._close(rule, self._active_adapter, 'Monitored adapter changed')
                self._streaks.clear()
                self._clears.clear()
                self._silenced.clear()
            self._active_adapter = selected
            self._samples += 1
            self._last_observed = dict(all_adapters[selected]) if selected in all_adapters else None
            if not selected or not self._last_observed:
                self._error = 'No local adapter selected or available.'
                return
            self._error = ''
            a = self._last_observed
            old = self._frames.get(selected)
            self._frames[selected] = dict(a)
            if not self._rules['enabled']:
                return
            is_up = bool(a['is_up'])
            self._evaluate(selected, 'link_down', not is_up and self._rules['link_down_enabled'],
                           'critical', 'The monitored adapter is no longer enumerated by the OS.' if a.get('missing')
                           else 'Windows reports this selected adapter is disconnected.',
                           {'is_up': is_up, 'adapter': selected, 'missing_from_os': bool(a.get('missing'))}, confirms=1, clears=1)
            if not is_up:
                for rule in ('traffic_spike', 'high_utilization', 'interface_errors'):
                    self._evaluate(selected, rule, False, 'warning', '', {}, confirms=1, clears=1)
                self._baselines[selected].clear()
                return
            if not a.get('rate_ready'):
                return
            total = float(a.get('download_mbps') or 0) + float(a.get('upload_mbps') or 0)
            baseline = list(self._baselines[selected])
            ready = len(baseline) >= MIN_BASELINE
            median = statistics.median(baseline) if baseline else 0.0
            mad = statistics.median(abs(x-median) for x in baseline) if baseline else 0.0
            sigma = 1.4826*mad
            trigger = (ready and total >= median + max(self._rules['spike_min_excess_mbps'],
                                                      self._rules['spike_sensitivity']*sigma)
                       and total >= max(0.05, median)*self._rules['spike_min_ratio'])
            spike = trigger and self._rules['spike_enabled']
            evidence = {'observed_mbps': round(total, 3), 'baseline_median_mbps': round(median, 3),
                        'baseline_mad_mbps': round(mad, 3), 'baseline_points': len(baseline)}
            self._evaluate(selected, 'traffic_spike', spike, 'warning',
                           f'Observed {total:.2f} Mbps versus a rolling median of {median:.2f} Mbps.',
                           evidence, confirms=2, clears=3)
            # Do not poison the adaptive baseline with spikes during detection.
            if not spike:
                self._baselines[selected].append(total)
            util = a.get('link_utilization_pct')
            util_bad = (self._rules['high_util_enabled'] and util is not None
                        and float(util) >= self._rules['high_util_pct'])
            self._evaluate(selected, 'high_utilization', util_bad, 'warning',
                           f'Reported adapter utilization reached {float(util or 0):.1f}%.',
                           {'utilization_pct': util, 'driver_speed_mbps': a.get('speed_mbps')},
                           confirms=3, clears=3)
            old_errors = (int(old.get('errors_in') or 0) + int(old.get('errors_out') or 0)) if old else None
            new_errors = int(a.get('errors_in') or 0) + int(a.get('errors_out') or 0)
            delta = new_errors - old_errors if old_errors is not None else 0
            err_bad = self._rules['error_enabled'] and delta >= self._rules['error_delta_limit']
            self._evaluate(selected, 'interface_errors', err_bad, 'warning',
                           f'OS-reported interface errors increased by {delta} since the last sample.',
                           {'errors_since_last_sample': delta, 'total_errors': new_errors},
                           confirms=1, clears=2)

    def acknowledge(self, alert_id: int) -> dict:
        with self._lock:
            with self._db() as con:
                row = con.execute('SELECT id FROM monitor_alerts WHERE id=?', (alert_id,)).fetchone()
                if not row:
                    raise KeyError('Alert not found')
                con.execute('UPDATE monitor_alerts SET acknowledged_at=COALESCE(acknowledged_at,?) WHERE id=?',
                            (now_iso(), alert_id))
            return {'ok': True, 'id': alert_id}

    def resolve(self, alert_id: int) -> dict:
        with self._lock:
            with self._db() as con:
                row = con.execute('SELECT * FROM monitor_alerts WHERE id=?', (alert_id,)).fetchone()
                if not row:
                    raise KeyError('Alert not found')
                con.execute('''UPDATE monitor_alerts SET resolved_at=COALESCE(resolved_at,?),
                               resolution=COALESCE(resolution,'Manually resolved') WHERE id=?''',
                            (now_iso(), alert_id))
                if row['source'] == 'real' and row['resolved_at'] is None:
                    self._silenced.add((row['adapter'], row['rule_id']))
            return {'ok': True, 'id': alert_id}

    def test_alert(self) -> dict:
        with self._lock:
            adapter = self._active_adapter or 'This PC'
            # Test signals are explicitly labeled, not misrepresented as measured.
            alert_id = self._insert('test_signal', adapter, 'info',
                'Manual end-to-end UI test; no real traffic event was detected.',
                {'generated_by': 'manual_test_button'}, source='test')
            return {'ok': True, 'id': alert_id, 'source': 'TEST_ONLY'}

    def _baseline_status(self) -> dict:
        adapter = self._active_adapter
        baseline = list(self._baselines[adapter]) if adapter else []
        n = len(baseline)
        med = statistics.median(baseline) if baseline else 0.0
        mad = statistics.median(abs(x-med) for x in baseline) if baseline else 0.0
        current = self._last_observed
        rate = (float(current.get('download_mbps') or 0) + float(current.get('upload_mbps') or 0)) if current and current.get('rate_ready') else None
        ready = n >= MIN_BASELINE
        sigma = 1.4826 * mad
        if not self._rules['enabled']:
            phase = 'paused'
        elif not current:
            phase = 'no_adapter'
        elif not current['is_up']:
            phase = 'link_down'
        elif not ready:
            phase = 'learning'
        else:
            phase = 'ready'
        return {
            'phase': phase,
            'samples_learned': n,
            'samples_required': MIN_BASELINE,
            'baseline_median_mbps': round(med, 4) if ready else None,
            'baseline_mad_mbps': round(mad, 4) if ready else None,
            'observed_mbps': round(rate, 4) if rate is not None else None,
            'robust_deviation': (round((rate-med)/max(0.5, sigma), 2) if ready and rate is not None else None),
            'monitor_adapter': adapter,
        }

    @staticmethod
    def _alert(row) -> dict:
        d = dict(row)
        d['evidence'] = json.loads(d.pop('evidence_json'))
        d['status'] = ('resolved' if d['resolved_at'] else 'acknowledged' if d['acknowledged_at'] else 'open')
        return d

    def status(self, limit: int = 100) -> dict:
        if not 1 <= limit <= 300:
            raise ValueError('Alert limit must be between 1 and 300')
        with self._lock:
            with self._db() as con:
                alerts = con.execute('''SELECT * FROM monitor_alerts ORDER BY id DESC LIMIT ?''', (limit,)).fetchall()
                counts = con.execute('''SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN resolved_at IS NULL THEN 1 ELSE 0 END) AS active,
                    SUM(CASE WHEN resolved_at IS NULL AND acknowledged_at IS NULL THEN 1 ELSE 0 END) AS unacknowledged,
                    SUM(CASE WHEN created_unix>=? THEN 1 ELSE 0 END) AS last_day
                    FROM monitor_alerts''', (time.time()-86400,)).fetchone()
            return {
                'mode': 'REAL LOCAL COUNTER MONITORING',
                'source': 'local_psutil_counters',
                'detector': 'Robust median + MAD; warm-up required, NOT a trained AI model',
                'sample_interval_seconds': 2,
                'local_only': True,
                'rules': dict(self._rules),
                'baseline': self._baseline_status(),
                'summary': {
                    'total': counts['total'] or 0,
                    'active': counts['active'] or 0,
                    'unacknowledged': counts['unacknowledged'] or 0,
                    'last_24h': counts['last_day'] or 0,
                },
                'alerts': [self._alert(r) for r in alerts],
                'collector_samples': self._samples,
                'error': self._error,
            }

    def export_csv(self) -> str:
        with self._lock:
            with self._db() as con:
                rows = con.execute('''SELECT * FROM monitor_alerts ORDER BY id DESC LIMIT 5000''').fetchall()
        buff = io.StringIO()
        writer = csv.writer(buff)
        writer.writerow(['ID', 'Source', 'Rule', 'Adapter', 'Severity', 'Title',
                         'Description', 'Created UTC', 'Acknowledged UTC',
                         'Resolved UTC', 'Resolution', 'Evidence JSON'])
        for row in rows:
            writer.writerow([row[k] for k in ('id', 'source', 'rule_id', 'adapter', 'severity',
                          'title', 'detail', 'created_at', 'acknowledged_at', 'resolved_at',
                          'resolution', 'evidence_json')])
        return buff.getvalue()
