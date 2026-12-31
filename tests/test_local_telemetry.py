"""Deterministic tests; no physical adapters or network operations required."""
import csv
import io
import socket
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

from backend.local_telemetry import LocalTelemetry


class FakeClock:
    def __init__(self):
        self.value = 50.0

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


class FakePsutil:
    def __init__(self):
        self.rx = 2_000_000
        self.tx = 1_000_000
        self.pr = 100
        self.pt = 80
        self.up = True

    def net_io_counters(self, pernic=False):
        assert pernic is True
        return {
            'Wi-Fi': NS(bytes_recv=self.rx, bytes_sent=self.tx,
                        packets_recv=self.pr, packets_sent=self.pt,
                        errin=1, errout=2, dropin=0, dropout=0),
            'Loopback': NS(bytes_recv=100, bytes_sent=100,
                           packets_recv=1, packets_sent=1,
                           errin=0, errout=0, dropin=0, dropout=0)
        }

    def net_if_stats(self):
        return {
            'Wi-Fi': NS(isup=self.up, speed=100, mtu=1500),
            'Loopback': NS(isup=True, speed=0, mtu=65535),
        }

    def net_if_addrs(self):
        return {
            'Wi-Fi': [NS(family=socket.AF_INET, address='192.168.1.5')],
            'Loopback': [NS(family=socket.AF_INET, address='127.0.0.1')],
        }


class LiveTelemetryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.provider = FakePsutil()
        self.clock = FakeClock()
        self.db = Path(self.tmp.name) / 'real.sqlite3'
        self.telemetry = LocalTelemetry(self.db, provider=self.provider, clock=self.clock)

    def tearDown(self):
        self.telemetry.stop()
        self.tmp.cleanup()

    def _second(self):
        self.clock.advance(2.0)
        self.provider.rx += 500_000
        self.provider.tx += 250_000
        self.provider.pr += 100
        self.provider.pt += 80
        self.assertTrue(self.telemetry.collect_once())

    def test_counter_deltas_produce_correct_measured_rates(self):
        self.telemetry.collect_once()
        first = self.telemetry.status()
        self.assertEqual(first['origin'], 'this_computer')
        self.assertEqual(first['selected_adapter'], 'Wi-Fi')
        self.assertFalse(first['current']['rate_ready'])
        self.assertEqual(first['history'], [])
        self._second()
        live = self.telemetry.status()
        self.assertAlmostEqual(live['current']['download_mbps'], 2.0)
        self.assertAlmostEqual(live['current']['upload_mbps'], 1.0)
        self.assertAlmostEqual(live['current']['download_pps'], 50.0)
        self.assertEqual(live['current']['ipv4'], '192.168.1.5')
        self.assertEqual(live['current']['link_utilization_pct'], 3.0)
        self.assertEqual(len(live['history']), 1)

    def test_adapter_selection_and_persistence(self):
        self.telemetry.collect_once()
        self.assertEqual(self.telemetry.set_adapter('Wi-Fi')['selection'], 'Wi-Fi')
        with self.assertRaises(ValueError):
            self.telemetry.set_adapter('unknown-device')
        reloaded = LocalTelemetry(self.db, provider=self.provider, clock=self.clock)
        reloaded.collect_once()
        self.assertEqual(reloaded.status()['selection'], 'Wi-Fi')
        self.telemetry.set_adapter('auto')
        self.assertEqual(self.telemetry.status()['selection'], 'auto')

    def test_csv_has_samples_and_no_packet_payloads(self):
        self.telemetry.collect_once()
        self._second()
        rows = list(csv.DictReader(io.StringIO(self.telemetry.export_csv())))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['Adapter'], 'Wi-Fi')
        self.assertEqual(float(rows[0]['Download (Mbps)']), 2.0)
        self.assertNotIn('payload', self.telemetry.export_csv().lower())

    def test_counter_reset_does_not_generate_negative_rate(self):
        self.telemetry.collect_once()
        self._second()
        self.clock.advance(2)
        self.provider.rx = 100
        self.provider.tx = 100
        self.telemetry.collect_once()
        s = self.telemetry.status()
        self.assertFalse(s['current']['rate_ready'])
        self.assertEqual(s['current']['download_mbps'], 0)
        self.assertEqual(len(s['history']), 1)

    def test_link_down_and_invalid_window(self):
        self.telemetry.collect_once()
        self._second()
        self.provider.up = False
        self.clock.advance(2)
        self.telemetry.collect_once()
        s = self.telemetry.status()
        self.assertIsNone(s['selected_adapter'])
        self.telemetry.set_adapter('Wi-Fi')
        s = self.telemetry.status()
        self.assertFalse(s['current']['is_up'])
        self.assertEqual(s['current']['download_mbps'], 0)
        with self.assertRaises(ValueError):
            self.telemetry.status('1year')
        with self.assertRaises(ValueError):
            self.telemetry.export_csv('1year')


if __name__ == '__main__':
    unittest.main()
