"""CLI entry point for the Silver -> Gold compute job.

Thin wrapper around engine.gold_engine so this job has the same
`python -m jobs.gold_build --business-date ...` shape as bronze_ingest
and silver_build. All the actual spec-driven orchestration logic lives in
engine/gold_engine.py, which stays free of SparkSession-construction and CLI
concerns so it can be reused (e.g. from a Databricks Workflow task) without
dragging this argparse layer along.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from engine.gold_engine import run
from jobs.spark_session import get_spark


def main() -> int:
    parser = argparse.ArgumentParser(description="Silver -> Gold compute job")
    parser.add_argument("--specs-dir", type=Path, default=Path("specs/gold"))
    parser.add_argument("--silver-base", default="data/silver")
    parser.add_argument("--gold-base", default="data/gold")
    parser.add_argument("--run-log", default="data/run_log")
    parser.add_argument("--business-date", required=True)
    parser.add_argument("--table", action="append", dest="only_tables", default=None)
    args = parser.parse_args()

    spark = get_spark("gold_build")
    results = run(
        spark,
        args.specs_dir,
        args.silver_base,
        args.gold_base,
        args.run_log,
        args.business_date,
        args.only_tables,
    )
    for table, count in results.items():
        print(f"{table}: {count} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
