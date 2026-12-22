# Financial research and market data

I wanted to reconstruct what an analyst could have known on a particular day. Two things made that harder than I expected. A company can publish a new version of an old figure, and a price update can arrive too late for the window it belongs to.

I’m [Narendranath Edara](https://narendranathe.github.io/). I work on reporting systems at ExponentHR. These are independent experiments with public filings and simulated market data.

**Follow a decision from input to result**

- [Which filing was public that day?](projects/filing-lens/design.md) See why I kept two dates and chose a small classifier. [Change the cutoff and hosting assumptions](https://narendranathe.github.io/case-studies/filing-lens/).
- [Could the desk trust the last price?](projects/feed-watch/design.md) Compare the Spark window test with a separate delay forecast. [Advance the clock and price the storage](https://narendranathe.github.io/case-studies/market-data/).

| Project | Implementation | Tests | GitHub Actions |
| --- | --- | --- | --- |
| [Filing Lens](projects/filing-lens/) | [SEC retrieval](projects/filing-lens/engine.mjs) · [MCP tools](projects/filing-lens/ops/tools_server.py) | [Filing cutoffs and citations](projects/filing-lens/tests.mjs) | [Run](https://github.com/narendranathe/portfolio-risk-analytics/actions/runs/51125649071) |
| [Portfolio Risk Analytics](src/streaming/) | [PySpark windows](src/streaming/spark_kafka_consumer.py) · [Delta Lake writer](src/streaming/delta_lake_writer.py) | [Delayed tick replay](tests/test_market_windows.py) | [Runs](https://github.com/narendranathe/portfolio-risk-analytics/actions/workflows/market-windows.yml) |
| [Feed Watch](projects/feed-watch/) | [Late feed monitor](projects/feed-watch/feed_watch.py) | [Forecasts and alerts](projects/feed-watch/test_feed_watch.py) | [Run](https://github.com/narendranathe/portfolio-risk-analytics/actions/runs/50922301008) |

## [Filing Lens](projects/filing-lens/)

NVIDIA’s annual report showed $11.93 in diluted earnings per share for fiscal 2024. A year later it showed $1.19 for the same year. There had been a ten-for-one stock split in between. Change the date in Filing Lens and you can read the filing behind each figure.

[Try it live](https://financial-data-lab.narendranath9.chatgpt.site/) · [Architecture, tests and MCP tools](projects/filing-lens/) · [Public API](https://financial-data-lab.narendranath9.chatgpt.site/api/filings?ticker=NVDA&year=2024&asOf=2024-02-21&query=eps)

## Portfolio risk analytics with PySpark and Kafka

A simulated trade occurs at 10:00:04 and reaches Spark at 10:00:07. Should it count in the first five seconds of the minute or the next five? The answer depends on whether the question concerns the market or the pipeline.

I built separate streaming and reporting examples to explore that distinction. I used PySpark and Spark Structured Streaming to group Kafka ticks into five-second windows by processing time. A separate Delta Lake writer records event time, Kafka time and ingestion time in a Delta table. That lets me trace where an update was delayed. A separate API calculates historical value at risk (VaR) from price series.

[Design notes](https://narendranathe.github.io/portfolio-risk.html) · [Streaming job](src/streaming/spark_kafka_consumer.py) · [Delta writer](src/streaming/delta_lake_writer.py) · [FastAPI service](src/api/main.py)

## [Can we warn about a late feed?](projects/feed-watch/)

If the price on a dashboard hasn’t moved, how long should you wait before checking the feed? I tested four forecasts on 2,063 simulated price updates captured through Kinesis. All four missed every one of the six late arrivals in the test set. I added a separate monitor for delays and for symbols that go quiet.

Run `python3 projects/feed-watch/feed_watch.py` from the repository root with Python 3.11+ and NumPy.

[Project and tests](projects/feed-watch/) · [Example output](projects/feed-watch/example.json) · [Portfolio case study](https://narendranathe.github.io/case-studies/#lstm) · [Interactive demo](https://narendranathe.github.io/lab/#lstm) · [Watch MP4](https://narendranathe.github.io/static/demos/lstm.mp4)

## What each component reads and writes

| Component | Input | Output |
| --- | --- | --- |
| [Producer](src/streaming/kafka_producer.py) | [Simulated market data](src/data_ingestion/market_data_simulator.py) | The Kafka topic `market-data` |
| Spark Structured Streaming | Kafka ticks | Console updates with count, volume and price statistics by symbol in five-second windows |
| Delta writer | The same Kafka topic | Append-only bronze records with original, Kafka and ingestion timestamps |
| FastAPI | Most recently modified CSV under `data/processed/`, generated sample prices on fallback, or an explicit request | Per-symbol estimates and WebSocket updates |
| [Streamlit](src/dashboard/app.py) | API responses | A dashboard with estimates by symbol |

The API does not read the Delta table. A running dashboard is independent of the streaming jobs. On a missing or unreadable CSV the service can switch to generated data, so a fresh response alone cannot establish data freshness.

## Try the API first

Use a Python 3.11 environment from the repository root. For the API and dashboard you can install just their dependencies.

```bash
python -m pip install fastapi "uvicorn[standard]" numpy pandas requests streamlit plotly
python -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```

In another terminal, pass ten prices in order. The response should report ten observations and a current price of 104.

```bash
curl -X POST http://127.0.0.1:8000/var/calculate \
  -H "Content-Type: application/json" \
  -d '{"symbol":"DEMO","prices":[100,101,99,102,101,103,105,102,103,104]}'
python -m streamlit run src/dashboard/app.py
```

The [calculation](src/risk_engine/simple_var.py) takes consecutive returns, computes their fifth and first percentiles and scales their absolute magnitudes by the latest price. `GET /portfolio/var` returns a collection of symbol-level results. It does not combine holdings into a weighted portfolio or calculate risk contributions.

## Replay five ticks without a Kafka broker

The [test](tests/test_market_windows.py) feeds a temporary JSON file to Spark Structured Streaming. It uses the same aggregation as the Kafka consumer and fixes the processing timestamps so you can repeat the run. A trade made at 10:00:04 arrives at 10:00:07. In the 10:00:05 window, that trade and one other trade for symbol A have an average price of 103 and a combined volume of 8. A trade for symbol B stays separate.

From the repository root, use Python 3.11 and Java 17 in a fresh environment.

```sh
python -m pip install pyspark==3.5.0
python -B -m unittest discover -s tests -p test_market_windows.py -v
```

This checks the five-second window boundaries, aggregation and symbol isolation. Kafka transport, Delta persistence and recovery from a failed checkpoint need separate tests.

## Run the stream separately

The streaming scripts use local Spark and a Kafka broker on port 9092. Review the Windows-specific Java, Hadoop, storage and checkpoint paths in the scripts before starting. Use a compatible Java installation and matching Spark and Delta package versions. The [Delta script](src/streaming/delta_lake_writer.py) declares its own JVM packages.

```bash
docker compose up -d zookeeper kafka
python -m pip install kafka-python pyspark==3.5.0 delta-spark==3.1.0
python -m src.streaming.kafka_producer
```

While the producer is running, launch each consumer in its own terminal. Both read from the latest offsets, so let the producer continue emitting ticks.

```bash
python -m src.streaming.spark_kafka_consumer
python -m src.streaming.delta_lake_writer
```

The windowed job uses a ten-second watermark on processing time. The example tick goes into the window beginning at 10:00:05. To reconstruct market activity, I would parse the event timestamp, define how much lateness the report tolerates and compare the resulting windows with replays of the raw records.

## What I would validate next

- Compare input and persisted event counts across a restart with the same checkpoint.
- Surface the timestamp and source of each price series in the API response. Require explicit opt-in to simulated data.
- Check sort order and missing intervals before calculating returns.

[Setup troubleshooting](TROUBLESHOOTING.md) · [Separate AWS notes](README_AWS.md) · [More engineering work](https://narendranathe.github.io/)

## License

MIT
