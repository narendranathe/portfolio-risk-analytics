# Has the price held steady, or has the feed stopped?

[Interactive case study](https://narendranathe.github.io/case-studies/market-data/) · [Adjust the cost assumptions](https://narendranathe.github.io/case-studies/market-data/#estimate) · [Test run](https://github.com/narendranathe/portfolio-risk-analytics/actions/runs/50922301008)

A trader sees the same quote for a second. The market might be quiet. The last update might also be the last one the dashboard will ever get. A check that only runs when a message arrives can’t tell the trader to look.

At Missouri S&T I tuned monitoring thresholds because too many alerts required no action. I wanted to test a tougher version of that decision with simulated prices. Would I wake someone up on the strength of a forecast? [My monitoring work at Missouri S&T](https://narendranathe.github.io/#role-missouri)

## Who would use this?

A market data team could start with a stale quote warning. The same timer can check a warehouse feed that normally sends stock counts every minute.

## Which clock answers the question?

I use two independent replays. One tests how Spark groups trades. The other checks the health of a feed from a recorded Kinesis stream. They share a question about time and run on different inputs.

```mermaid
flowchart TD
  A["Recorded Kinesis arrivals"] --> B["Compare event and arrival clocks"]
  B --> C["Test forecasts on later targets"]
  B --> D["Check observed delay"]
  A --> E["Latest arrival for each symbol"]
  F["Independent clock"] --> G{"Silent for over a second?"}
  E --> G
  G -->|Yes| H["Investigate the feed"]
  D -->|Over threshold| H
  I["Separate five-tick file"] --> J["PySpark streaming aggregation"]
  J --> K["Assert four processing-time windows"]
```

For a desk I’d show the last update beside the price and flag stale symbols. I would measure feed health separately from the trade history used for research.

[Monitor](feed_watch.py) · [Window function](../../src/streaming/spark_kafka_consumer.py) · [Delta writer](../../src/streaming/delta_lake_writer.py)

## Engineering decisions

### Choose the window for the reader

For consumer activity I use processing time. For a price bar I’d use trade time, with a policy for late corrections. The PySpark test feeds temporary JSON into the same streaming aggregation as the Kafka consumer so I can freeze arrival times at a window boundary.

### Keep the original timestamps

A separate Delta Lake writer keeps event, Kafka and ingestion timestamps. This preserves the raw material for replay. The Spark test exercises the aggregation locally. It does not start a broker, write Delta tables or prove recovery across those services.

### Compare the LSTM with a cheap baseline

An LSTM carries a learned memory from one observation to the next. I tested an eight-unit network against the last value, a rolling median and linear regression. None warned about the six breaches. For paging, I’d use observed delay and a timer per symbol.

### Set limits by instrument

A one-second pause could be routine for a thinly traded symbol. I’d calibrate by session, subscribe to heartbeats, check sequence continuity and test disconnects before paging anyone.

## What I measured

The Spark test produced four windows from five ticks. In the separate feed recording, 34 of 2,063 ticks arrived over 110 ms late. At the final simulated clock check, three symbols crossed the silence threshold.

The recording spans about two minutes. Peak estimated lag was 333.33 ms. The producer timestamp has no zone, so I assumed the same offset as the arrival clock. The file takes 304,777 bytes, including its CSV header.

[Forecast results](https://github.com/narendranathe/portfolio-risk-analytics/blob/7ca6b219c4a52c86a95a6cdf0c079f1d97059d81/projects/feed-watch/example.json) · [Clock check](https://github.com/narendranathe/portfolio-risk-analytics/blob/7ca6b219c4a52c86a95a6cdf0c079f1d97059d81/projects/feed-watch/watch.json) · [Spark test](https://github.com/narendranathe/portfolio-risk-analytics/blob/7ca6b219c4a52c86a95a6cdf0c079f1d97059d81/tests/test_market_windows.py) · [Spark run](https://github.com/narendranathe/portfolio-risk-analytics/actions/runs/51130200939) · [Kafka consumer](https://github.com/narendranathe/portfolio-risk-analytics/blob/7ca6b219c4a52c86a95a6cdf0c079f1d97059d81/src/streaming/spark_kafka_consumer.py) · [Delta writer](https://github.com/narendranathe/portfolio-risk-analytics/blob/7ca6b219c4a52c86a95a6cdf0c079f1d97059d81/src/streaming/delta_lake_writer.py)

## How much history should the desk keep?

At 100 million ticks per day for 30 days, 304,777 ÷ 2,063 bytes per tick gives about 443.20 GB. At an assumed $0.02 per GB-month this comes to about $8.86 per month for storage alone.

I divided the CSV bytes by 2,063 and applied that average to the retained ticks. The monthly figure assumes $0.02 per decimal GB for a full month at steady state. Compression, replicas, streaming, query compute and egress change the bill. This is a sizing exercise using a tiny trace. These are example costs. I did not measure financial savings.

I’d keep recent ticks available for fast replay and measure how often people query older data before paying for a longer hot retention period.

## Reproduce the result

Use a clean Python 3.11 environment. The optional Spark replay at the end also needs Java 17. Neither test needs a cloud account.

```sh
git clone https://github.com/narendranathe/portfolio-risk-analytics.git
cd portfolio-risk-analytics
python3 -m pip install -r projects/feed-watch/requirements.txt
python3 projects/feed-watch/feed_watch.py --as-of 2025-12-26T21:14:29.500Z
(cd projects/feed-watch && python3 -B -m unittest -v)
# Optional Spark window replay
python3 -m pip install pyspark==3.5.0
python3 -B -m unittest discover -s tests -p test_market_windows.py -v
```

The eight feed tests should pass. Look for AAPL, AMZN and JPM in the silence warning. The Spark test prints the four expected symbol windows.

## What I would test before deployment

This capture can rule out relying on these forecasts for these six spikes. For live operations I’d need longer recordings, synchronized clocks, known disconnects and a separate measure of consumer backlog.

## Public reference points

Coinbase documents a heartbeat with sequence numbers and the last trade ID. Those are the signals I’d want before calling a gap a lost trade. Silence in my simulation only prompts an investigation.

[Coinbase Exchange heartbeat](https://docs.cdp.coinbase.com/exchange/websocket-feed/channels)
