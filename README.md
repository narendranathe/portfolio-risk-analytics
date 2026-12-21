# Financial research and market data engineering

## [Filing Lens](projects/filing-lens/)

A historical screen sees $11.93 in one filing and $1.19 in the next for the same fiscal year. Choose what an analyst could have known on a given date. The tool links the answer to SEC filings, checks units and refuses incomplete calculations.

[Try it live](https://financial-data-lab.narendranath9.chatgpt.site/) · [Architecture, tests and MCP tools](projects/filing-lens/) · [Public API](https://financial-data-lab.narendranath9.chatgpt.site/api/filings?ticker=NVDA&year=2024&asOf=2024-02-21&query=eps)

## Portfolio risk analytics with Spark and Kafka

A simulated trade occurs at 10:00:04 and reaches Spark at 10:00:07. Should it count in the first five seconds of the minute or the next five? The answer depends on whether the question concerns the market or the pipeline.

I built separate streaming and reporting examples to explore that distinction. The streaming job groups ticks by processing time. A Delta Lake writer preserves their original timestamps. A separate API calculates historical value at risk (VaR) from price series.

[Design notes](https://narendranathe.github.io/portfolio-risk.html) · [Streaming job](src/streaming/spark_kafka_consumer.py) · [Delta writer](src/streaming/delta_lake_writer.py) · [FastAPI service](src/api/main.py)

## [Can we warn about a late feed?](projects/feed-watch/)

On 2,063 simulated ticks captured through Kinesis, four forecasting methods missed all six late records in the test window. I added a separate monitor for late arrivals and silent symbols.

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
