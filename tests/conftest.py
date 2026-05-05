import pytest
import pandas as pd
from pathlib import Path

from adpo.ingestion import WorkloadRecord


def _make_record(
    task_id="T001",
    task_name="test_task",
    priority="medium",
    data_volume_mb=500.0,
    processing_time_seconds=100.0,
    cpu_cores_required=4,
    memory_gb_required=8.0,
    arrival_time="2024-01-15 08:00:00",
    sla_deadline_seconds=150.0,
    task_type="batch",
) -> WorkloadRecord:
    return WorkloadRecord(
        task_id=task_id,
        task_name=task_name,
        priority=priority,
        data_volume_mb=data_volume_mb,
        processing_time_seconds=processing_time_seconds,
        cpu_cores_required=cpu_cores_required,
        memory_gb_required=memory_gb_required,
        arrival_time=arrival_time,
        sla_deadline_seconds=sla_deadline_seconds,
        task_type=task_type,
    )


@pytest.fixture
def make_record():
    return _make_record


@pytest.fixture
def uniform_records():
    return [
        _make_record(f"T{i:03d}", f"task_{i}", "medium", 500.0, 100.0, 4, 8.0)
        for i in range(1, 6)
    ]


@pytest.fixture
def mixed_records():
    return [
        _make_record("T001", "critical_stream", "critical", 50.0, 8.0, 8, 32.0, task_type="stream", sla_deadline_seconds=15.0),
        _make_record("T002", "high_batch", "high", 1500.0, 240.0, 6, 16.0, task_type="batch", sla_deadline_seconds=200.0),
        _make_record("T003", "medium_batch", "medium", 300.0, 90.0, 2, 4.0, task_type="batch", sla_deadline_seconds=150.0),
        _make_record("T004", "low_batch", "low", 5000.0, 600.0, 4, 32.0, task_type="batch", sla_deadline_seconds=900.0),
        _make_record("T005", "high_ml", "high", 2000.0, 480.0, 8, 32.0, task_type="batch", sla_deadline_seconds=420.0),
    ]


@pytest.fixture
def csv_file(tmp_path):
    df = pd.DataFrame(
        {
            "task_id": ["T001", "T002", "T003"],
            "task_name": ["etl_a", "stream_b", "batch_c"],
            "priority": ["high", "critical", "medium"],
            "data_volume_mb": [1000.0, 50.0, 500.0],
            "processing_time_seconds": [180.0, 10.0, 120.0],
            "cpu_cores_required": [4, 8, 2],
            "memory_gb_required": [8.0, 16.0, 4.0],
            "arrival_time": ["2024-01-15 08:00:00"] * 3,
            "sla_deadline_seconds": [300.0, 20.0, 200.0],
            "task_type": ["batch", "stream", "batch"],
        }
    )
    p = tmp_path / "workload.csv"
    df.to_csv(p, index=False)
    return str(p)


@pytest.fixture
def tmp_db(tmp_path):
    return str(tmp_path / "test.db")
