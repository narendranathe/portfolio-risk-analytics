"""Backtest a one-record-ahead warning against recorded Kinesis traffic."""
from __future__ import annotations
import argparse
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path

import numpy as np
from train_lstm import forward, train, LOOKBACK, SEED

ROOT = Path(__file__).resolve().parent
CAPTURE = ROOT.parents[1] / 'data/processed/kinesis_data_20251226_151429.csv'


def read_lags(path, watchdog=None):
    # The simulator records a local wall time. The sample's arrival includes
    # an offset. For naive events assume the producer used that same offset.
    seen, lags, symbols, previous = {}, [], set(), None
    duplicates = 0
    with Path(path).open(encoding='utf-8', newline='') as src:
        for line, row in enumerate(csv.DictReader(src), 2):
            try:
                symbol = row['symbol'].strip()
                seq = row['sequence_number'].strip()
                timestamp = datetime.fromisoformat(row['timestamp'])
                arrival = datetime.fromisoformat(row['kinesis_timestamp'])
                if not (symbol and seq) or arrival.utcoffset() is None:
                    raise ValueError
                if timestamp.utcoffset() is None:
                    timestamp = timestamp.replace(tzinfo=arrival.tzinfo)
                when = arrival.astimezone(timezone.utc)
                ms = (when - timestamp.astimezone(timezone.utc)).total_seconds() * 1000
            except (TypeError, ValueError, AttributeError, KeyError) as err:
                raise ValueError(f'Invalid event or clock at line {line}') from err
            if seq in seen:
                if row != seen[seq]:
                    raise ValueError(f'Conflicting replay at line {line}')
                duplicates += 1
                continue
            if previous and when < previous:
                raise ValueError(f'Arrival order reversed at line {line}')
            if ms < 0:
                raise ValueError(f'Clock skew at line {line}')
            previous, seen[seq] = when, row
            if watchdog is not None:
                watchdog.observe(symbol, when, ms, seq)
            lags.append(ms)
            symbols.add(symbol)
    if not lags:
        raise ValueError('No ticks received')
    return np.array(lags), sorted(symbols), duplicates


class Watchdog:
    """Observe arrival lag and detect silence when a scheduler advances time."""
    def __init__(self, target_ms=110., silence_ms=1000.):
        if not all(math.isfinite(t) and t > 0 for t in (target_ms, silence_ms)):
            raise ValueError('Limits must be positive and finite')
        self.target, self.silence = target_ms, silence_ms
        self.latest = {}
        self.breaches = []

    def observe(self, symbol, when, ms, seq):
        self.latest[symbol] = (when, ms)
        if ms > self.target:
            self.breaches.append({'record': seq, 'symbol': symbol, 'lag_ms': round(ms, 3),
                                  'received': when.isoformat()})

    def status(self, at):
        if at.utcoffset() is None or not self.latest or any(at < t for t,_ in self.latest.values()):
            raise ValueError('Provide an offset-aware time at or after the last arrival')
        feeds = {}
        for symbol, (arrival, delay) in sorted(self.latest.items()):
            gap = (at-arrival).total_seconds()*1000
            state = 'silent' if gap > self.silence else 'late' if delay > self.target else 'current'
            feeds[symbol] = {'state': state, 'gap_ms': round(gap,3), 'lag_ms': round(delay,3)}
        return {'as_of': at.isoformat(), 'feeds': feeds,
                'investigate': [s for s, v in feeds.items() if v['state'] != 'current']}


def windows(ms):
    # Split by prediction timestamp. Only the eight preceding arrivals are inputs.
    if len(ms) < 256 or not np.isfinite(ms).all() or (ms < 0).any():
        raise ValueError('Need at least 256 nonnegative finite readings')
    return np.lib.stride_tricks.sliding_window_view(ms, LOOKBACK+1)


def metrics(pred, actual, threshold):
    alerts = pred > threshold
    late = actual > threshold
    return {
        'mae_ms': round(float(np.mean(np.abs(pred-actual))), 4),
        'early_warnings': int(np.sum(alerts & late)),
        'false_alarms': int(np.sum(alerts & ~late)),
        'misses': int(np.sum(~alerts & late))
    }


