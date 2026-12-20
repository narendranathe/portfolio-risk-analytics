import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from feed_watch import (CAPTURE, ROOT, Watchdog, backtest, lab_forecast, metrics,
                        read_lags, run, windows)


class WatchTest(unittest.TestCase):
    def test_capture(self):
        report = run()
        expected = json.loads((ROOT/'example.json').read_text())
        self.assertEqual(report['records'], 2063)
        self.assertEqual(report['test_breaches'], 6)
        self.assertEqual(report['selected_on_validation'], 'linear')
        self.assertEqual(report['observed_late_ticks'], 34)
        for kind, scores in report['test'].items():
            self.assertEqual(scores['early_warnings']+scores['misses'], 6)
            self.assertAlmostEqual(scores['mae_ms'], expected['test'][kind]['mae_ms'], places=3)
        self.assertEqual(report['targets'], {'train':1233,'validation':411,'test':411})

    def test_future_changes_cannot_select_a_model(self):
        ms = np.arange(320) % 17 + 95.
        raw = windows(ms)
        self.assertEqual(raw[0].tolist(), list(range(95,104)))
        a = backtest(ms)
        ms[-50:] = 300
        b = backtest(ms)
        self.assertEqual(a['validation_mae_ms'], b['validation_mae_ms'])
        self.assertEqual(a['selected_on_validation'], b['selected_on_validation'])
        self.assertNotEqual(a['test_breaches'], b['test_breaches'])

    def test_exact_cutoff_and_confusion_counts(self):
        m = metrics(np.array([110, 120, 100, 120]), np.array([110, 111, 112, 85]), 110)
        self.assertEqual([m[k] for k in ('early_warnings','misses','false_alarms')], [1,1,1])

    def test_late_and_silent_are_independent(self):
        start = datetime(2026,1,1,tzinfo=timezone.utc)
        w = Watchdog()
        w.observe('a', start, 110, '1')
        w.observe('b', start, 111, '2')
        self.assertEqual(w.status(start+timedelta(seconds=1))['investigate'], ['b'])
        self.assertEqual(w.status(start+timedelta(seconds=2))['investigate'], ['a','b'])
        with self.assertRaises(ValueError):
            w.status(start-timedelta(milliseconds=1))

    def test_watch_capture(self):
        w = Watchdog()
        read_lags(CAPTURE, w)
        expected = json.loads((ROOT/'watch.json').read_text())
        self.assertEqual(w.status(datetime.fromisoformat(expected['as_of'])), expected)

    def test_duplicate_conflict_skew_and_bad_clocks(self):
        header = 'symbol,sequence_number,timestamp,kinesis_timestamp\n'
        good = 'x,1,2025-01-01T10:00:00,2025-01-01T10:00:00.105-06:00\n'
        with TemporaryDirectory() as root:
            f = Path(root)/'events.csv'
            f.write_text(header + good*2)
            self.assertEqual(read_lags(f)[2], 1)
            self.assertAlmostEqual(read_lags(f)[0][0], 105.)
            for bad in (good.replace('.105','.106'), good.replace('-06:00',''),
                        good.replace('00,2025','01,2025'),good.replace(',1,',',2,').replace('.105','.100')):
                f.write_text(header + good + bad)
                with self.assertRaises(ValueError):
                    read_lags(f)

    def test_synthetic_lab_parity(self):
        cases = json.loads((ROOT/'lstm.json').read_text())['demos']
        for item in cases:
            result = lab_forecast(','.join(map(str,item['seq'])))
            self.assertAlmostEqual(result['forecast_minutes'], item['forecast'], places=3)
            self.assertAlmostEqual(result['reset_minutes'], item['reset'], places=3)

    def test_reject_invalid_inputs(self):
        for s in ('1,2', '1,2,3,4,5,6,7,nan', '1,2,3,4,5,6,7,45'):
            with self.assertRaises(ValueError):
                lab_forecast(s)
        with self.assertRaises(ValueError):
            windows(np.zeros(70))
        with self.assertRaises(ValueError):
            Watchdog(float('nan'))


if __name__ == '__main__':
    unittest.main()
