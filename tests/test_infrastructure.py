"""Deterministic unit tests: no remote traffic or SNMP credentials required."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.infrastructure import InfrastructureMonitor, valid_ip, snmp_once, MAX_TARGETS


class FakeProbe:
    def __init__(self, values=None):
        self.values = list(values or ['reachable'])
        self.ips = []

    def __call__(self, ip):
        self.ips.append(ip)
        value = self.values.pop(0) if self.values else 'reachable'
        return {'result': value, 'latency_ms': 1.5 if value == 'reachable' else None,
                'detail': 'Fake single target result', 'sys_name': None, 'sys_uptime': None}


class InfrastructureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fake = FakeProbe()
        self.clock = [100.0]
        self.mon = InfrastructureMonitor(Path(self.tmp.name)/'infra.db',
                                         ping=self.fake, snmp=self.fake,
                                         monotonic=lambda: self.clock[0])

    def tearDown(self):
        self.mon.stop()
        self.tmp.cleanup()

    def add(self, ip='127.0.0.1', method='icmp'):
        return self.mon.add_target('My test router', ip, 'router', method, True)

    def advance(self, seconds=10):
        self.clock[0] += seconds

    def test_rejects_unapproved(self):
        with self.assertRaisesRegex(ValueError, 'Confirm'):
            self.mon.add_target('Router', '127.0.0.1', 'router', 'icmp', False)
        self.assertEqual(self.mon.status()['summary']['total'], 0)
        self.assertEqual(self.fake.ips, [])

    def test_ipv4_allowlist_and_no_dns(self):
        for ip in ['8.8.8.8', '1.1.1.1', '169.254.169.254', 'example.com',
                   '192.168.1.0/24', '127.0.0.1; whoami', '224.0.0.1', '0.0.0.0',
                   '127.0.0.255', '192.168.1.255']:
            with self.subTest(ip=ip), self.assertRaises(ValueError):
                valid_ip(ip)
        for ip in ['127.0.0.1', '192.168.1.1', '10.13.8.3', '172.16.32.21']:
            self.assertEqual(valid_ip(ip), ip)

    def test_add_duplicate_and_max(self):
        self.add()
        with self.assertRaisesRegex(ValueError, 'already configured'):
            self.add()
        for i in range(2, MAX_TARGETS+1):
            self.add(f'10.0.0.{i}')
        with self.assertRaisesRegex(ValueError, 'Maximum'):
            self.add('10.0.0.27')

    def test_check_and_history_persist(self):
        dev = self.add()
        res = self.mon.check_target(dev['id'])
        self.assertEqual(res['result'], 'reachable')
        status = self.mon.status(dev['id'])
        self.assertEqual(status['summary']['responding'], 1)
        self.assertEqual(status['history'][-1]['latency_ms'], 1.5)
        self.assertEqual(self.fake.ips, ['127.0.0.1'])

    def test_rate_limits_repeated_manual_checks(self):
        dev = self.add()
        self.mon.check_target(dev['id'])
        limited = self.mon.check_target(dev['id'])
        self.assertEqual(limited['result'], 'rate_limited')
        self.assertEqual(len(self.fake.ips), 1)
        self.advance()
        self.mon.check_target(dev['id'])
        self.assertEqual(len(self.fake.ips), 2)

    def test_two_failures_alert_and_recovery(self):
        self.fake.values = ['no_reply', 'no_reply', 'no_reply', 'reachable']
        d = self.add()
        for i in range(4):
            self.mon.check_target(d['id'])
            self.advance()
            if i == 0:
                self.assertEqual(self.mon.status()['summary']['active_alerts'], 0)
            if i == 1:
                self.assertEqual(self.mon.status()['summary']['active_alerts'], 1)
        out = self.mon.status(d['id'])
        self.assertEqual(len(out['alerts']), 1)
        self.assertEqual(out['summary']['active_alerts'], 0)
        self.assertIsNotNone(out['alerts'][0]['resolved_at'])

    def test_alert_acknowledge_and_csv(self):
        self.fake.values=['no_reply','no_reply']
        d=self.add()
        self.mon.check_target(d['id']);self.advance();self.mon.check_target(d['id'])
        a=self.mon.status()['alerts'][0]
        self.assertTrue(self.mon.acknowledge(a['id'])['ok'])
        self.assertIsNotNone(self.mon.status()['alerts'][0]['acknowledged_at'])
        content=self.mon.csv_export()
        self.assertIn('private_ipv4',content)
        self.assertIn('127.0.0.1',content)
        with self.assertRaises(KeyError):self.mon.acknowledge(9999)

    def test_pause_resume_delete(self):
        dev=self.add()
        self.mon.set_enabled(dev['id'],False)
        self.assertEqual(self.mon.check_target(dev['id'])['result'],'paused')
        self.assertEqual(self.fake.ips, [])
        self.mon.set_enabled(dev['id'],True)
        self.mon.check_target(dev['id'])
        self.mon.remove_target(dev['id'])
        self.assertEqual(self.mon.status()['summary']['total'],0)
        self.assertEqual(self.mon.status()['alerts'],[])

    def test_poll_only_registered_targets(self):
        self.mon.run_cycle()
        self.assertEqual(self.fake.ips,[])
        self.add()
        self.mon.run_cycle()
        self.assertEqual(self.fake.ips,['127.0.0.1'])

    def test_snmps_missing_env_is_safe(self):
        with patch.dict(os.environ, {}, clear=True):
            r=snmp_once('127.0.0.1')
        self.assertEqual(r['result'],'not_configured')
        self.assertIn('no request',r['detail'])

    def test_restart_resolves_old_open_alarm(self):
        self.fake.values=['no_reply','no_reply']
        d=self.add()
        self.mon.check_target(d['id']);self.advance();self.mon.check_target(d['id'])
        self.assertEqual(self.mon.status()['summary']['active_alerts'],1)
        other=InfrastructureMonitor(self.mon.db_path,ping=self.fake,snmp=self.fake)
        self.assertEqual(other.status()['summary']['active_alerts'],0)


if __name__=='__main__':unittest.main()
