"""Bronze -> Standard (Silver).

For each source table and a given business date:
  1. Parse the raw Debezium JSON envelope with an explicit schema (see
     jobs/schemas.py) instead of trusting Debezium's own embedded schema.
  2. Conflation: keep only the most recent event per primary key for the day
     (ROW_NUMBER() OVER (PARTITION BY pk ORDER BY ts_ms DESC), using the
     Kafka offset as a tiebreaker) -- multiple CDC events for the same row in
     one day collapse to the row's end-of-day state.
  3. Drop rows whose latest event was a delete (op='d') -- Silver holds a
     full current-state snapshot per day, so a deleted row simply isn't
     present, rather than needing a separate tombstone column.
  4. Fix up epoch-days DATE columns (see jobs/schemas.py) and write a full
     daily snapshot partitioned by dt_business, replacing only that
     partition so re-runs for the same date are idempotent.
"""
from __future__ import annotations

import argparse
import logging

from delta.tables import DeltaTable
from pyspark.sql import DataFrame
from pyspark.sql import functions as F
from pyspark.sql.types import LongType, StringType, StructField, StructType
from pyspark.sql.window import Window

from jobs.schemas import DATE_FIELDS, PRIMARY_KEYS, TABLE_SCHEMAS
from jobs.spark_session import get_spark

logger = logging.getLogger(__name__)


def _envelope_schema(table: str) -> StructType:
    row_schema = TABLE_SCHEMAS[table]
    return StructType(
        [
            StructField("before", row_schema),
            StructField("after", row_schema),
            StructField("op", StringType()),
            StructField("ts_ms", LongType()),
        ]
    )


def _decode_table(bronze: DataFrame, table: str, business_date: str) -> DataFrame:
    pk = PRIMARY_KEYS[table]

    day_slice = bronze.filter((F.col("source_table") == table) & (F.col("kafka_date") == business_date))

    parsed = day_slice.select(
        F.from_json(F.col("raw_value"), _envelope_schema(table)).alias("dbz"),
        F.col("kafka_offset"),
    )
    events = parsed.select(
        F.coalesce(F.col("dbz.after"), F.col("dbz.before")).alias("row"),
        F.col("dbz.op").alias("op"),
        F.col("dbz.ts_ms").alias("ts_ms"),
        F.col("kafka_offset"),
    )

    window = Window.partitionBy(F.col(f"row.{pk}")).orderBy(F.col("ts_ms").desc(), F.col("kafka_offset").desc())
    latest = (
        events.withColumn("rn", F.row_number().over(window))
        .filter("rn = 1")
        .filter("op != 'd'")
    )

    flat = latest.select("row.*")
    for date_field in DATE_FIELDS.get(table, []):
        flat = flat.withColumn(date_field, F.expr(f"date_add(DATE'1970-01-01', {date_field})"))

    return flat.withColumn("dt_business", F.lit(business_date).cast("date"))


def _write_partition(df: DataFrame, out_path: str, business_date: str, spark) -> None:
    writer = df.write.format("delta").partitionBy("dt_business")
    if DeltaTable.isDeltaTable(spark, out_path):
        writer = writer.mode("overwrite").option("replaceWhere", f"dt_business = '{business_date}'")
    else:
        writer = writer.mode("overwrite")
    writer.save(out_path)


def run(bronze_base: str, silver_base: str, business_date: str, tables: list[str]) -> dict[str, int]:
    spark = get_spark("archive_start")
    bronze = spark.read.format("delta").load(bronze_base)

    counts: dict[str, int] = {}
    for table in tables:
        silver_df = _decode_table(bronze, table, business_date)
        out_path = f"{silver_base}/{table}"
        _write_partition(silver_df, out_path, business_date, spark)
        counts[table] = silver_df.count()
        logger.info("archived %s: %s rows for %s", table, counts[table], business_date)
    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description="Bronze -> Standard (Silver) batch archive")
    parser.add_argument("--bronze-base", default="data/bronze")
    parser.add_argument("--silver-base", default="data/silver")
    parser.add_argument("--business-date", required=True)
    parser.add_argument("--table", action="append", dest="tables", default=None)
    args = parser.parse_args()

    tables = args.tables or list(TABLE_SCHEMAS.keys())
    results = run(args.bronze_base, args.silver_base, args.business_date, tables)
    for table, count in results.items():
        print(f"{table}: {count} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
