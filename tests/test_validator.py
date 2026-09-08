from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from engine.deserializer import TableSpec, load_all_specs
from engine.validator import validate_all, validate_spec

SPECS_DIR = Path(__file__).resolve().parents[1] / "specs" / "business"


def test_shipped_specs_have_no_errors():
    issues = validate_all(SPECS_DIR)
    errors = [i for i in issues if i.severity == "error"]
    assert errors == [], f"unexpected validation errors: {errors}"


def test_catches_masking_column_not_declared(tmp_path):
    bad_spec = {
        "table": "BAD_TABLE",
        "partition": "DT_BUSINESS",
        "parent_tables": ["STD.customers"],
        "columns": [{"name": "DT_BUSINESS", "type": "DATE"}],
        "definition": "SELECT dt_business AS DT_BUSINESS FROM customers",
        "security_masking": ["NOT_A_REAL_COLUMN"],
    }
    (tmp_path / "bad_table.yaml").write_text(yaml.safe_dump(bad_spec))

    specs = load_all_specs(tmp_path)
    issues = validate_spec(specs["BAD_TABLE"], set(specs.keys()))
    assert any(i.field == "security_masking" for i in issues)


def test_catches_unresolved_gold_parent(tmp_path):
    bad_spec = {
        "table": "ORPHAN",
        "partition": "DT_BUSINESS",
        "parent_tables": ["GOLD.DOES_NOT_EXIST"],
        "columns": [{"name": "DT_BUSINESS", "type": "DATE"}],
        "definition": "SELECT DT_BUSINESS AS DT_BUSINESS FROM DOES_NOT_EXIST",
    }
    (tmp_path / "orphan.yaml").write_text(yaml.safe_dump(bad_spec))

    specs = load_all_specs(tmp_path)
    issues = validate_spec(specs["ORPHAN"], set(specs.keys()))
    assert any(i.field == "parent_tables" and i.severity == "error" for i in issues)


def test_empty_parent_tables_rejected_at_load():
    with pytest.raises(ValidationError):
        TableSpec(
            table="X",
            partition="DT_BUSINESS",
            parent_tables=[],
            columns=[{"name": "DT_BUSINESS", "type": "DATE"}],
            definition="SELECT 1",
        )
