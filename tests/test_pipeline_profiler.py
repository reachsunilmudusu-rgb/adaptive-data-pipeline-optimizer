import pytest

from adpo.pipeline_profiler import profile_pipeline, PipelineProfile
from adpo.config import OptimizationConfig
from adpo.exceptions import ProfilerError


def test_profile_result_type(uniform_records):
    result = profile_pipeline("run-1", uniform_records)
    assert isinstance(result, PipelineProfile)


def test_result_has_correct_task_count(uniform_records):
    result = profile_pipeline("run-1", uniform_records)
    assert result.total_tasks == len(uniform_records)


def test_efficient_tasks_not_bottlenecks(make_record):
    # efficiency = 1000 / (100 * 2) = 5.0 MB/s·core — well above threshold
    records = [make_record("T001", data_volume_mb=1000.0, processing_time_seconds=100.0, cpu_cores_required=2)]
    result = profile_pipeline("run-1", records)
    assert result.bottleneck_count == 0


def test_low_efficiency_batch_is_bottleneck(make_record):
    # efficiency = 500 / (500 * 4) = 0.25 MB/s·core — below 0.6 threshold
    records = [make_record("T001", data_volume_mb=500.0, processing_time_seconds=500.0, cpu_cores_required=4)]
    result = profile_pipeline("run-1", records)
    assert result.bottleneck_count == 1
    assert "T001" in result.bottleneck_task_ids


def test_stream_task_not_flagged_as_bottleneck(make_record):
    # Low efficiency but it is a stream task — should not be flagged
    records = [make_record("T001", data_volume_mb=200.0, processing_time_seconds=300.0, cpu_cores_required=8, task_type="stream")]
    result = profile_pipeline("run-1", records)
    assert result.bottleneck_count == 0


def test_small_volume_batch_not_flagged(make_record):
    # Below min_volume_mb threshold (100 MB)
    records = [make_record("T001", data_volume_mb=50.0, processing_time_seconds=200.0, cpu_cores_required=4)]
    result = profile_pipeline("run-1", records)
    assert result.bottleneck_count == 0


def test_multiple_bottlenecks_detected(make_record):
    slow = [
        make_record(f"T{i:03d}", data_volume_mb=300.0, processing_time_seconds=400.0, cpu_cores_required=4)
        for i in range(3)
    ]
    result = profile_pipeline("run-1", slow)
    assert result.bottleneck_count == 3


def test_avg_efficiency_ratio_computed(uniform_records):
    result = profile_pipeline("run-1", uniform_records)
    assert result.avg_efficiency_ratio > 0


def test_bottleneck_task_ids_match_profiles(make_record):
    records = [
        make_record("T001", data_volume_mb=300.0, processing_time_seconds=400.0, cpu_cores_required=4),
        make_record("T002", data_volume_mb=2000.0, processing_time_seconds=100.0, cpu_cores_required=4),
    ]
    result = profile_pipeline("run-1", records)
    assert "T001" in result.bottleneck_task_ids
    assert "T002" not in result.bottleneck_task_ids


def test_custom_threshold(make_record):
    cfg = OptimizationConfig(bottleneck_efficiency_threshold=5.0, bottleneck_min_volume_mb=50.0)
    # efficiency = 500 / (100 * 2) = 2.5 — below custom threshold 5.0
    records = [make_record("T001", data_volume_mb=500.0, processing_time_seconds=100.0, cpu_cores_required=2)]
    result = profile_pipeline("run-1", records, config=cfg)
    assert result.bottleneck_count == 1


def test_empty_workload_raises():
    with pytest.raises(ProfilerError, match="empty"):
        profile_pipeline("run-1", [])


def test_profiles_count_matches_records(mixed_records):
    result = profile_pipeline("run-1", mixed_records)
    assert len(result.task_profiles) == len(mixed_records)
