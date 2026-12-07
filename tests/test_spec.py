from pathlib import Path

from engine.spec import load_all_specs

SPECS_DIR = Path(__file__).resolve().parents[1] / "specs" / "gold"


def test_loads_all_shipped_specs():
    specs = load_all_specs(SPECS_DIR)
    assert len(specs) >= 4
    assert "DIM_CUSTOMER" in specs
    assert "FCT_COMMERCIAL_NOTES" in specs


def test_sql_strips_comments():
    specs = load_all_specs(SPECS_DIR)
    spec = specs["DIM_CUSTOMER"]
    assert "--" not in spec.sql


def test_silver_sources_parsed():
    specs = load_all_specs(SPECS_DIR)
    spec = specs["DIM_CUSTOMER"]
    assert "customers" in spec.silver_sources
    assert spec.gold_sources == []


def test_masked_columns_round_trips():
    specs = load_all_specs(SPECS_DIR)
    spec = specs["DIM_CUSTOMER"]
    assert set(spec.masked_columns) == {"NATIONAL_ID", "EMAIL", "PHONE"}
    assert "advisor_customer_access" in spec.row_filters
