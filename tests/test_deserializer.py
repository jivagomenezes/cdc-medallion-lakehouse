from pathlib import Path

from engine.deserializer import load_all_specs

SPECS_DIR = Path(__file__).resolve().parents[1] / "specs" / "business"


def test_loads_all_shipped_specs():
    specs = load_all_specs(SPECS_DIR)
    assert len(specs) >= 4
    assert "DIM_CUSTOMER" in specs
    assert "FCT_COMMERCIAL_NOTES" in specs


def test_definition_strips_sql_comments():
    specs = load_all_specs(SPECS_DIR)
    spec = specs["DIM_CUSTOMER"]
    assert "--" not in spec.definition


def test_std_parents_parsed():
    specs = load_all_specs(SPECS_DIR)
    spec = specs["DIM_CUSTOMER"]
    assert "customers" in spec.std_parents
    assert spec.gold_parents == []


def test_security_masking_round_trips():
    specs = load_all_specs(SPECS_DIR)
    spec = specs["DIM_CUSTOMER"]
    assert set(spec.security_masking) == {"NATIONAL_ID", "EMAIL", "PHONE"}
    assert "advisor_customer_access" in spec.security_policy
