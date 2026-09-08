"""CLI entry point for the Standard -> Business (Gold) compute job.

Thin wrapper around engine.run_compute so this job has the same
`python -m jobs.compute_start --business-date ...` shape as ingestion_start
and archive_start. All the actual spec-driven orchestration logic lives in
engine/run_compute.py, which stays free of SparkSession-construction and CLI
concerns so it can be reused (e.g. from a Databricks Workflow task) without
dragging this argparse layer along.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from engine.run_compute import run
from jobs.spark_session import get_spark


def main() -> int:
    parser = argparse.ArgumentParser(description="Standard -> Business (Gold) compute job")
    parser.add_argument("--specs-dir", type=Path, default=Path("specs/business"))
    parser.add_argument("--silver-base", default="data/silver")
    parser.add_argument("--gold-base", default="data/gold")
    parser.add_argument("--context-log", default="data/context_log")
    parser.add_argument("--business-date", required=True)
    parser.add_argument("--table", action="append", dest="only_tables", default=None)
    args = parser.parse_args()

    spark = get_spark("compute_start")
    results = run(
        spark,
        args.specs_dir,
        args.silver_base,
        args.gold_base,
        args.context_log,
        args.business_date,
        args.only_tables,
    )
    for table, count in results.items():
        print(f"{table}: {count} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
