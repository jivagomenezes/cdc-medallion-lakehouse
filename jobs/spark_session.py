"""Shared local SparkSession builder with Delta Lake support.

Uses delta-spark's own `configure_spark_with_delta_pip` helper instead of
hand-rolling `spark.jars.packages` coordinates, so the Delta JVM jars always
match the installed `delta-spark` Python package version.
"""
from __future__ import annotations

from delta import configure_spark_with_delta_pip
from pyspark.sql import SparkSession


def get_spark(app_name: str, extra_packages: list[str] | None = None) -> SparkSession:
    builder = (
        SparkSession.builder.appName(app_name)
        .master("local[*]")
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.ui.showConsoleProgress", "false")
    )
    return configure_spark_with_delta_pip(builder, extra_packages=extra_packages or []).getOrCreate()
