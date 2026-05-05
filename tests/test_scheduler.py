import pytest

from adpo.scheduler import schedule_tasks, ScheduleResult, PRIORITY_RANK
from adpo.config import SchedulingConfig
from adpo.exceptions import SchedulerError


def test_schedule_result_type(uniform_records):
    result = schedule_tasks("run-1", uniform_records)
    assert isinstance(result, ScheduleResult)


def test_all_tasks_scheduled(uniform_records):
    result = schedule_tasks("run-1", uniform_records)
    assert result.total_tasks == len(uniform_records)
    assert len(result.scheduled_tasks) == len(uniform_records)


def test_critical_tasks_scheduled_first(mixed_records):
    result = schedule_tasks("run-1", mixed_records)
    critical_tasks = [t for t in result.scheduled_tasks if t.priority == "critical"]
    low_tasks = [t for t in result.scheduled_tasks if t.priority == "low"]
    if critical_tasks and low_tasks:
        assert min(t.parallelization_group for t in critical_tasks) <= max(
            t.parallelization_group for t in low_tasks
        )


def test_priority_ordering_respected(make_record):
    records = [
        make_record("TL", priority="low"),
        make_record("TC", priority="critical"),
        make_record("TM", priority="medium"),
        make_record("TH", priority="high"),
    ]
    cfg = SchedulingConfig(max_concurrent_tasks=1)
    result = schedule_tasks("run-1", records, config=cfg)
    order = [t.task_id for t in result.scheduled_tasks]
    assert order.index("TC") < order.index("TH")
    assert order.index("TH") < order.index("TM")
    assert order.index("TM") < order.index("TL")


def test_parallel_groups_within_max_concurrent(uniform_records):
    cfg = SchedulingConfig(max_concurrent_tasks=2)
    result = schedule_tasks("run-1", uniform_records, config=cfg)
    for g_idx in range(result.parallelization_groups):
        group_tasks = [t for t in result.scheduled_tasks if t.parallelization_group == g_idx]
        assert len(group_tasks) <= 2


def test_sla_at_risk_tasks_identified(make_record):
    records = [
        make_record("T001", processing_time_seconds=200.0, sla_deadline_seconds=100.0),
        make_record("T002", processing_time_seconds=50.0, sla_deadline_seconds=200.0),
    ]
    result = schedule_tasks("run-1", records)
    at_risk_ids = result.sla_at_risk_task_ids
    assert "T001" in at_risk_ids
    assert "T002" not in at_risk_ids


def test_no_at_risk_when_all_fit_single_group(make_record):
    # 4 tasks in one group (max_concurrent=4), each starts at t=0 → well within SLA
    records = [
        make_record(f"T{i:03d}", processing_time_seconds=50.0, sla_deadline_seconds=300.0)
        for i in range(1, 5)
    ]
    result = schedule_tasks("run-1", records)
    assert result.sla_at_risk_count == 0


def test_total_estimated_time_positive(uniform_records):
    result = schedule_tasks("run-1", uniform_records)
    assert result.total_estimated_seconds > 0


def test_empty_workload_raises():
    with pytest.raises(SchedulerError, match="empty"):
        schedule_tasks("run-1", [])


def test_algorithm_name_preserved(uniform_records):
    cfg = SchedulingConfig(algorithm="priority_deadline")
    result = schedule_tasks("run-1", uniform_records, config=cfg)
    assert result.algorithm == "priority_deadline"


def test_computed_at_populated(uniform_records):
    result = schedule_tasks("run-1", uniform_records)
    assert "T" in result.computed_at


def test_single_task_schedule(make_record):
    records = [make_record("T001")]
    result = schedule_tasks("run-1", records)
    assert result.total_tasks == 1
    assert result.parallelization_groups == 1
