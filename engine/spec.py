"""Parses and validates the YAML specs that define each Gold table.

Keeps table definitions declarative: a table's schema, sources, transformation
SQL and access rules all live in one YAML file instead of being scattered
across pipeline code. Adding a table becomes a config change, not a code
change.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, field_validator

_SQL_COMMENT_RE = re.compile(r"--.*?$", re.MULTILINE)
_WHITESPACE_RE = re.compile(r"[ \t]+")


class ColumnSpec(BaseModel):
    name: str
    type: str
    nullable: bool = True
    description: str = ""


class TableSpec(BaseModel):
    table: str
    description: str = ""
    partition: str
    sources: list[str]
    columns: list[ColumnSpec]
    sql: str
    row_filters: dict[str, list[str]] = Field(default_factory=dict)
    masked_columns: list[str] = Field(default_factory=list)
    primary_key: list[str] = Field(default_factory=list)

    @field_validator("sources")
    @classmethod
    def _non_empty_parents(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("sources must not be empty")
        return v

    @field_validator("columns")
    @classmethod
    def _non_empty_columns(cls, v: list[ColumnSpec]) -> list[ColumnSpec]:
        if not v:
            raise ValueError("columns must not be empty")
        return v

    @field_validator("sql")
    @classmethod
    def _clean_sql(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("sql must not be empty")
        cleaned = _SQL_COMMENT_RE.sub("", v)
        cleaned = _WHITESPACE_RE.sub(" ", cleaned)
        return cleaned.strip()

    @property
    def column_names(self) -> list[str]:
        return [c.name for c in self.columns]

    @property
    def silver_sources(self) -> list[str]:
        """Parent tables read from the Silver layer (silver.<name>)."""
        return [p.split(".", 1)[1] for p in self.sources if p.startswith("silver.")]

    @property
    def gold_sources(self) -> list[str]:
        """Parent tables read from other, already-computed Gold specs (gold.<name>)."""
        return [p.split(".", 1)[1] for p in self.sources if p.startswith("gold.")]


def load_spec(path: Path) -> TableSpec:
    with open(path, "r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    return TableSpec(**raw)


def load_all_specs(specs_dir: Path) -> dict[str, TableSpec]:
    specs: dict[str, TableSpec] = {}
    for path in sorted(Path(specs_dir).glob("*.yaml")):
        spec = load_spec(path)
        specs[spec.table] = spec
    return specs
