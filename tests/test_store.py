"""Run with: python -m unittest discover -s tests -v"""
import csv
import io
import tempfile
import unittest
from pathlib import Path

from backend.store import CampusStore


class CampusStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = CampusStore(Path(self.tmp.name) / "test.sqlite3")

    def tearDown(self):
        self.tmp.cleanup()

    def test_first_launch_has_network_and_history(self):
        snap = self.store.snapshot()
        self.assertEqual(snap["summary"]["total_devices"], 12)
        self.assertGreaterEqual(len(snap["history"]), 48)
        self.assertEqual(snap["summary"]["active_alerts"], 2)
        self.assertEqual(snap["mode"], "SIMULATED DATA ONLY")

    def test_outage_and_recovery(self):
        self.store.set_scenario("AP-CSE", "outage")
        snap = self.store.snapshot()
        dev = next(d for d in snap["devices"] if d["id"] == "AP-CSE")
        self.assertEqual(dev["status"], "offline")
        self.assertEqual(dev["throughput_mbps"], 0.0)
        self.store.set_scenario("AP-CSE", "recover")
        snap = self.store.snapshot()
        dev = next(d for d in snap["devices"] if d["id"] == "AP-CSE")
        self.assertEqual(dev["status"], "online")
        self.assertEqual(dev["issue"], "")

    def test_congestion_and_acknowledgment(self):
        self.store.set_scenario("AP-CSE", "congestion")
        snap = self.store.snapshot()
        dev = next(d for d in snap["devices"] if d["id"] == "AP-CSE")
        self.assertGreater(dev["throughput_mbps"] / dev["capacity_mbps"], .85)
        alert = next(a for a in snap["alerts"] if a["device_id"] == "AP-CSE" and a["resolved_at"] is None)
        self.store.acknowledge(alert["id"])
        acknowledged = next(a for a in self.store.snapshot()["alerts"] if a["id"] == alert["id"])
        self.assertEqual(acknowledged["acknowledged"], 1)
        self.assertIsNone(acknowledged["resolved_at"])

    def test_upstream_outage_affects_children(self):
        self.store.set_scenario("RTR-CORE", "outage")
        self.assertEqual(self.store.snapshot()["summary"]["online_devices"], 0)
        self.store.set_scenario("RTR-CORE", "recover")
        # The original two seeded incidents are still present.
        self.assertEqual(self.store.snapshot()["summary"]["online_devices"], 10)

    def test_restore_all_and_export(self):
        self.store.restore_all()
        snap = self.store.snapshot()
        self.assertEqual(snap["summary"]["online_devices"], 12)
        self.assertEqual(snap["summary"]["active_alerts"], 0)
        rows = list(csv.DictReader(io.StringIO(self.store.csv_export())))
        self.assertEqual(len(rows), 12)
        self.assertIn("Device ID", rows[0])

    def test_enterprise_health_rules_and_settings(self):
        defaults = self.store.get_settings()
        self.assertEqual(defaults["utilization_warning_pct"], 80)
        updated = self.store.update_settings(90, 110)
        self.assertEqual(updated["latency_warning_ms"], 110)
        self.assertEqual(self.store.snapshot()["settings"], updated)
        self.store.set_scenario("AP-CSE", "congestion")
        dev = next(d for d in self.store.snapshot()["devices"] if d["id"] == "AP-CSE")
        self.assertIn(dev["health"], {"healthy", "warning"})
        with self.assertRaises(ValueError):
            self.store.update_settings(10, 100)

    def test_upstream_root_cause_and_incident_csv(self):
        self.store.set_scenario("SW-ADM", "outage")
        snap = self.store.snapshot()
        child = next(d for d in snap["devices"] if d["id"] == "AP-ADM")
        self.assertEqual(child["root_cause"], "SW-ADM")
        rows = list(csv.DictReader(io.StringIO(self.store.alerts_csv_export())))
        self.assertTrue(any(row["Device ID"] == "SW-ADM" for row in rows))

    def test_unknown_device_rejected(self):
        with self.assertRaises(KeyError):
            self.store.set_scenario("SOME-REAL-IP", "outage")
        with self.assertRaises(ValueError):
            self.store.set_scenario("RTR-CORE", "scan-network")


if __name__ == "__main__":
    unittest.main()
