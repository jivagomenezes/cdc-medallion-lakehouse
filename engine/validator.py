"""Conformance checker for business-layer YAML specs.

Mirrors the "yaml_checker" pattern from production: instead of hand-inspecting
YAMLs for typos, this runs as a CI gate and catches drift automatically --
security columns that don't exist, primary keys that reference undeclared
columns, aliases that never appear in the SQL definition, and so on.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

from engine.deserializer import TableSpec, load_all_specs


@dataclass
class Issue:
    table: str
    field: str
    message: str
    severity: str  # "error" | "warning"

    def __str__(self) -> str:
        tag = "ERROR" if self.severity == "error" else "WARN"
        return f"[{tag}] {self.table}.{self.field}: {self.message}"


def validate_spec(spec: TableSpec, known_tables: set[str]) -> list[Issue]:
    issues: list[Issue] = []
    col_names = set(spec.column_names)

    if spec.partition not in col_names:
        issues.append(
            Issue(spec.table, "partition", f"partition column '{spec.partition}' not declared in columns", "error")
        )

    for col in spec.security_masking:
        if col not in col_names:
            issues.append(
                Issue(spec.table, "security_masking", f"masked column '{col}' not declared in columns", "error")
            )

    for sec_table, cols in spec.security_policy.items():
        for col in cols:
            if col not in col_names:
                issues.append(
                    Issue(
                        spec.table,
                        "security_policy",
                        f"'{sec_table}' join column '{col}' not declared in columns",
                        "error",
                    )
                )

    definition_lower = spec.definition.lower()
    for col in spec.column_names:
        if f"as {col.lower()}" not in definition_lower:
            issues.append(
                Issue(spec.table, "columns", f"'{col}' has no matching 'AS {col}' alias in definition", "warning")
            )

    for parent in spec.gold_parents:
        if parent not in known_tables:
            issues.append(
                Issue(spec.table, "parent_tables", f"GOLD.{parent} is not a known table spec", "error")
            )

    pk = spec.serving_keys.primary_key
    if not pk:
        issues.append(Issue(spec.table, "serving_keys", "no primary_key declared", "warning"))
    for col in pk:
        if col not in col_names:
            issues.append(
                Issue(spec.table, "serving_keys", f"primary_key column '{col}' not declared in columns", "error")
            )

    return issues


def validate_all(specs_dir: Path) -> list[Issue]:
    specs = load_all_specs(specs_dir)
    known = set(specs.keys())
    issues: list[Issue] = []
    for spec in specs.values():
        issues.extend(validate_spec(spec, known))
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate business-layer YAML specs")
    parser.add_argument("specs_dir", type=Path)
    args = parser.parse_args()

    issues = validate_all(args.specs_dir)
    for issue in issues:
        print(issue)

    errors = [i for i in issues if i.severity == "error"]
    print(f"\n{len(issues)} issue(s) found ({len(errors)} error(s)).")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
