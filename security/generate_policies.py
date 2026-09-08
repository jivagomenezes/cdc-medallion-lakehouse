"""Generates row-filter and column-masking SQL from the same YAML specs used
to build the Gold layer -- single source of truth for both the transformation
and the security policy (mirrors security_policy/security_masking in
production: change the YAML once, both the data and the access rule follow).

Emits two flavours per table:
  - <table>_local.sql          a Spark SQL view, runnable today against the
                                local Delta Gold tables (needs is_privileged_user()
                                and current_user_id() UDFs registered by the caller)
  - <table>_unity_catalog.sql  a Databricks Unity Catalog ROW FILTER / column
                                MASK, ready to run once the Azure track exists
"""
from __future__ import annotations

import argparse
from pathlib import Path

from engine.deserializer import TableSpec, load_all_specs


def _local_view_sql(spec: TableSpec, source_catalog: str = "gold") -> str:
    table = spec.table.lower()
    lines = [f"-- Auto-generated from specs/business/{table}.yaml. Do not edit by hand."]

    select_exprs = []
    for col in spec.columns:
        if col.name in spec.security_masking:
            select_exprs.append(f"CASE WHEN is_privileged_user() THEN {col.name} ELSE '***MASKED***' END AS {col.name}")
        else:
            select_exprs.append(col.name)

    where_clauses = []
    for sec_table, join_cols in spec.security_policy.items():
        for col in join_cols:
            where_clauses.append(
                f"({col} IN (SELECT customer_id FROM {sec_table} WHERE advisor_id = current_user_id()) "
                f"OR is_privileged_user())"
            )

    lines.append(f"CREATE OR REPLACE VIEW {table}_secured AS")
    lines.append("SELECT\n    " + ",\n    ".join(select_exprs))
    lines.append(f"FROM {source_catalog}.{table}")
    if where_clauses:
        lines.append("WHERE " + " AND ".join(where_clauses))
    lines.append(";")
    return "\n".join(lines) + "\n"


def _unity_catalog_sql(spec: TableSpec, catalog: str = "meridian_dev") -> str:
    table = spec.table.lower()
    fq_table = f"{catalog}.gold.{table}"
    lines = [
        f"-- Auto-generated from specs/business/{table}.yaml. Do not edit by hand.",
        "-- Requires Unity Catalog (Azure Databricks Premium track, see docs/02-runbook-azure.md).",
        "",
    ]

    for sec_table, join_cols in spec.security_policy.items():
        for col in join_cols:
            fn = f"{catalog}.security.rls_{table}_{col.lower()}"
            lines += [
                f"CREATE OR REPLACE FUNCTION {fn}({col} STRING)",
                "RETURN",
                "  IS_ACCOUNT_GROUP_MEMBER('admins') OR EXISTS (",
                f"    SELECT 1 FROM {catalog}.security.{sec_table}",
                f"    WHERE advisor_id = current_user() AND customer_id = {col}",
                "  );",
                f"ALTER TABLE {fq_table} SET ROW FILTER {fn} ON ({col});",
                "",
            ]

    for col in spec.security_masking:
        lines += [
            f"ALTER TABLE {fq_table} ALTER COLUMN {col}",
            (
                f"SET MASK {catalog}.security.mask_default "
                f"USING (IF(IS_ACCOUNT_GROUP_MEMBER('admins'), {col}, '***MASKED***'));"
            ),
            "",
        ]

    return "\n".join(lines) + "\n"


def generate(specs_dir: Path, out_dir: Path) -> int:
    specs = load_all_specs(specs_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for spec in specs.values():
        table = spec.table.lower()
        (out_dir / f"{table}_local.sql").write_text(_local_view_sql(spec))
        (out_dir / f"{table}_unity_catalog.sql").write_text(_unity_catalog_sql(spec))
    count = 2 * len(specs)
    print(f"Generated {count} SQL file(s) in {out_dir}")
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--specs-dir", type=Path, default=Path("specs/business"))
    parser.add_argument("--out-dir", type=Path, default=Path("security/generated"))
    args = parser.parse_args()
    generate(args.specs_dir, args.out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
