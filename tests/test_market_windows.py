"""Replay a bounded file stream through the same aggregation as the Kafka consumer."""
import json
from pathlib import Path
import tempfile
import unittest

from pyspark.sql import SparkSession
from pyspark.sql.functions import date_format

from src.streaming.spark_kafka_consumer import summarize_ticks


class MarketWindows(unittest.TestCase):
    def test_window_boundaries_and_late_arrival(self):
        # Freeze receipt times so the outcome does not depend on CI runner speed.
        # The second trade was made at :04 and received at :07.
        ticks = [
            ("A", "04", "04", 100.0, 2),
            ("A", "04", "07", 104.0, 3),
            ("A", "05", "05", 102.0, 5),
            ("B", "06", "06", 200.0, 1),
            ("A", "10", "10", 108.0, 4),
        ]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "input"
            source.mkdir()
            with (source / "ticks.json").open("w", encoding="utf-8") as target:
                for symbol, event, received, price, volume in ticks:
                    print(json.dumps({
                        "symbol": symbol, "price": price, "volume": volume,
                        "timestamp": f"2026-01-02T10:00:{event}Z",
                        "processing_time": f"2026-01-02T10:00:{received}Z",
                    }), file=target)
            spark = (SparkSession.builder.master("local[2]").appName("window-replay")
                     .config("spark.ui.enabled", "false")
                     .config("spark.sql.shuffle.partitions", "2")
                     .config("spark.sql.session.timeZone", "UTC")
                     .config("spark.sql.warehouse.dir", (root / "warehouse").as_uri())
                     .getOrCreate())
            spark.sparkContext.setLogLevel("ERROR")
            rows = []
            try:
                stream = spark.readStream.schema(
                    "symbol string, timestamp timestamp, processing_time timestamp, "
                    "price double, volume int"
                ).json(str(source))
                stats = summarize_ticks(stream).select(
                    "symbol", date_format("window.start", "HH:mm:ss").alias("start"),
                    "ticks", "avg_price", "min_price", "max_price", "volume"
                )
                def collect(batch, _batch_id):
                    rows.extend(tuple(row) for row in batch.collect())

                job = (stats.writeStream.outputMode("update").foreachBatch(collect)
                       .option("checkpointLocation", str(root / "checkpoint"))
                       .trigger(availableNow=True).start())
                try:
                    self.assertTrue(job.awaitTermination(90), "The replay timed out")
                finally:
                    if job.isActive:
                        job.stop()
            finally:
                spark.stop()

        self.assertCountEqual(rows, [
            ("A", "10:00:00", 1, 100.0, 100.0, 100.0, 2),
            ("A", "10:00:05", 2, 103.0, 102.0, 104.0, 8),
            ("A", "10:00:10", 1, 108.0, 108.0, 108.0, 4),
            ("B", "10:00:05", 1, 200.0, 200.0, 200.0, 1),
        ])
        print("Symbol | Window start UTC | Ticks | Average | Low | High | Volume")
        for row in sorted(rows):
            print(" | ".join(map(str, row)))


if __name__ == "__main__":
    unittest.main()
