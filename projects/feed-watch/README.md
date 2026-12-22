# Feed Watch

[Why I chose this design](design.md) · [Step through the example](https://narendranathe.github.io/case-studies/market-data/) · [Estimate the cost](https://narendranathe.github.io/case-studies/market-data/#estimate)

[Portfolio](https://narendranathe.github.io/#lstm) · [Case study](https://narendranathe.github.io/case-studies/#lstm) · [Try the LSTM](https://narendranathe.github.io/lab/#lstm) · [33-second MP4](https://narendranathe.github.io/static/demos/lstm.mp4) · [Backtest results](example.json)

A price can stay on screen long after the last update arrives. How would a trading desk know whether the market was quiet or the feed had stopped?

I started with a forecast. On average the predictions looked close, but all four methods missed the six late updates in the test. I added a second check that runs even when no new message arrives. It uses the time since the last update for each symbol, so silence itself can trigger a warning.

## Run the replay

From the repository root with Python 3.11+ in a virtual environment. NumPy is the only dependency. No AWS account or running stream is required.

```sh
cd projects/feed-watch
python3 -m pip install -r requirements.txt
python3 feed_watch.py
python3 feed_watch.py --as-of 2025-12-26T21:14:29.500Z
python3 -B -m unittest -v
```

The second command that runs the monitor advances the clock just past the end of the capture. [Its output](watch.json) flags AAPL, AMZN and JPM as silent. The other two symbols have arrived within the past second. This is a simulated interruption at the end of a recording.

## What happened

The [recorded Kinesis stream](../../data/processed/kinesis_data_20251226_151429.csv) contains **2,063 simulated ticks** across five symbols in about two minutes. The [simulator](../../src/data_ingestion/market_data_simulator.py) writes local event time without a zone. The [consumer](../../src/streaming/aws_kinesis/kinesis_consumer.py) records the stream’s approximate arrival time with its UTC offset. For this capture I assume the producer used the same offset. The difference estimates event-to-stream lag. Consumer backlog would require another measurement.

I set a 110 ms limit for this exercise. Thirty-four ticks exceeded it and the maximum lag was 333.33 ms. The last 411 targets contained six breaches.

| One-step forecast | Validation error, ms | Test error, ms | Breaches warned in advance | False alarms |
| --- | ---: | ---: | ---: | ---: |
| Last observation | 4.781 | 3.491 | 0 of 6 | 6 |
| Median of last eight | 3.119 | 2.462 | 0 of 6 | 0 |
| Linear regression | 3.078 | 2.418 | 0 of 6 | 0 |
| Eight-unit LSTM | 4.181 | 2.985 | 0 of 6 | 3 |

**Decision.** Linear regression had the smallest validation error. Even that model missed every test spike. I would keep forecasts off the paging path and alert on measured lag and silence. This short trace cannot establish how any model will handle a production incident.

## How the monitor works

```mermaid
flowchart TD
  A[Kinesis CSV] --> B[Check clocks and sequence IDs]
  B --> C[Event-to-arrival delay]
  B --> D[Last arrival by symbol]
  C --> E{Over 110 ms?}
  D --> F{Silent over 1 second?}
  E -->|Yes| G[Inspect delayed record]
  F -->|Yes| H[Inspect missing feed]
  C --> I[Chronological backtest]
  I --> J[Compare warnings and misses]
```

The [monitor](feed_watch.py) ignores exact replays, rejects conflicting sequence IDs, reversed arrival order and negative lag. The thresholds are examples. Use `--target-ms` and `--silence-ms` to change them. A scheduler can call `Watchdog.status(at)` even if no more records arrive. It checks previously observed symbols. Detecting a symbol that never started would require an expected-symbol roster.

To test a different capture, pass `--csv ticks.csv`. Include `symbol`, `sequence_number`, `timestamp` and `kinesis_timestamp`. Use a single globally ordered stream with unique sequence IDs and explicit timestamp offsets. For multiple shards, supply a composite shard/sequence key and merge arrivals first. The monitor runs on short captures as well. Training requires 256 or more records.

## How I evaluated the LSTM

For every arrival after the first eight, the model sees only the preceding eight delays across the stream. The 2,055 targets stay in order. The first 1,233 fit scaling and model weights, 411 select by mean absolute error, and 411 remain for a final test. A [regression test](test_feed_watch.py) changes future values and verifies that validation scores and model choice stay fixed. The NumPy training code checks analytical gradients against finite differences.

The **browser exercise** uses a different, synthetic minute-scale dataset to show how recurrent memory works. It uses [these saved weights](lstm.json). Recreate its familiar 14-minute comparison or retrain the minute model with the following commands.

```sh
python3 feed_watch.py --lab-minutes 3,4,5,7,9,10,12,14
python3 feed_watch.py --lab-minutes 25,24,23,21,19,18,16,14
python3 train_lstm.py
```

The two forecasts round to 15.2 and 12.9 minutes. Clearing state makes both 16.4. Retraining overwrites `lstm.json`. The Kinesis backtest trains separate weights from its own training partition.

[Training code](train_lstm.py) · [AWS Kinesis metrics](https://docs.aws.amazon.com/streams/latest/dev/monitoring-with-cloudwatch.html) · [Streaming architecture](../../README.md)
