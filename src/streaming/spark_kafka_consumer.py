"""Summarize market ticks by symbol and five-second processing window."""

import os
import sys

from pyspark.sql import SparkSession
from pyspark.sql.functions import (avg, col, count, current_timestamp, from_json,
                                   max, min, round, sum, window)
from pyspark.sql.types import DoubleType, IntegerType, StringType, StructField, StructType


def summarize_ticks(ticks):
    """Group by time of receipt. Market event time stays available as a separate field."""
    return ticks \
        .withWatermark('processing_time', '10 seconds') \
        .groupBy(
            window('processing_time', '5 seconds'),
            'symbol'
        ) \
        .agg(
            count('*').alias('ticks'),
            round(avg('price'), 2).alias('avg_price'),
            round(min('price'), 2).alias('min_price'),
            round(max('price'), 2).alias('max_price'),
            sum('volume').alias('volume')
        )


def main():
    # Leave importing this module free of machine-specific environment changes.
    os.environ.setdefault('PYSPARK_PYTHON', sys.executable)
    os.environ.setdefault('PYSPARK_DRIVER_PYTHON', sys.executable)
    if os.name == 'nt':
        os.environ.setdefault('JAVA_HOME', r'C:\Program Files\Java\jdk-11')
        os.environ.setdefault('HADOOP_HOME', r'C:\hadoop')
        os.environ.setdefault('SPARK_LOCAL_DIRS', r'C:\tmp')

    print('=' * 80)
    print('Market data · Kafka and Spark Structured Streaming')
    print('=' * 80)
    print()
    
    # Create Spark with Kafka package
    print('Initializing Spark with Kafka support...')
    
    builder = SparkSession.builder
    if os.name == 'nt':
        builder = builder.config('spark.sql.warehouse.dir', 'file:///C:/tmp/spark-warehouse')
    spark = builder \
        .appName('PortfolioRiskKafka') \
        .master('local[2]') \
        .config('spark.driver.host', '127.0.0.1') \
        .config('spark.driver.bindAddress', '127.0.0.1') \
        .config('spark.jars.packages', 'org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.0') \
        .config('spark.ui.enabled', 'false') \
        .getOrCreate()
    
    spark.sparkContext.setLogLevel('WARN')
    
    print('✅ Spark session ready')
    print('   Version:', spark.version)
    print()
    
    # Define schema
    schema = StructType([
        StructField('symbol', StringType()),
        StructField('timestamp', StringType()),
        StructField('price', DoubleType()),
        StructField('volume', IntegerType()),
        StructField('bid', DoubleType()),
        StructField('ask', DoubleType())
    ])
    
    # Read from Kafka
    print('Connecting to Kafka at localhost:9092...')
    print('Topic: market-data')
    print()
    
    try:
        df = spark.readStream \
            .format('kafka') \
            .option('kafka.bootstrap.servers', 'localhost:9092') \
            .option('subscribe', 'market-data') \
            .option('startingOffsets', 'latest') \
            .load()
        
        print('✅ Connected to Kafka!')
        print()
        
        # Parse JSON
        parsed_df = df.select(
            from_json(col('value').cast('string'), schema).alias('data')
        ).select('data.*')
        
        # Add processing time
        enriched_df = parsed_df.withColumn('processing_time', current_timestamp())
        
        stats_df = summarize_ticks(enriched_df)

        print('Starting 5-second windowed aggregations...')
        print('Press Ctrl+C to stop')
        print('-' * 80)
        print()
        
        # Output to console
        query = stats_df.writeStream \
            .outputMode('update') \
            .format('console') \
            .option('truncate', False) \
            .trigger(processingTime='5 seconds') \
            .start()
        
        query.awaitTermination()
        
    except KeyboardInterrupt:
        print('\n⏹️  Stopping...')
        query.stop()
        spark.stop()
        print('✅ Stopped')
        
    except Exception as e:
        print('❌ Error:', e)
        import traceback
        traceback.print_exc()
        spark.stop()


if __name__ == '__main__':
    main()
