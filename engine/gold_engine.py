"""Silver -> Gold compute engine.

For every YAML spec in specs_dir, in dependency order:
  1. Register each silver.* source as a Spark temp view, pre-filtered to the
     requested business date, so the spec's SQL only ever sees one day.
  2. Register each already-computed gold.* source the same way, so specs can
     depend on each other.
  3. Execute spec.sql via spark.sql() and write the result to the Gold
     Delta table, replacing only that day's partition -- the Delta Lake
     equivalent of "TRUNCATE partition + INSERT", which is what makes re-runs
     idempotent.
  4. Record SUCCESS/FAILURE + row count in the run log.

Deliberately has no Spark-session-construction or CLI concerns of its own --
see jobs/gold_build.py for the entry point. Keeping this module free of
`SparkSession.builder` calls is what lets engine/* be imported and unit
tested (spec loader, validator) without needing a JVM at all.
"""
from __future__ import annotations

import logging
from pathlib import Path

from delta.tables import DeltaTable
from pyspark.sql import SparkSession

from engine.run_log import record_failure, record_start, record_success
from engine.spec import TableSpec, load_all_specs

logger = logging.getLogger(__name__)


def _topological_order(specs: dict[str, TableSpec]) -> list[str]:
    """Orders tables so a gold.* parent is always computed before its child."""
    order: list[str] = []
    visiting: set[str] = set()

    def visit(name: str) -> None:
        if name in order or name not in specs:
            return
        if name in visiting:
            raise ValueError(f"circular dependency detected involving {name}")
        visiting.add(name)
        for parent in specs[name].gold_sources:
            visit(parent)
        visiting.discard(name)
        order.append(name)

    for name in specs:
        visit(name)
    return order


def _register_std_view(spark: SparkSession, silver_base: str, table: str, business_date: str) -> None:
    path = f"{silver_base}/{table}"
    df = spark.read.format("delta").load(path).filter(f"business_date = '{business_date}'")
    df.createOrReplaceTempView(table)


def _register_gold_view(spark: SparkSession, gold_base: str, table: str, business_date: str) -> None:
    path = f"{gold_base}/{table.lower()}"
    df = spark.read.format("delta").load(path).filter(f"BUSINESS_DATE = '{business_date}'")
    df.createOrReplaceTempView(table)


def _write_partition(result_df, out_path: str, business_date: str, spark: SparkSession) -> None:
    writer = result_df.write.format("delta").partitionBy("BUSINESS_DATE")
    if DeltaTable.isDeltaTable(spark, out_path):
        writer = writer.mode("overwrite").option("replaceWhere", f"BUSINESS_DATE = '{business_date}'")
    else:
        writer = writer.mode("overwrite")
    writer.save(out_path)


def run(
    spark: SparkSession,
    specs_dir: Path,
    silver_base: str,
    gold_base: str,
    run_log_path: str,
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
        record_start(spark, run_log_path, table, business_date)
        try:
            for parent in spec.silver_sources:
                _register_std_view(spark, silver_base, parent, business_date)
            for parent in spec.gold_sources:
                _register_gold_view(spark, gold_base, parent, business_date)

            result_df = spark.sql(spec.sql)
            out_path = f"{gold_base}/{table.lower()}"
            _write_partition(result_df, out_path, business_date, spark)

            row_count = result_df.count()
            record_success(spark, run_log_path, table, business_date, row_count)
            results[table] = row_count
            logger.info("SUCCESS %s (%s rows) for %s", table, row_count, business_date)
        except Exception as exc:
            record_failure(spark, run_log_path, table, business_date, str(exc))
            logger.exception("FAILURE %s for %s", table, business_date)
            raise
    return results
