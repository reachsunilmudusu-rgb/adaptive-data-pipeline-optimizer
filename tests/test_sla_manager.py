import pytest

from adpo.sla_manager import evaluate_sla, SLAReport
from adpo.config import SLAConfig
from adpo.exceptions import SLAError


def test_all_compliant(uniform_records):
    # uniform_records have deadline 150s, processing 100s — all compliant
    result = evaluate_sla("run-1", uniform_records)
    assert result.violation_count == 0
    assert result.compliant_count == 5
    assert result.overall_status == "compliant"


def test_single_violation(make_record):
    records = [
        make_record("T001", processing_time_seconds=200.0, sla_deadline_seconds=150.0),
    ]
    result = evaluate_sla("run-1", records)
    assert result.violation_count == 1
    assert result.compliant_count == 0


def test_compliance_rate(make_record):
    records = [
        make_record(f"T{i:03d}", processing_time_seconds=100.0, sla_deadline_seconds=150.0)
        for i in range(8)
    ] + [
        make_record("T009", processing_time_seconds=200.0, sla_deadline_seconds=150.0),
        make_record("T010", processing_time_seconds=300.0, sla_deadline_seconds=150.0),
    ]
    result = evaluate_sla("run-1", records)
    assert result.compliance_rate == pytest.approx(80.0)


def test_minor_violation_classification(make_record):
    # 5% over deadline → minor
    records = [make_record("T001", processing_time_seconds=105.0, sla_deadline_seconds=100.0)]
    result = evaluate_sla("run-1", records)
    assert result.violations[0].severity == "minor"


def test_major_violation_classification(make_record):
    # 20% over deadline → major (between 10% and 25%)
    records = [make_record("T001", processing_time_seconds=120.0, sla_deadline_seconds=100.0)]
    result = evaluate_sla("run-1", records)
    assert result.violations[0].severity == "major"


def test_critical_violation_classification(make_record):
    # 50% over deadline → critical (> 25%)
    records = [make_record("T001", processing_time_seconds=150.0, sla_deadline_seconds=100.0)]
    result = evaluate_sla("run-1", records)
    assert result.violations[0].severity == "critical"


def test_overage_seconds_computed(make_record):
    records = [make_record("T001", processing_time_seconds=130.0, sla_deadline_seconds=100.0)]
    result = evaluate_sla("run-1", records)
    assert result.violations[0].overage_seconds == pytest.approx(30.0)


def test_overage_pct_computed(make_record):
    records = [make_record("T001", processing_time_seconds=125.0, sla_deadline_seconds=100.0)]
    result = evaluate_sla("run-1", records)
    assert result.violations[0].overage_pct == pytest.approx(25.0)


def test_overall_status_warning_for_many_violations(make_record):
    records = [
        make_record(f"T{i:03d}", processing_time_seconds=200.0, sla_deadline_seconds=100.0)
        for i in range(3)
    ]
    result = evaluate_sla("run-1", records)
    assert result.overall_status in ("warning", "critical")


def test_overall_status_compliant_when_clean(uniform_records):
    result = evaluate_sla("run-1", uniform_records)
    assert result.overall_status == "compliant"


def test_empty_workload_raises():
    with pytest.raises(SLAError, match="empty"):
        evaluate_sla("run-1", [])


def test_violation_fields_populated(make_record):
    records = [make_record("T001", "my_task", "high", processing_time_seconds=200.0, sla_deadline_seconds=150.0)]
    result = evaluate_sla("run-1", records)
    v = result.violations[0]
    assert v.task_id == "T001"
    assert v.task_name == "my_task"
    assert v.priority == "high"
