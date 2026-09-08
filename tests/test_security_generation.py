from pathlib import Path

from engine.deserializer import load_all_specs
from security.generate_policies import generate

SPECS_DIR = Path(__file__).resolve().parents[1] / "specs" / "business"


def test_generates_two_files_per_spec(tmp_path):
    specs = load_all_specs(SPECS_DIR)
    count = generate(SPECS_DIR, tmp_path)
    assert count == 2 * len(specs)
    assert (tmp_path / "dim_customer_local.sql").exists()
    assert (tmp_path / "dim_customer_unity_catalog.sql").exists()


def test_masked_columns_appear_in_local_sql(tmp_path):
    generate(SPECS_DIR, tmp_path)
    sql = (tmp_path / "dim_customer_local.sql").read_text()
    assert "is_privileged_user()" in sql
    assert "NATIONAL_ID" in sql


def test_unmasked_table_has_no_row_filter(tmp_path):
    generate(SPECS_DIR, tmp_path)
    sql = (tmp_path / "dim_branch_unity_catalog.sql").read_text()
    assert "ROW FILTER" not in sql
    assert "SET MASK" not in sql
