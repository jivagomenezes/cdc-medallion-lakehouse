"""Parses and validates YAML business-layer table specs.

Mirrors, structurally, the pattern used in production CDC lakehouses to keep
table definitions declarative: a table's schema, lineage, transformation SQL
and security policy all live in one YAML file instead of being scattered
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


class ServingKeys(BaseModel):
    primary_key: list[str] = Field(default_factory=list)


class TableSpec(BaseModel):
    table: str
    description: str = ""
    partition: str
    parent_tables: list[str]
    columns: list[ColumnSpec]
    definition: str
    security_policy: dict[str, list[str]] = Field(default_factory=dict)
    security_masking: list[str] = Field(default_factory=list)
    serving_keys: ServingKeys = Field(default_factory=ServingKeys)

    @field_validator("parent_tables")
    @classmethod
    def _non_empty_parents(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("parent_tables must not be empty")
        return v

    @field_validator("columns")
    @classmethod
    def _non_empty_columns(cls, v: list[ColumnSpec]) -> list[ColumnSpec]:
        if not v:
            raise ValueError("columns must not be empty")
        return v

    @field_validator("definition")
    @classmethod
    def _clean_definition(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("definition must not be empty")
        cleaned = _SQL_COMMENT_RE.sub("", v)
        cleaned = _WHITESPACE_RE.sub(" ", cleaned)
        return cleaned.strip()

    @property
    def column_names(self) -> list[str]:
        return [c.name for c in self.columns]

    @property
    def std_parents(self) -> list[str]:
        """Parent tables read from the Standard/Silver layer (STD.<name>)."""
        return [p.split(".", 1)[1] for p in self.parent_tables if p.startswith("STD.")]

    @property
    def gold_parents(self) -> list[str]:
        """Parent tables read from other, already-computed Gold specs (GOLD.<name>)."""
        return [p.split(".", 1)[1] for p in self.parent_tables if p.startswith("GOLD.")]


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
