import pytest

from adpo.resource_model import estimate_resources, ResourceAllocation
from adpo.config import ResourceConfig
from adpo.exceptions import ResourceModelError


def test_allocation_type(uniform_records):
    result = estimate_resources("run-1", uniform_records)
    assert isinstance(result, ResourceAllocation)


def test_estimate_count_matches_records(uniform_records):
    result = estimate_resources("run-1", uniform_records)
    assert len(result.estimates) == len(uniform_records)


def test_total_declared_cpu(uniform_records):
    result = estimate_resources("run-1", uniform_records)
    expected = sum(r.cpu_cores_required for r in uniform_records)
    assert result.total_declared_cpu == expected


def test_batch_task_gets_estimated_resources(make_record):
    records = [make_record("T001", data_volume_mb=2000.0, processing_time_seconds=200.0, task_type="batch")]
    result = estimate_resources("run-1", records)
    est = result.estimates[0]
    assert est.estimated_cpu_cores >= 1
    assert est.estimated_memory_gb >= 2.0


def test_stream_task_confidence_high_when_declared_matches(make_record):
    # Stream task: estimated = max(default, declared) — close to declared
    records = [make_record("T001", cpu_cores_required=4, memory_gb_required=8.0, task_type="stream")]
    result = estimate_resources("run-1", records)
    est = result.estimates[0]
    assert est.confidence in ("high", "medium")


def test_contention_detected_when_peak_exceeds_limit(make_record):
    cfg = ResourceConfig(max_cpu_cores=8, max_memory_gb=16.0, default_cpu_cores=2, default_memory_gb=4.0)
    # 4 tasks each needing 4 cores → peak = 16, exceeds limit 8
    records = [make_record(f"T{i:03d}", cpu_cores_required=4) for i in range(4)]
    result = estimate_resources("run-1", records, config=cfg, max_concurrent=4)
    assert result.contention_detected is True


def test_no_contention_when_within_limits(uniform_records):
    cfg = ResourceConfig(max_cpu_cores=64, max_memory_gb=256.0)
    result = estimate_resources("run-1", uniform_records, config=cfg)
    assert result.contention_detected is False


def test_peak_concurrent_cpu_bounded(uniform_records):
    result = estimate_resources("run-1", uniform_records, max_concurrent=2)
    # Peak should be sum of top-2 by CPU
    sorted_cpu = sorted(
        [r.cpu_cores_required for r in uniform_records], reverse=True
    )
    expected_peak = sum(sorted_cpu[:2])
    assert result.peak_concurrent_cpu == expected_peak


def test_memory_estimate_within_limits(make_record):
    cfg = ResourceConfig(max_memory_gb=128.0)
    records = [make_record("T001", data_volume_mb=100000.0, task_type="batch")]
    result = estimate_resources("run-1", records, config=cfg)
    assert result.estimates[0].estimated_memory_gb <= 128.0


def test_empty_workload_raises():
    with pytest.raises(ResourceModelError, match="empty"):
        estimate_resources("run-1", [])


def test_scaling_recommendation_set(make_record):
    records = [make_record("T001", data_volume_mb=5000.0, processing_time_seconds=50.0, cpu_cores_required=1)]
    result = estimate_resources("run-1", records)
    est = result.estimates[0]
    assert est.scaling_recommendation in ("scale_up_cpu", "scale_down_cpu", "scale_up_memory", "optimal")
