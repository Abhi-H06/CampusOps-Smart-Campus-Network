"""Local SQLite-backed simulated campus network. No real network scanning occurs."""
from __future__ import annotations

import csv
import os
import io
import math
import random
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_DB = Path(os.environ.get('CAMPUSOPS_DATA_DIR') or ROOT / 'data') / 'smartcampus.sqlite3'

# Coordinates are purely illustrative topology positions, not physical locations.
SEED_DEVICES = [
    # id, label, type, zone, ip, capacity, x, y, parent, connected clients baseline
    ("RTR-CORE", "Core Gateway", "Router", "Admin Block", "10.10.0.1", 1000, 50, 15, None, 0),
    ("SW-ADM", "Admin Switch", "Switch", "Admin Block", "10.10.1.2", 500, 25, 34, "RTR-CORE", 0),
    ("SW-CSE", "CSE Switch", "Switch", "CSE Block", "10.10.2.2", 1000, 51, 34, "RTR-CORE", 0),
    ("SW-LIB", "Library Switch", "Switch", "Library", "10.10.3.2", 500, 78, 34, "RTR-CORE", 0),
    ("AP-ADM", "Admin Wi-Fi", "Access Point", "Admin Block", "10.10.1.10", 150, 13, 59, "SW-ADM", 53),
    ("AP-CSE", "CSE Lab Wi-Fi", "Access Point", "CSE Block", "10.10.2.10", 250, 40, 58, "SW-CSE", 118),
    ("SW-ECE", "ECE Lab Switch", "Switch", "ECE Block", "10.10.2.15", 500, 60, 58, "SW-CSE", 0),
    ("AP-LIB", "Library Wi-Fi", "Access Point", "Library", "10.10.3.10", 180, 86, 59, "SW-LIB", 76),
    ("SRV-ERP", "Campus ERP", "Server", "Data Center", "10.10.1.50", 400, 25, 83, "SW-ADM", 0),
    ("AP-HST", "Hostel Wi-Fi", "Access Point", "Hostels", "10.10.4.10", 180, 52, 83, "SW-CSE", 132),
    ("AP-ECE", "ECE Wi-Fi", "Access Point", "ECE Block", "10.10.5.10", 180, 74, 83, "SW-ECE", 64),
    ("SRV-BKP", "Backup Server", "Server", "Data Center", "10.10.3.50", 300, 95, 83, "SW-LIB", 0),
]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class CampusStore:
    """Small, deliberately local simulation with safe, pre-seeded virtual devices."""

    def __init__(self, db_path: str | Path = DEFAULT_DB):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._last_tick = 0.0
        self._rng = random.Random(2027)
        self._setup()

    @contextmanager
    def _db(self):
        connection = sqlite3.connect(str(self.db_path), timeout=20)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _setup(self):
        with self._lock, self._db() as con:
            con.executescript("""
                CREATE TABLE IF NOT EXISTS devices (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    type TEXT NOT NULL,
                    zone TEXT NOT NULL,
                    ip TEXT NOT NULL,
                    capacity_mbps INTEGER NOT NULL,
                    x REAL NOT NULL,
                    y REAL NOT NULL,
                    parent_id TEXT,
                    baseline_clients INTEGER NOT NULL DEFAULT 0,
                    issue TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'online',
                    throughput_mbps REAL NOT NULL DEFAULT 0,
                    latency_ms REAL NOT NULL DEFAULT 0,
                    connected_clients INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    device_id TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    acknowledged INTEGER NOT NULL DEFAULT 0,
                    resolved_at TEXT,
                    FOREIGN KEY(device_id) REFERENCES devices(id)
                );
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    device_id TEXT,
                    kind TEXT NOT NULL,
                    title TEXT NOT NULL,
                    details TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    traffic_mbps REAL NOT NULL,
                    avg_latency_ms REAL NOT NULL,
                    online_percent REAL NOT NULL,
                    clients INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value INTEGER NOT NULL
                );
            """)
            con.execute("INSERT OR IGNORE INTO settings(key,value) VALUES ('utilization_warning_pct',80)")
            con.execute("INSERT OR IGNORE INTO settings(key,value) VALUES ('latency_warning_ms',85)")
            count = con.execute("SELECT COUNT(*) FROM devices").fetchone()[0]
            if count:
                return
            date = now_iso()
            for dev in SEED_DEVICES:
                con.execute("""INSERT INTO devices
                    (id,name,type,zone,ip,capacity_mbps,x,y,parent_id,baseline_clients,issue,
                     status,throughput_mbps,latency_ms,connected_clients,updated_at)
                    VALUES (?,?,?,?,?,?,?,?,?,?,'','online',0,0,0,?)""", (*dev, date))
            con.execute("""UPDATE devices SET issue='congestion' WHERE id='AP-HST'""")
            con.execute("""UPDATE devices SET issue='outage' WHERE id='SW-ECE'""")
            self._add_alert(con, "AP-HST", "warning", "High Wi-Fi utilization",
                            "Hostel Wi-Fi is above the configured utilization threshold.")
            self._add_alert(con, "SW-ECE", "critical", "Network device offline",
                            "ECE Lab Switch is unreachable in this simulated scenario.")
            self._add_event(con, "system", "Demo initialized", "12 virtual campus devices are ready.")
            self._add_event(con, "warning", "High hostel network load", "Simulated congestion was detected.", "AP-HST")
            self._add_event(con, "critical", "ECE distribution outage", "Simulated switch outage detected.", "SW-ECE")
            # Historical values make the chart useful immediately after first launch.
            clock = datetime.now(timezone.utc)
            for n in range(47, -1, -1):
                t = clock - timedelta(minutes=n * 2)
                swing = math.sin(n / 5.0) * 120 + math.cos(n / 3.9) * 55
                total = max(130.0, 1550.0 + swing + self._rng.uniform(-28, 28))
                con.execute("""INSERT INTO metrics(created_at,traffic_mbps,avg_latency_ms,online_percent,clients)
                    VALUES(?,?,?,?,?)""", (t.isoformat(timespec="seconds"), round(total, 1),
                    round(22.4 + self._rng.uniform(-4, 4), 1), 91.7, int(370 + self._rng.uniform(-18, 18))))

    def _add_alert(self, con, device_id: str, severity: str, title: str, message: str):
        con.execute("""INSERT INTO alerts(device_id,severity,title,message,created_at)
            VALUES(?,?,?,?,?)""", (device_id, severity, title, message, now_iso()))

    def _add_event(self, con, kind: str, title: str, details: str, device_id: str | None = None):
        con.execute("""INSERT INTO events(device_id,kind,title,details,created_at)
            VALUES(?,?,?,?,?)""", (device_id, kind, title, details, now_iso()))

    def tick(self, force: bool = False):
        """Update fabricated readings at most once every 4 seconds (never scans the LAN)."""
        with self._lock:
            current = time.monotonic()
            if not force and current - self._last_tick < 4.0:
                return
            with self._db() as con:
                rows = con.execute("SELECT * FROM devices").fetchall()
                # An offline upstream router/switch also disconnects dependent nodes.
                lookup = {d["id"]: d for d in rows}
                def disconnected(device_id, visited=None):
                    visited = visited or set()
                    if device_id in visited:
                        return False
                    visited.add(device_id)
                    item = lookup[device_id]
                    if item["issue"] == "outage":
                        return True
                    parent = item["parent_id"]
                    return bool(parent in lookup and disconnected(parent, visited))
                traffic, latencies, online, clients = 0.0, [], 0, 0
                for d in rows:
                    if disconnected(d["id"]):
                        status, usage, latency, client_count = "offline", 0.0, 0.0, 0
                    else:
                        status = "online"
                        if d["issue"] == "congestion":
                            fraction = self._rng.uniform(.89, .98)
                            latency = self._rng.uniform(95, 170)
                        else:
                            fraction = self._rng.uniform(.17, .62)
                            latency = self._rng.uniform(3, 30)
                        usage = round(d["capacity_mbps"] * fraction, 1)
                        client_count = (max(0, int(d["baseline_clients"] *
                                          self._rng.uniform(.8, 1.2)))
                                        if d["type"] == "Access Point" else 0)
                        online += 1
                        traffic += usage
                        clients += client_count
                        latencies.append(latency)
                    con.execute("""UPDATE devices SET status=?,throughput_mbps=?,
                        latency_ms=?,connected_clients=?,updated_at=? WHERE id=?""",
                        (status, usage, round(latency, 1), client_count, now_iso(), d["id"]))
                average = round(sum(latencies) / len(latencies), 1) if latencies else 0
                con.execute("""INSERT INTO metrics(created_at,traffic_mbps,avg_latency_ms,online_percent,clients)
                    VALUES(?,?,?,?,?)""", (now_iso(), round(traffic, 1), average,
                                         round(100 * online / len(rows), 1), clients))
                # Save at most 2500 chart samples locally.
                con.execute("""DELETE FROM metrics WHERE id NOT IN
                    (SELECT id FROM metrics ORDER BY id DESC LIMIT 2500)""")
            self._last_tick = current

    def snapshot(self):
        self.tick()
        with self._lock, self._db() as con:
            devices = [dict(row) for row in con.execute("SELECT * FROM devices ORDER BY id")]
            alerts = [dict(row) for row in con.execute("""SELECT a.*,d.name AS device_name,d.zone
                FROM alerts a JOIN devices d ON a.device_id=d.id
                ORDER BY CASE WHEN a.resolved_at IS NULL THEN 0 ELSE 1 END,
                a.created_at DESC,a.id DESC LIMIT 75""")]
            history = [dict(row) for row in con.execute("""SELECT created_at,traffic_mbps,
                avg_latency_ms,online_percent,clients FROM metrics ORDER BY id DESC LIMIT 52""")][::-1]
            events = [dict(row) for row in con.execute("""SELECT e.*,d.name AS device_name FROM events e
                LEFT JOIN devices d ON d.id=e.device_id ORDER BY e.id DESC LIMIT 35""")]
        config = self.get_settings()
        device_lookup = {d["id"]: d for d in devices}
        for d in devices:
            d["util_pct"] = round(d["throughput_mbps"] / max(1, d["capacity_mbps"]) * 100, 1)
            d["health"] = ("down" if d["status"] == "offline" else
                           "warning" if d["util_pct"] >= config["utilization_warning_pct"]
                           or d["latency_ms"] >= config["latency_warning_ms"] else "healthy")
            # Transparent, deterministic upstream-failure inference; not ML.
            chain, node, seen = [], d, set()
            while node.get("parent_id") and node["parent_id"] not in seen:
                seen.add(node["parent_id"])
                parent = device_lookup.get(node["parent_id"])
                if not parent:
                    break
                chain.append(parent["id"])
                node = parent
            d["upstream_chain"] = chain
            d["root_cause"] = next((pid for pid in chain if device_lookup[pid]["issue"] == "outage"), None)
        active = [a for a in alerts if a["resolved_at"] is None]
        total_online = sum(d["status"] == "online" for d in devices)
        latencies = [d["latency_ms"] for d in devices if d["status"] == "online"]
        zones = []
        for zone in sorted({d["zone"] for d in devices}):
            area = [d for d in devices if d["zone"] == zone]
            zones.append({
                "name": zone, "devices": len(area),
                "online": sum(d["status"] == "online" for d in area),
                "traffic_mbps": round(sum(d["throughput_mbps"] for d in area), 1),
                "capacity_mbps": sum(d["capacity_mbps"] for d in area),
            })
        return {
            "mode": "SIMULATED DATA ONLY",
            "generated_at": now_iso(),
            "summary": {
                "total_devices": len(devices), "online_devices": total_online,
                "offline_devices": len(devices) - total_online,
                "traffic_mbps": round(sum(d["throughput_mbps"] for d in devices), 1),
                "avg_latency_ms": round(sum(latencies) / len(latencies), 1) if latencies else 0,
                "active_alerts": len(active),
                "critical_alerts": sum(a["severity"] == "critical" for a in active),
                "connected_clients": sum(d["connected_clients"] for d in devices),
                "uptime_percent": round(total_online / len(devices) * 100, 1),
            },
            "devices": devices, "zones": zones, "alerts": alerts,
            "events": events, "history": history, "settings": config,
        }

    def set_scenario(self, device_id: str, scenario: str):
        if scenario not in {"outage", "congestion", "recover"}:
            raise ValueError("Scenario must be outage, congestion, or recover")
        with self._lock, self._db() as con:
            row = con.execute("SELECT * FROM devices WHERE id=?", (device_id,)).fetchone()
            if not row:
                raise KeyError("Unknown virtual device")
            current = row["issue"]
            target = "" if scenario == "recover" else scenario
            if current == target:
                return {"changed": False, "message": "Device already has that state"}
            con.execute("UPDATE devices SET issue=? WHERE id=?", (target, device_id))
            # Previous alert is no longer relevant when the scenario changes.
            con.execute("""UPDATE alerts SET resolved_at=? WHERE device_id=? AND resolved_at IS NULL""",
                        (now_iso(), device_id))
            if target == "outage":
                self._add_alert(con, device_id, "critical", "Network device offline",
                                f"{row['name']} was taken offline in the simulator.")
                self._add_event(con, "critical", "Simulated outage started",
                                f"{row['name']} is unreachable.", device_id)
            elif target == "congestion":
                self._add_alert(con, device_id, "warning", "High network utilization",
                                f"{row['name']} is experiencing simulated heavy traffic.")
                self._add_event(con, "warning", "Simulated congestion started",
                                f"{row['name']} is overloaded.", device_id)
            else:
                self._add_event(con, "success", "Device restored",
                                f"{row['name']} has returned to normal operation.", device_id)
            self._last_tick = 0.0
        self.tick(force=True)
        return {"changed": True, "message": f"{row['name']}: {scenario} applied"}

    def acknowledge(self, alert_id: int):
        with self._lock, self._db() as con:
            cur = con.execute("""UPDATE alerts SET acknowledged=1
                WHERE id=? AND resolved_at IS NULL""", (alert_id,))
            if cur.rowcount == 0:
                raise KeyError("Active alert not found")
        return {"message": "Alert acknowledged"}

    def restore_all(self):
        with self._lock, self._db() as con:
            changes = con.execute("SELECT COUNT(*) FROM devices WHERE issue!=''").fetchone()[0]
            con.execute("UPDATE devices SET issue='' WHERE issue!=''")
            con.execute("UPDATE alerts SET resolved_at=? WHERE resolved_at IS NULL", (now_iso(),))
            self._add_event(con, "success", "Campus restored",
                            "All simulated devices returned to normal.")
            self._last_tick = 0.0
        self.tick(force=True)
        return {"message": f"Restored {changes} simulated devices"}

    def csv_export(self):
        data = self.snapshot()
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Device ID", "Name", "Type", "Zone", "IP", "Status",
                         "Traffic (Mbps)", "Capacity (Mbps)", "Latency (ms)", "Clients", "Issue"])
        for d in data["devices"]:
            writer.writerow([d["id"], d["name"], d["type"], d["zone"], d["ip"],
                             d["status"], d["throughput_mbps"], d["capacity_mbps"],
                             d["latency_ms"], d["connected_clients"], d["issue"]])
        return buf.getvalue()

    def get_settings(self):
        with self._lock, self._db() as con:
            return {row["key"]: row["value"] for row in con.execute("SELECT key,value FROM settings")}

    def update_settings(self, utilization_warning_pct: int, latency_warning_ms: int):
        if not 50 <= utilization_warning_pct <= 99:
            raise ValueError("Utilization threshold must be between 50 and 99%")
        if not 20 <= latency_warning_ms <= 500:
            raise ValueError("Latency threshold must be between 20 and 500 ms")
        with self._lock, self._db() as con:
            con.execute("UPDATE settings SET value=? WHERE key='utilization_warning_pct'",
                        (utilization_warning_pct,))
            con.execute("UPDATE settings SET value=? WHERE key='latency_warning_ms'",
                        (latency_warning_ms,))
            self._add_event(con, "system", "Health thresholds updated",
                f"Utilization {utilization_warning_pct}%, latency {latency_warning_ms} ms")
        return self.get_settings()

    def alerts_csv_export(self):
        data = self.snapshot()
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Incident ID", "Device ID", "Device", "Severity", "Title", "Details",
                         "Created (UTC)", "Acknowledged", "Resolved (UTC)"])
        for a in data["alerts"]:
            writer.writerow([a["id"], a["device_id"], a["device_name"], a["severity"],
                             a["title"], a["message"], a["created_at"],
                             "Yes" if a["acknowledged"] else "No", a["resolved_at"] or ""])
        return buf.getvalue()
