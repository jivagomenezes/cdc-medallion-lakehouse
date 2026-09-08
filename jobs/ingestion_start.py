"""Kafka (Redpanda/Debezium) -> Bronze.

Schema-agnostic on purpose: captures the raw CDC message byte-for-byte (as a
JSON string) plus routing metadata, so Bronze can always be replayed even if
a bug is later found in how Silver decodes it. Mirrors the "immutable raw
archive" design used in production -- the raw layer is never rewritten,
only ever appended to and re-read from.

Runs with `trigger(availableNow=True)` by default: read everything currently
available and stop, which is what you want for local dev / one-shot demo
runs (and for backfills). Pass --continuous for the production-shaped
always-on streaming mode with a fixed micro-batch interval.
"""
from __future__ import annotations

import argparse

from pyspark.sql.functions import col, current_timestamp, split, to_date

from jobs.spark_session import get_spark

KAFKA_BOOTSTRAP_DEFAULT = "localhost:19092"
TOPIC_PATTERN_DEFAULT = "meridian\\.public\\..*"
KAFKA_PACKAGE = "org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.3"


def run(bootstrap_servers: str, topic_pattern: str, bronze_base: str, trigger_once: bool = True) -> None:
    spark = get_spark("ingestion_start", extra_packages=[KAFKA_PACKAGE])

    raw = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", bootstrap_servers)
        .option("subscribePattern", topic_pattern)
        .option("startingOffsets", "earliest")
        .load()
    )

    bronze = raw.select(
        split(col("topic"), r"\.").getItem(2).alias("source_table"),
        col("value").cast("string").alias("raw_value"),
        col("partition").alias("kafka_partition"),
        col("offset").alias("kafka_offset"),
        col("timestamp").alias("kafka_timestamp"),
        to_date(col("timestamp")).alias("kafka_date"),
        current_timestamp().alias("ingested_at"),
    )

    query = (
        bronze.writeStream.format("delta")
        .option("checkpointLocation", f"{bronze_base}/_checkpoints/ingestion")
        .partitionBy("source_table", "kafka_date")
        .outputMode("append")
    )
    query = query.trigger(availableNow=True) if trigger_once else query.trigger(processingTime="30 seconds")
    handle = query.start(bronze_base)
    handle.awaitTermination()


def main() -> int:
    parser = argparse.ArgumentParser(description="Kafka -> Bronze streaming ingestion")
    parser.add_argument("--bootstrap-servers", default=KAFKA_BOOTSTRAP_DEFAULT)
    parser.add_argument("--topic-pattern", default=TOPIC_PATTERN_DEFAULT)
    parser.add_argument("--bronze-base", default="data/bronze")
    parser.add_argument(
        "--continuous",
        action="store_true",
        help="run forever with a 30s micro-batch trigger instead of availableNow",
    )
    args = parser.parse_args()
    run(args.bootstrap_servers, args.topic_pattern, args.bronze_base, trigger_once=not args.continuous)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
