"""Standard (Silver) -> Business (Gold) compute engine.

For every YAML spec in specs_dir, in dependency order:
  1. Register each STD.* parent as a Spark temp view, pre-filtered to
     dt_business = business_date (mirrors "snap_<table>" views in production
     handler-based compute jobs).
  2. Register each already-computed GOLD.* parent the same way, so specs can
     depend on each other.
  3. Execute spec.definition via spark.sql() and write the result to the Gold
     Delta table, replacing only that day's partition -- the Delta Lake
     equivalent of "TRUNCATE partition + INSERT", which is what makes re-runs
     idempotent.
  4. Record SUCCESS/FAILURE + row count in the context log.

Deliberately has no Spark-session-construction or CLI concerns of its own --
see jobs/compute_start.py for the entry point. Keeping this module free of
`SparkSession.builder` calls is what lets engine/* be imported and unit
tested (deserializer, validator) without needing a JVM at all.
"""
from __future__ import annotations

import logging
from pathlib import Path

from delta.tables import DeltaTable
from pyspark.sql import SparkSession

from engine.context_log import record_failure, record_start, record_success
from engine.deserializer import TableSpec, load_all_specs

logger = logging.getLogger(__name__)


def _topological_order(specs: dict[str, TableSpec]) -> list[str]:
    """Orders tables so a GOLD.* parent is always computed before its child."""
    order: list[str] = []
    visiting: set[str] = set()

    def visit(name: str) -> None:
        if name in order or name not in specs:
            return
        if name in visiting:
            raise ValueError(f"circular dependency detected involving {name}")
        visiting.add(name)
        for parent in specs[name].gold_parents:
            visit(parent)
        visiting.discard(name)
        order.append(name)

    for name in specs:
        visit(name)
    return order


def _register_std_view(spark: SparkSession, silver_base: str, table: str, business_date: str) -> None:
    path = f"{silver_base}/{table}"
    df = spark.read.format("delta").load(path).filter(f"dt_business = '{business_date}'")
    df.createOrReplaceTempView(table)


def _register_gold_view(spark: SparkSession, gold_base: str, table: str, business_date: str) -> None:
    path = f"{gold_base}/{table.lower()}"
    df = spark.read.format("delta").load(path).filter(f"DT_BUSINESS = '{business_date}'")
    df.createOrReplaceTempView(table)


def _write_partition(result_df, out_path: str, business_date: str, spark: SparkSession) -> None:
    writer = result_df.write.format("delta").partitionBy("DT_BUSINESS")
    if DeltaTable.isDeltaTable(spark, out_path):
        writer = writer.mode("overwrite").option("replaceWhere", f"DT_BUSINESS = '{business_date}'")
    else:
        writer = writer.mode("overwrite")
    writer.save(out_path)


def run(
    spark: SparkSession,
    specs_dir: Path,
    silver_base: str,
    gold_base: str,
    context_log_path: str,
    business_date: str,
    only_tables: list[str] | None = None,
) -> dict[str, int]:
    specs = load_all_specs(specs_dir)
    order = _topological_order(specs)
    if only_tables:
        order = [t for t in order if t in only_tables]

    results: dict[str, int] = {}
    for table in order:
        spec = specs[table]
        record_start(spark, context_log_path, table, business_date)
        try:
            for parent in spec.std_parents:
                _register_std_view(spark, silver_base, parent, business_date)
            for parent in spec.gold_parents:
                _register_gold_view(spark, gold_base, parent, business_date)

            result_df = spark.sql(spec.definition)
            out_path = f"{gold_base}/{table.lower()}"
            _write_partition(result_df, out_path, business_date, spark)

            row_count = result_df.count()
            record_success(spark, context_log_path, table, business_date, row_count)
            results[table] = row_count
            logger.info("SUCCESS %s (%s rows) for %s", table, row_count, business_date)
        except Exception as exc:
            record_failure(spark, context_log_path, table, business_date, str(exc))
            logger.exception("FAILURE %s for %s", table, business_date)
            raise
    return results
