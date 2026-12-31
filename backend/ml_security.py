"""Phase 6: locally trained Isolation Forest over real interface counter rates.

Uses only the selected adapter's stored OS telemetry. No remote scanning,
packet inspection, threat attribution, or fabricated data in production events.
Model is memory-only and must be retrained after restart. Synthetic holdout
perturbations are ONLY for an explicitly labeled educational benchmark.
"""
from __future__ import annotations

from datetime import datetime, timezone
import csv
import io
import math
from pathlib import Path
import sqlite3
import threading
import time

try:
    import numpy as np
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler
    ML_AVAILABLE = True
except ImportError:
    ML_AVAILABLE = False

FEATURES = ('download_mbps', 'upload_mbps', 'download_pps', 'upload_pps')
MIN_SAMPLES = 40


def iso_time():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def safe_float(n):
    try:
        v = float(n)
        return max(0., v) if math.isfinite(v) else 0.
    except (TypeError, ValueError):
        return 0.


class TrafficML:
    def __init__(self, db_path: str | Path):
        self.path = Path(db_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.model = None
        self.scaler = None
        self.adapter = None
        self.training = {}
        self.history = []
        self.last = None
        self.streak = 0
        self.normal_streak = 0
        self.last_alert_unix = 0.0
        with self._db() as c:
            c.executescript('''
              CREATE TABLE IF NOT EXISTS ml_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                adapter TEXT NOT NULL,
                score REAL NOT NULL,
                download_mbps REAL NOT NULL,
                upload_mbps REAL NOT NULL,
                created_at TEXT NOT NULL,
                created_unix REAL NOT NULL,
                acknowledged_at TEXT,
                resolved_at TEXT,
                resolution TEXT
              );
              CREATE INDEX IF NOT EXISTS idx_ml_events_date ON ml_events(id DESC);
            ''')

    def _db(self):
        return _Db(self.path)

    def _rows(self, adapter: str, limit: int = 2400):
        if not adapter:
            return []
        with self._db() as c:
            # Read-only; this table is populated by the Phase 3 psutil collector.
            values = c.execute('''SELECT recorded_at,download_mbps,upload_mbps,download_pps,upload_pps
                FROM local_samples WHERE adapter=? AND is_up=1
                ORDER BY id DESC LIMIT ?''', (adapter, limit)).fetchall()
        return list(reversed([dict(x) for x in values]))

    def _transform(self, rows):
        return np.log1p(np.array([[safe_float(row.get(k)) for k in FEATURES] for row in rows], dtype=float))

    def train(self, adapter: str) -> dict:
        if not ML_AVAILABLE:
            raise RuntimeError('ML packages are missing; install scikit-learn and numpy from requirements.txt')
        rows = self._rows(adapter)
        if len(rows) < MIN_SAMPLES:
            raise ValueError(f'At least {MIN_SAMPLES} measured samples are needed; {len(rows)} available. Keep the collector running.')
        # Train on the earliest 80% and reserve the latest 20% as a time-ordered
        # holdout. This DOES NOT prove a real security-detection accuracy level.
        cutoff = max(30, int(len(rows) * .8))
        x = self._transform(rows)
        with self.lock:
            scaler = StandardScaler().fit(x[:cutoff])
            training = scaler.transform(x[:cutoff])
            model = IsolationForest(n_estimators=120, contamination=0.05,
                                    max_samples=min(256, cutoff), random_state=23, n_jobs=1)
            model.fit(training)
            holdout_scores = model.decision_function(scaler.transform(x[cutoff:])).tolist()
            self.model, self.scaler, self.adapter = model, scaler, adapter
            self.streak = self.normal_streak = 0
            self.last = None
            self.history = []
            self.training = {
                'trained_at': iso_time(), 'adapter': adapter,
                'samples': len(rows), 'fit_samples': cutoff,
                'holdout_samples': len(rows)-cutoff,
                'holdout_flagged': sum(score < 0 for score in holdout_scores),
                'model': 'IsolationForest', 'features': list(FEATURES),
                'algorithm_note': 'Unsupervised 4-feature anomaly scoring, not cyberattack classification',
                'model_persistence': 'memory-only; retrain after restart',
            }
            self.history = [{'time': row['recorded_at'], 'score': round(float(score), 4),
                             'anomalous': bool(score < 0)}
                            for row,score in zip(rows[-80:], model.decision_function(scaler.transform(x[-80:])))]
        return dict(self.training)

    def _score(self, item):
        values = self._transform([item])
        return float(self.model.decision_function(self.scaler.transform(values))[0])

    def process(self, adapters: list[dict], selected: str | None, *_):
        with self.lock:
            if self.model is None or selected != self.adapter:
                return
            item = next((r for r in adapters if r.get('name') == selected), None)
            if not item or not item.get('is_up') or not item.get('rate_ready'):
                return
            score = self._score(item)
            flagged = score < 0
            self.streak = self.streak + 1 if flagged else 0
            self.normal_streak = self.normal_streak + 1 if not flagged else 0
            self.last = {
                'time': item.get('sampled_at') or iso_time(),
                'score': round(score, 4), 'anomalous': flagged,
                'download_mbps': safe_float(item.get('download_mbps')),
                'upload_mbps': safe_float(item.get('upload_mbps')),
                'adapter': selected,
                'confirmation': self.streak,
            }
            self.history.append({'time': self.last['time'], 'score': round(score,4), 'anomalous': flagged})
            self.history = self.history[-100:]
            now = time.time()
            if self.streak >= 3 and now-self.last_alert_unix >= 180:
                with self._db() as c:
                    c.execute('''INSERT INTO ml_events(adapter,score,download_mbps,upload_mbps,created_at,created_unix)
                                 VALUES (?,?,?,?,?,?)''', (selected, score, self.last['download_mbps'],
                                                       self.last['upload_mbps'], iso_time(), now))
                    c.execute('DELETE FROM ml_events WHERE id NOT IN (SELECT id FROM ml_events ORDER BY id DESC LIMIT 1000)')
                self.last_alert_unix = now
            # Automatic closure when three consecutive inlier samples arrive.
            if self.normal_streak == 3:
                with self._db() as c:
                    c.execute("""UPDATE ml_events SET resolved_at=?,resolution='Traffic returned to baseline'
                                 WHERE adapter=? AND resolved_at IS NULL""", (iso_time(), selected))

    def events(self):
        with self._db() as c:
            return [dict(r) for r in c.execute('SELECT * FROM ml_events ORDER BY id DESC LIMIT 80')]

    def acknowledge(self, event_id: int):
        with self._db() as c:
            cur = c.execute('UPDATE ml_events SET acknowledged_at=COALESCE(acknowledged_at,?) WHERE id=?',
                            (iso_time(), event_id))
            if not cur.rowcount:
                raise KeyError('ML event not found')
        return {'ok': True}

    def resolve(self, event_id: int):
        with self._db() as c:
            cur = c.execute("""UPDATE ml_events SET resolved_at=COALESCE(resolved_at,?),
                    resolution=COALESCE(resolution,'Manually resolved') WHERE id=?""", (iso_time(), event_id))
            if not cur.rowcount:
                raise KeyError('ML event not found')
        return {'ok': True}

    def benchmark(self):
        """Time-held-out comparison with *injected* extreme spikes. Synthetic only."""
        with self.lock:
            if self.model is None:
                raise ValueError('Train a model first')
            rows = self._rows(self.adapter)
            holdout = rows[max(30, int(len(rows)*.8)):]
            if len(holdout) < 8:
                raise ValueError('Not enough held-out data')
            # Use a copy: injected samples NEVER enter the database/alert stream.
            augmented = [dict(r) for r in holdout]
            baseline = max(5., max(safe_float(x['download_mbps'])+safe_float(x['upload_mbps']) for x in rows))
            synthetic = []
            for idx, r in enumerate(holdout[::max(1, len(holdout)//12)][:12]):
                z = dict(r)
                boost = baseline * (4 + idx % 3)
                z['download_mbps'] = safe_float(z['download_mbps']) + boost
                z['upload_mbps'] = safe_float(z['upload_mbps']) + boost/2
                z['download_pps'] = safe_float(z['download_pps']) + boost*120
                z['upload_pps'] = safe_float(z['upload_pps']) + boost*50
                synthetic.append(z)
            base_pred = (self.model.decision_function(self.scaler.transform(self._transform(augmented))) < 0)
            spike_pred = (self.model.decision_function(self.scaler.transform(self._transform(synthetic))) < 0)
            tp = int(sum(spike_pred)); fp = int(sum(base_pred)); fn = len(synthetic) - tp
            precision = tp/(tp+fp) if tp+fp else 0.
            recall = tp/(tp+fn) if tp+fn else 0.
            return {'evaluation_type': 'SYNTHETIC_SPIKE_BENCHMARK_ONLY',
                    'real_attack_labels': False, 'adapter': self.adapter,
                    'natural_holdout_samples': len(augmented),
                    'injected_spike_samples': len(synthetic),
                    'precision_on_injected_spikes': round(precision,3),
                    'recall_on_injected_spikes': round(recall,3),
                    'false_positive_count_on_unlabeled_holdout': fp,
                    'interpretation': 'Synthetic spike sensitivity check; NOT cybersecurity accuracy or field validation.'}

    def status(self, selected: str | None) -> dict:
        with self.lock:
            count = len(self._rows(selected)) if selected else 0
            return {'source':'real_local_os_counters', 'model':'IsolationForest',
                    'available': ML_AVAILABLE, 'selected_adapter': selected,
                    'ready': bool(self.model is not None and selected == self.adapter),
                    'required_samples': MIN_SAMPLES, 'available_samples': count,
                    'training': dict(self.training),
                    'current': dict(self.last) if self.model is not None and selected == self.adapter and self.last else None,
                    'score_history': list(self.history) if selected == self.adapter else [],
                    'events': self.events(),
                    'warning':'ML scores are unsupervised deviations; they do not establish a security attack.',
                    'evaluation_note':'No real attack ground-truth labels. Use the synthetic benchmark for demonstration only.'}

    def csv_export(self):
        out = io.StringIO(); w = csv.writer(out)
        w.writerow(['Timestamp UTC','Source','Adapter','Anomaly score','Download Mbps','Upload Mbps','Acknowledged UTC','Resolved UTC'])
        for r in self.events():
            w.writerow([r['created_at'],'REAL_LOCAL_ML',r['adapter'],r['score'],r['download_mbps'],
                        r['upload_mbps'],r['acknowledged_at'] or '',r['resolved_at'] or ''])
        return out.getvalue()


class _Db:
    def __init__(self,path): self.path=str(path)
    def __enter__(self):
        self.c=sqlite3.connect(self.path,timeout=15)
        self.c.row_factory=sqlite3.Row
        self.c.execute('PRAGMA busy_timeout=15000')
        return self.c
    def __exit__(self,exc_type,exc,tb):
        if exc_type: self.c.rollback()
        else: self.c.commit()
        self.c.close()
