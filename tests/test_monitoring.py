"""Deterministic Phase 4 tests; no network traffic or live adapters required."""
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import io
import unittest

from backend.monitoring import LocalMonitor, MIN_BASELINE


class FakeClock:
    def __init__(self):
        self.now = 10.0

    def __call__(self):
        return self.now

    def tick(self, n=2):
        self.now += n


class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.clock = FakeClock()
        self.db = Path(self.tmp.name) / 'local.sqlite3'
        self.monitor = LocalMonitor(self.db, clock=self.clock)
        self.errors = 0

    def tearDown(self):
        self.tmp.cleanup()

    def measure(self, download=.5, upload=.2, up=True, util=1.0, adapter='Wi-Fi'):
        frame = {
            'name': adapter, 'is_up': up, 'rate_ready': up,
            'download_mbps': download if up else 0,
            'upload_mbps': upload if up else 0,
            'link_utilization_pct': util if up else None,
            'speed_mbps': 100,
            'errors_in': self.errors, 'errors_out': 0,
        }
        self.monitor.process([frame], adapter, 'Wi-Fi')
        self.clock.tick()
        return self.monitor.status()

    def warm(self):
        for _ in range(MIN_BASELINE):
            self.measure()

    def test_cold_start_not_falsely_anomalous(self):
        for _ in range(MIN_BASELINE - 1):
            self.measure(download=30)
        s = self.monitor.status()
        self.assertEqual(s['baseline']['phase'], 'learning')
        self.assertEqual(s['summary']['active'], 0)
        self.measure(download=30)
        self.assertEqual(self.monitor.status()['baseline']['phase'], 'ready')

    def test_spike_requires_two_measurements_and_provides_evidence(self):
        self.warm()
        self.measure(download=25)
        self.assertEqual(self.monitor.status()['summary']['active'], 0)
        s = self.measure(download=27)
        self.assertEqual(s['summary']['active'], 1)
        a = s['alerts'][0]
        self.assertEqual(a['rule_id'], 'traffic_spike')
        self.assertEqual(a['source'], 'real')
        self.assertGreater(a['evidence']['observed_mbps'], a['evidence']['baseline_median_mbps'])
        for _ in range(6):
            self.measure(download=25)
        self.assertEqual(self.monitor.status()['summary']['active'], 1)

    def test_spike_recovers_on_three_normal_measurements(self):
        self.warm()
        self.measure(download=25)
        self.measure(download=26)
        for _ in range(3):
            s = self.measure()
        self.assertEqual(s['summary']['active'], 0)
        self.assertEqual(s['alerts'][0]['status'], 'resolved')

    def test_high_utilization_three_samples_and_recovery(self):
        self.warm()
        for _ in range(2):
            self.measure(download=1, util=95)
        self.assertEqual(self.monitor.status()['summary']['active'], 0)
        s = self.measure(download=1, util=95)
        self.assertEqual(s['alerts'][0]['rule_id'], 'high_utilization')
        for _ in range(3):
            s = self.measure()
        self.assertEqual(s['summary']['active'], 0)

    def test_down_link_raises_critical_then_recovers(self):
        self.measure()
        s = self.measure(up=False)
        self.assertEqual(s['alerts'][0]['rule_id'], 'link_down')
        self.assertEqual(s['alerts'][0]['severity'], 'critical')
        s = self.measure()
        self.assertEqual(s['summary']['active'], 0)

    def test_os_error_deltas_and_no_repeat_when_counters_stable(self):
        self.measure()
        self.errors += 5
        s = self.measure()
        self.assertEqual(s['alerts'][0]['rule_id'], 'interface_errors')
        s = self.measure()
        self.assertEqual(s['summary']['active'], 1)
        s = self.measure()
        self.assertEqual(s['summary']['active'], 0)

    def test_settings_validated_and_persisted(self):
        new = self.monitor.save_rules({'spike_enabled': False, 'cooldown_seconds': 120})
        self.assertFalse(new['spike_enabled'])
        self.assertEqual(LocalMonitor(self.db, clock=self.clock).rules()['cooldown_seconds'], 120)
        with self.assertRaises(ValueError):
            self.monitor.save_rules({'high_util_pct': 900})
        with self.assertRaises(ValueError):
            self.monitor.save_rules({'spike_min_ratio': float('nan')})
        with self.assertRaises(ValueError):
            self.monitor.save_rules({'custom_remote_host': 'example.com'})
        self.assertFalse(self.monitor.rules()['spike_enabled'])

    def test_acknowledge_and_manual_resolve_do_not_reopen_while_spike_continues(self):
        self.warm()
        self.measure(download=20)
        s = self.measure(download=21)
        alert_id = s['alerts'][0]['id']
        self.monitor.acknowledge(alert_id)
        self.assertEqual(self.monitor.status()['alerts'][0]['status'], 'acknowledged')
        self.monitor.resolve(alert_id)
        for _ in range(5):
            s = self.measure(download=19)
        self.assertEqual(s['summary']['active'], 0)
        self.assertEqual(s['alerts'][0]['status'], 'resolved')

    def test_separate_explicit_test_alert_and_export(self):
        self.measure()
        outcome = self.monitor.test_alert()
        self.assertEqual(outcome['source'], 'TEST_ONLY')
        alerts = self.monitor.status()['alerts']
        self.assertEqual(alerts[0]['source'], 'test')
        self.assertIn('not real telemetry', alerts[0]['title'])
        rows = list(csv.DictReader(io.StringIO(self.monitor.export_csv())))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['Source'], 'test')
        self.monitor.resolve(outcome['id'])
        self.assertEqual(self.monitor.status()['summary']['active'], 0)

    def test_pausing_monitoring_resolves_open_alerts(self):
        self.warm()
        self.measure(download=20)
        self.measure(download=21)
        s = self.monitor.status()
        self.assertEqual(s['summary']['active'], 1)
        self.monitor.save_rules({'enabled': False})
        self.assertEqual(self.monitor.status()['summary']['active'], 0)
        self.assertEqual(self.measure(download=99)['baseline']['phase'], 'paused')

    def test_link_down_in_auto_mode_preserves_last_selected(self):
        self.monitor.process([dict(name='Wi-Fi', is_up=True, rate_ready=True, download_mbps=1,
                                   upload_mbps=0, link_utilization_pct=2, speed_mbps=100,
                                   errors_in=0, errors_out=0)], 'Wi-Fi', 'auto')
        self.monitor.process([dict(name='Wi-Fi', is_up=False, rate_ready=False, download_mbps=0,
                                   upload_mbps=0, link_utilization_pct=None, speed_mbps=100,
                                   errors_in=0, errors_out=0)], None, 'auto')
        self.assertEqual(self.monitor.status()['alerts'][0]['rule_id'], 'link_down')


    def test_missing_os_interface_reports_missing_not_fake_traffic(self):
        self.measure()
        self.monitor.process([], None, 'auto')
        a = self.monitor.status()['alerts'][0]
        self.assertEqual(a['rule_id'], 'link_down')
        self.assertTrue(a['evidence']['missing_from_os'])
        self.assertIn('no longer enumerated', a['detail'])

    def test_repeated_spikes_are_rate_limited(self):
        self.warm()
        self.measure(download=28)
        self.measure(download=30)
        for _ in range(3):
            self.measure()
        self.measure(download=26)
        self.measure(download=28)
        self.assertEqual(self.monitor.status()['summary']['total'], 1)
        for _ in range(3):
            self.measure()
        self.clock.tick(100)
        self.measure(download=26)
        self.measure(download=28)
        self.assertEqual(self.monitor.status()['summary']['total'], 2)

    def test_disabling_individual_rule_closes_its_incident(self):
        self.measure(up=False)
        self.assertEqual(self.monitor.status()['summary']['active'], 1)
        self.monitor.save_rules({'link_down_enabled': False})
        self.assertEqual(self.monitor.status()['summary']['active'], 0)
        self.assertEqual(self.monitor.status()['alerts'][0]['resolution'], 'Rule disabled')


if __name__ == '__main__':
    unittest.main()
