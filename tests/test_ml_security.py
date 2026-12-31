"""Deterministic ML tests with local synthetic fixture rows (not production events)."""
import sqlite3
import random
import tempfile
import unittest
from pathlib import Path
from backend.ml_security import TrafficML,ML_AVAILABLE,MIN_SAMPLES


@unittest.skipUnless(ML_AVAILABLE,'scikit-learn not installed')
class TrafficMLTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/'data.sqlite3'
        self.ml=TrafficML(self.path)
        self.adapter='Ethernet-Test'
        self.make_samples()
    def tearDown(self):self.tmp.cleanup()
    def make_samples(self):
        rng=random.Random(93)
        con=sqlite3.connect(self.path)
        con.execute('''CREATE TABLE local_samples (
          id INTEGER PRIMARY KEY AUTOINCREMENT, recorded_at TEXT NOT NULL,
          recorded_unix REAL NOT NULL, adapter TEXT NOT NULL, is_up INTEGER NOT NULL,
          download_mbps REAL NOT NULL, upload_mbps REAL NOT NULL,
          download_pps REAL NOT NULL,upload_pps REAL NOT NULL)''')
        for i in range(82):
            rx=max(.01,.7+rng.gauss(0,.13))
            tx=max(.01,.2+rng.gauss(0,.05))
            con.execute('''INSERT INTO local_samples(recorded_at,recorded_unix,adapter,is_up,download_mbps,
                          upload_mbps,download_pps,upload_pps) VALUES (?,?,?,?,?,?,?,?)''',
                        ('2026-12-31T12:00:00Z',10000+i*2,self.adapter,1,rx,tx,rx*100+rng.random()*7,tx*100+rng.random()*4))
        con.commit();con.close()
    def test_min_samples_and_training_data_source(self):
        self.assertEqual(self.ml.status(self.adapter)['available_samples'],82)
        with self.assertRaises(ValueError):self.ml.train('Unknown-Adapter')
        result=self.ml.train(self.adapter)
        self.assertEqual(result['model'],'IsolationForest')
        self.assertEqual(result['fit_samples'],65)
        self.assertEqual(result['holdout_samples'],17)
        self.assertTrue(self.ml.status(self.adapter)['ready'])
        self.assertFalse(self.ml.status('Other')['ready'])

    def test_real_outlier_confirmation_and_resolution(self):
        self.ml.train(self.adapter)
        sample={'name':self.adapter,'is_up':True,'rate_ready':True,
                'download_mbps':100,'upload_mbps':55,'download_pps':15000,'upload_pps':7000,'sampled_at':'2026-12-31T12:05:00Z'}
        for _ in range(3):self.ml.process([sample],self.adapter,'auto')
        events=self.ml.events()
        self.assertEqual(len(events),1)
        self.assertLess(events[0]['score'],0)
        self.assertIn('REAL_LOCAL_ML',self.ml.csv_export())
        self.ml.acknowledge(events[0]['id'])
        self.assertIsNotNone(self.ml.events()[0]['acknowledged_at'])
        self.ml.resolve(events[0]['id'])
        self.assertIsNotNone(self.ml.events()[0]['resolved_at'])
        self.assertEqual(len(self.ml.events()),1)

    def test_benchmark_explicitly_synthetic(self):
        self.ml.train(self.adapter)
        r=self.ml.benchmark()
        self.assertEqual(r['evaluation_type'],'SYNTHETIC_SPIKE_BENCHMARK_ONLY')
        self.assertFalse(r['real_attack_labels'])
        self.assertEqual(r['natural_holdout_samples'],17)
        self.assertGreater(r['injected_spike_samples'],0)
        self.assertGreaterEqual(r['precision_on_injected_spikes'],0.)
        self.assertLessEqual(r['precision_on_injected_spikes'],1.)
        self.assertEqual(len(self.ml.events()),0)

    def test_restart_does_not_load_untrusted_model_pickle(self):
        self.ml.train(self.adapter)
        restarted=TrafficML(self.path)
        self.assertFalse(restarted.status(self.adapter)['ready'])
        self.assertEqual(restarted.events(),[])


if __name__=='__main__':unittest.main()