def backtest(ms, target=110.0):
    if not math.isfinite(target) or target <= 0:
        raise ValueError('Expected a positive limit in milliseconds')
    frames = windows(ms)
    n = len(frames)
    a, b = n*3//5, n*4//5
    # Fit normalization and parameters on the first partition only.
    past = ms[:a+LOOKBACK]
    center = np.median(past)
    scale = max(float(past.std()), 1.)
    inputs, labels = frames[:, :-1], frames[:, -1]
    x = (inputs-center)/scale
    y = (labels-center)/scale
    params = train(x[:a], y[:a, None], np.random.default_rng(SEED))
    design = np.column_stack([x, np.ones(n)])
    coef = np.linalg.lstsq(design[:a], y[:a], rcond=None)[0]
    predictions = {
        'last': inputs[:, -1],
        'median8': np.median(inputs, axis=1),
        'linear': np.maximum(0, design @ coef*scale + center),
        'lstm': np.maximum(0, forward(x, params)[0][:, 0]*scale+center)
    }
    validation = {name: float(np.abs(p[a:b]-labels[a:b]).mean())
                  for name, p in predictions.items()}
    chosen = min(validation, key=validation.get)
    test = {name: metrics(p[b:], labels[b:], target) for name, p in predictions.items()}
    latest = ms[-LOOKBACK:]
    norm = (latest-center)/scale
    forecast = {
        'last': latest[-1], 'median8': np.median(latest),
        'linear': np.r_[norm, 1.] @ coef * scale + center,
        'lstm': forward(norm[None, :], params)[0][0, 0]*scale+center
    }
    estimate = max(0., float(forecast[chosen]))
    return {
        'target_ms': target,
        'targets': {'train': a, 'validation': b-a, 'test': n-b},
        'validation_mae_ms': {k: round(v, 4) for k,v in validation.items()},
        'selected_on_validation': chosen,
        'test_breaches': int(np.sum(labels[b:]>target)),
        'test': test,
        'last_observed_ms': round(float(ms[-1]), 3),
        'next_estimate_ms': round(estimate, 3),
        'observed_breach': bool(ms[-1] > target),
        'next_warning': bool(estimate > target),
        'decision': ('Keep the observed-lag alarm. The selected forecast missed late records.'
                     if test[chosen]['misses'] else
                     'Keep the observed-lag alarm. Validate on longer captures before paging.')
    }


def run(path=CAPTURE, target=110.0):
    watch = Watchdog(target)
    lags, symbols, duplicates = read_lags(path, watch)
    return {'records': len(lags), 'duplicates_ignored': duplicates, 'symbols': symbols,
            'observed_late_ticks': len(watch.breaches),
            'first_observed_breach': next(iter(watch.breaches), None),
            'p95_ms': round(float(np.quantile(lags, .95)), 3),
            'peak_ms': round(float(lags.max()), 3), **backtest(lags, target)}


def lab_forecast(history):
    """Separate minute-scale experiment, using the exact portfolio weights."""
    values = np.array([float(v) for v in history.split(',')])
    if len(values) != LOOKBACK or not np.isfinite(values).all() or not np.all((0 <= values) & (values <= 32)):
        raise ValueError('Expected eight lag readings in the 0–32 minute training range')
    m = json.loads((ROOT/'lstm.json').read_text())
    params = [np.array(m['w']), np.array(m['b']), np.array(m['v'])[:,None], np.array([m['bias']])]
    def predict(reset):
        z = forward((values[None, :]-12)/12, params, reset)[0]
        return round(float(np.clip(z[0,0]*12+12,0,32)), 4)
    return {'synthetic_minutes': values.tolist(), 'forecast_minutes': predict(False),
            'reset_minutes': predict(True)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--csv', type=Path, default=CAPTURE)
    parser.add_argument('--target-ms', type=float, default=110.)
    parser.add_argument('--lab-minutes', help='Eight comma-separated values from the separate lab example')
    parser.add_argument('--as-of', help='Check for silent symbols at an ISO timestamp with offset')
    parser.add_argument('--silence-ms', type=float, default=1000.)
    args = parser.parse_args()
    try:
        if args.as_of and args.lab_minutes is not None:
            raise ValueError('Select one replay mode')
        if args.as_of:
            watch = Watchdog(args.target_ms, args.silence_ms)
            read_lags(args.csv, watch)
            report = watch.status(datetime.fromisoformat(args.as_of))
        elif args.lab_minutes is not None:
            report = lab_forecast(args.lab_minutes)
        else:
            report = run(args.csv, args.target_ms)
        print(json.dumps(report, indent=2, allow_nan=False))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
