import pytest

from adpo.workload_monitor import compute_metrics, detect_spikes, WorkloadMetrics, SpikeAnalysis
from adpo.config import SpikeDetectionConfig
from adpo.exceptions import WorkloadMonitorError
from adpo.ingestion import WorkloadRecord


def test_metrics_computed(uniform_records):
    metrics = compute_metrics("run-1", uniform_records)
    assert isinstance(metrics, WorkloadMetrics)
    assert metrics.total_tasks == 5


def test_metrics_total_volume(uniform_records):
    metrics = compute_metrics("run-1", uniform_records)
    assert metrics.total_data_volume_mb == pytest.approx(2500.0)


def test_metrics_avg_processing_time(uniform_records):
    metrics = compute_metrics("run-1", uniform_records)
    assert metrics.avg_processing_time_seconds == pytest.approx(100.0)


def test_metrics_intensity_computed(uniform_records):
    metrics = compute_metrics("run-1", uniform_records)
    assert metrics.workload_intensity > 0


def test_metrics_empty_raises():
    with pytest.raises(WorkloadMonitorError, match="empty"):
        compute_metrics("run-1", [])


def test_no_spike_for_uniform_workload(uniform_records):
    result = detect_spikes("run-1", uniform_records)
    assert result.spike_detected is False
    assert result.spike_severity == "none"


def test_spike_detected_for_outlier(make_record, uniform_records):
    # Add a task with 5x the normal intensity
    spike_task = make_record(
        "T999", "spike_task", "high",
        data_volume_mb=500.0 * 5,
        processing_time_seconds=100.0,
        cpu_cores_required=4 * 5,
    )
    records = uniform_records + [spike_task]
    result = detect_spikes("run-1", records)
    assert result.spike_detected is True
    assert "T999" in result.spike_task_ids


def test_spike_severity_high_for_large_ratio(make_record):
    base = [make_record(f"T{i:03d}", data_volume_mb=10.0, cpu_cores_required=1) for i in range(5)]
    big = make_record("T999", data_volume_mb=10000.0, cpu_cores_required=32)
    result = detect_spikes("run-1", base + [big])
    assert result.spike_severity == "high"


def test_spike_severity_low_just_above_threshold(make_record):
    cfg = SpikeDetectionConfig(spike_threshold_multiplier=1.5)
    base = [make_record(f"T{i:03d}", data_volume_mb=100.0, cpu_cores_required=2) for i in range(4)]
    # intensity = 100*2=200; slightly above 1.5x = 300
    medium_spike = make_record("T999", data_volume_mb=350.0, cpu_cores_required=1)
    result = detect_spikes("run-1", base + [medium_spike], config=cfg)
    # 350/200 = 1.75 → low (< 2.0 medium threshold)
    assert result.spike_detected is True
    assert result.spike_severity == "low"


def test_spike_recommendation_populated(make_record, uniform_records):
    spike = make_record("T999", data_volume_mb=5000.0, cpu_cores_required=16)
    result = detect_spikes("run-1", uniform_records + [spike])
    assert len(result.recommendation) > 20


def test_empty_workload_raises():
    with pytest.raises(WorkloadMonitorError):
        detect_spikes("run-1", [])


def test_intensity_ratio_is_peak_over_avg(make_record):
    records = [
        make_record("T001", data_volume_mb=100.0, cpu_cores_required=1),
        make_record("T002", data_volume_mb=100.0, cpu_cores_required=1),
        make_record("T003", data_volume_mb=400.0, cpu_cores_required=1),
    ]
    result = detect_spikes("run-1", records)
    # avg intensity = (100 + 100 + 400) / 3 = 200; peak = 400 → ratio = 2.0
    assert result.intensity_ratio == pytest.approx(2.0, abs=0.05)
