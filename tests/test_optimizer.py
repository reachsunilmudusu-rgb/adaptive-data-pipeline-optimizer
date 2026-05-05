import pytest

from adpo.optimizer import generate_recommendations, OptimizationResult
from adpo.pipeline_profiler import profile_pipeline
from adpo.sla_manager import evaluate_sla
from adpo.workload_monitor import detect_spikes
from adpo.config import OptimizationConfig


def _run_optimizer(records, config=None):
    profile = profile_pipeline("run-1", records)
    sla_report = evaluate_sla("run-1", records)
    spike = detect_spikes("run-1", records)
    return generate_recommendations("run-1", records, profile, sla_report, spike, config)


def test_result_type(uniform_records):
    result = _run_optimizer(uniform_records)
    assert isinstance(result, OptimizationResult)


def test_clean_workload_no_critical_actions(uniform_records):
    result = _run_optimizer(uniform_records)
    assert result.critical_action_count == 0


def test_bottleneck_plus_violation_generates_critical_action(make_record):
    # Low efficiency (bottleneck) + processing > SLA (violation)
    records = [
        make_record("T001", data_volume_mb=500.0, processing_time_seconds=400.0,
                    cpu_cores_required=4, sla_deadline_seconds=300.0)
    ]
    result = _run_optimizer(records)
    assert result.critical_action_count >= 1
    assert any(a.task_id == "T001" and a.action == "parallelize" for a in result.actions)


def test_violation_without_bottleneck_generates_high_action(make_record):
    # Violates SLA but efficiency is fine (high volume, large denominator)
    records = [
        make_record("T001", data_volume_mb=5000.0, processing_time_seconds=200.0,
                    cpu_cores_required=2, sla_deadline_seconds=150.0)
    ]
    result = _run_optimizer(records)
    assert any(a.task_id == "T001" and a.priority in ("high", "critical") for a in result.actions)


def test_health_score_computed(uniform_records):
    result = _run_optimizer(uniform_records)
    assert 0.0 <= result.overall_health_score <= 100.0


def test_health_score_lower_with_violations(make_record, uniform_records):
    bad = [
        make_record(f"V{i:03d}", data_volume_mb=500.0, processing_time_seconds=400.0,
                    cpu_cores_required=4, sla_deadline_seconds=200.0)
        for i in range(3)
    ]
    clean_result = _run_optimizer(uniform_records)
    bad_result = _run_optimizer(uniform_records + bad)
    assert bad_result.overall_health_score < clean_result.overall_health_score


def test_health_score_100_for_perfect_workload(make_record):
    # High efficiency, well within SLA, no spike
    records = [
        make_record(f"T{i:03d}", data_volume_mb=1000.0, processing_time_seconds=50.0,
                    cpu_cores_required=2, sla_deadline_seconds=200.0)
        for i in range(5)
    ]
    result = _run_optimizer(records)
    assert result.overall_health_score == pytest.approx(100.0, abs=1.0)


def test_all_actions_have_required_fields(make_record):
    records = [
        make_record("T001", data_volume_mb=300.0, processing_time_seconds=400.0,
                    cpu_cores_required=4, sla_deadline_seconds=300.0)
    ]
    result = _run_optimizer(records)
    for action in result.actions:
        assert action.task_id
        assert action.action
        assert action.priority in ("critical", "high", "medium", "low")
        assert action.expected_improvement_pct > 0


def test_computed_at_populated(uniform_records):
    result = _run_optimizer(uniform_records)
    assert "T" in result.computed_at


def test_spike_triggers_defer_for_low_priority(make_record):
    records = [
        make_record(f"T{i:03d}", data_volume_mb=100.0, cpu_cores_required=1) for i in range(4)
    ]
    # Large low-priority spike contributor
    records.append(
        make_record("T999", "big_batch", "low", data_volume_mb=50000.0,
                    cpu_cores_required=4, sla_deadline_seconds=900.0)
    )
    result = _run_optimizer(records)
    defer_actions = [a for a in result.actions if a.action == "defer"]
    assert len(defer_actions) >= 1
