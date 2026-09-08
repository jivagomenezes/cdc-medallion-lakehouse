"""Delta-backed observability log: one row per (table, business_date) run.

Mirrors the CONTEXT_LOG pattern from production pipelines. Without this,
there is no reliable, programmatic way to know whether a table for a given
date finished successfully -- which is what blocks safe re-runs and
parent/child dependency checks (a Gold table should not compute from a
Silver table that hasn't succeeded yet for that date).
"""
from __future__ import annotations

from datetime import datetime, timezone

from delta.tables import DeltaTable
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql.types import (
    IntegerType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)

SCHEMA = StructType(
    [
        StructField("table_name", StringType(), False),
        StructField("business_date", StringType(), False),
        StructField("status", StringType(), False),  # BEGIN_LOAD | SUCCESS | FAILURE
        StructField("row_count", IntegerType(), True),
        StructField("error_message", StringType(), True),
        StructField("started_at", TimestampType(), False),
        StructField("finished_at", TimestampType(), True),
    ]
)


def _ensure_table(spark: SparkSession, path: str) -> None:
    if not DeltaTable.isDeltaTable(spark, path):
        spark.createDataFrame([], SCHEMA).write.format("delta").save(path)


def _append(spark: SparkSession, path: str, row: dict) -> None:
    _ensure_table(spark, path)
    df: DataFrame = spark.createDataFrame([row], SCHEMA)
    df.write.format("delta").mode("append").save(path)


def record_start(spark: SparkSession, path: str, table_name: str, business_date: str) -> None:
    _append(
        spark,
        path,
        {
            "table_name": table_name,
            "business_date": business_date,
            "status": "BEGIN_LOAD",
            "row_count": None,
            "error_message": None,
            "started_at": datetime.now(timezone.utc),
            "finished_at": None,
        },
    )


def record_success(spark: SparkSession, path: str, table_name: str, business_date: str, row_count: int) -> None:
    _append(
        spark,
        path,
        {
            "table_name": table_name,
            "business_date": business_date,
            "status": "SUCCESS",
            "row_count": row_count,
            "error_message": None,
            "started_at": datetime.now(timezone.utc),
            "finished_at": datetime.now(timezone.utc),
        },
    )


def record_failure(spark: SparkSession, path: str, table_name: str, business_date: str, error: str) -> None:
    _append(
        spark,
        path,
        {
            "table_name": table_name,
            "business_date": business_date,
            "status": "FAILURE",
            "row_count": None,
            "error_message": str(error)[:2000],
            "started_at": datetime.now(timezone.utc),
            "finished_at": datetime.now(timezone.utc),
        },
    )


def is_success(spark: SparkSession, path: str, table_name: str, business_date: str) -> bool:
    if not DeltaTable.isDeltaTable(spark, path):
        return False
    df = spark.read.format("delta").load(path)
    match = df.filter(
        (df.table_name == table_name) & (df.business_date == business_date) & (df.status == "SUCCESS")
    )
    return match.limit(1).count() > 0
