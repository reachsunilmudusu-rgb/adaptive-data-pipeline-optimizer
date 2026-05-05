import pandas as pd
import pytest

from adpo.ingestion import load_workload, WorkloadIngestionResult
from adpo.exceptions import IngestionError


def test_load_valid_csv(csv_file):
    result, records = load_workload(csv_file)
    assert isinstance(result, WorkloadIngestionResult)
    assert len(records) == 3


def test_result_has_run_id(csv_file):
    result, _ = load_workload(csv_file)
    assert len(result.run_id) == 36
    assert result.run_id.count("-") == 4


def test_result_total_tasks(csv_file):
    result, records = load_workload(csv_file)
    assert result.total_tasks == len(records)


def test_result_priority_distribution(csv_file):
    result, _ = load_workload(csv_file)
    assert "high" in result.priority_distribution
    assert "critical" in result.priority_distribution


def test_result_task_types(csv_file):
    result, _ = load_workload(csv_file)
    assert "batch" in result.task_types
    assert "stream" in result.task_types


def test_file_not_found_raises():
    with pytest.raises(IngestionError, match="not found"):
        load_workload("/nonexistent/workload.csv")


def test_unsupported_extension_raises(tmp_path):
    p = tmp_path / "data.xlsx"
    p.write_text("dummy")
    with pytest.raises(IngestionError, match="CSV"):
        load_workload(str(p))


def test_empty_file_raises(tmp_path):
    p = tmp_path / "empty.csv"
    p.write_text(
        "task_id,task_name,priority,data_volume_mb,processing_time_seconds,"
        "cpu_cores_required,memory_gb_required,arrival_time,sla_deadline_seconds,task_type\n"
    )
    with pytest.raises(IngestionError, match="empty"):
        load_workload(str(p))


def test_missing_required_column_raises(tmp_path):
    p = tmp_path / "bad.csv"
    pd.DataFrame({"task_id": [1], "priority": ["high"]}).to_csv(p, index=False)
    with pytest.raises(IngestionError, match="Missing required columns"):
        load_workload(str(p))


def test_invalid_priority_raises(tmp_path):
    df = pd.DataFrame(
        {
            "task_id": ["T1"],
            "task_name": ["t"],
            "priority": ["ultra"],
            "data_volume_mb": [100],
            "processing_time_seconds": [10],
            "cpu_cores_required": [2],
            "memory_gb_required": [4],
            "arrival_time": ["2024-01-01"],
            "sla_deadline_seconds": [20],
            "task_type": ["batch"],
        }
    )
    p = tmp_path / "bad_prio.csv"
    df.to_csv(p, index=False)
    with pytest.raises(IngestionError, match="Invalid priority"):
        load_workload(str(p))


def test_source_name_is_stem(csv_file):
    result, _ = load_workload(csv_file)
    assert result.source_name == "workload"


def test_records_have_correct_field_types(csv_file):
    _, records = load_workload(csv_file)
    for r in records:
        assert isinstance(r.data_volume_mb, float)
        assert isinstance(r.cpu_cores_required, int)
        assert isinstance(r.sla_deadline_seconds, float)
