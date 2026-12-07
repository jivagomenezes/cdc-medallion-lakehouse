import pytest

from engine.run_log import is_success, record_failure, record_start, record_success
from jobs.spark_session import get_spark


@pytest.fixture(scope="module")
def spark():
    spark = get_spark("test_run_log")
    yield spark
    spark.stop()


def test_run_log_round_trip(spark, tmp_path_factory):
    path = str(tmp_path_factory.mktemp("run_log"))
    record_start(spark, path, "DIM_TEST", "2026-01-01")
    assert not is_success(spark, path, "DIM_TEST", "2026-01-01")

    record_success(spark, path, "DIM_TEST", "2026-01-01", row_count=42)
    assert is_success(spark, path, "DIM_TEST", "2026-01-01")


def test_failure_is_not_success(spark, tmp_path_factory):
    path = str(tmp_path_factory.mktemp("run_log_fail"))
    record_start(spark, path, "DIM_TEST2", "2026-01-01")
    record_failure(spark, path, "DIM_TEST2", "2026-01-01", "boom")
    assert not is_success(spark, path, "DIM_TEST2", "2026-01-01")
