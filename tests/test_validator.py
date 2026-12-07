from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from engine.spec import TableSpec, load_all_specs
from engine.validator import validate_all, validate_spec

SPECS_DIR = Path(__file__).resolve().parents[1] / "specs" / "gold"


def test_shipped_specs_have_no_errors():
    issues = validate_all(SPECS_DIR)
    errors = [i for i in issues if i.severity == "error"]
    assert errors == [], f"unexpected validation errors: {errors}"


def test_catches_masking_column_not_declared(tmp_path):
    bad_spec = {
        "table": "BAD_TABLE",
        "partition": "BUSINESS_DATE",
        "sources": ["silver.customers"],
        "columns": [{"name": "BUSINESS_DATE", "type": "DATE"}],
        "sql": "SELECT business_date AS BUSINESS_DATE FROM customers",
        "masked_columns": ["NOT_A_REAL_COLUMN"],
    }
    (tmp_path / "bad_table.yaml").write_text(yaml.safe_dump(bad_spec))

    specs = load_all_specs(tmp_path)
    issues = validate_spec(specs["BAD_TABLE"], set(specs.keys()))
    assert any(i.field == "masked_columns" for i in issues)


def test_catches_unresolved_gold_parent(tmp_path):
    bad_spec = {
        "table": "ORPHAN",
        "partition": "BUSINESS_DATE",
        "sources": ["gold.DOES_NOT_EXIST"],
        "columns": [{"name": "BUSINESS_DATE", "type": "DATE"}],
        "sql": "SELECT BUSINESS_DATE AS BUSINESS_DATE FROM DOES_NOT_EXIST",
    }
    (tmp_path / "orphan.yaml").write_text(yaml.safe_dump(bad_spec))

    specs = load_all_specs(tmp_path)
    issues = validate_spec(specs["ORPHAN"], set(specs.keys()))
    assert any(i.field == "sources" and i.severity == "error" for i in issues)


def test_empty_sources_rejected_at_load():
    with pytest.raises(ValidationError):
        TableSpec(
            table="X",
            partition="BUSINESS_DATE",
            sources=[],
            columns=[{"name": "BUSINESS_DATE", "type": "DATE"}],
            sql="SELECT 1",
        )
