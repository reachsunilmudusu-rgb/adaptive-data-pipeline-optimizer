from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .config import SpikeDetectionConfig
from .exceptions import WorkloadMonitorError
from .ingestion import WorkloadRecord


@dataclass
class WorkloadMetrics:
    run_id: str
    total_tasks: int
    total_data_volume_mb: float
    avg_data_volume_mb: float
    peak_data_volume_mb: float
    avg_processing_time_seconds: float
    total_cpu_demand: int
    total_memory_demand_gb: float
    workload_intensity: float


@dataclass
class SpikeAnalysis:
    run_id: str
    spike_detected: bool
    spike_severity: str
    spike_task_ids: List[str]
    intensity_ratio: float
    avg_intensity: float
    peak_intensity: float
    recommendation: str


def compute_metrics(
    run_id: str, records: List[WorkloadRecord]
) -> WorkloadMetrics:
    if not records:
        raise WorkloadMonitorError(
            "Cannot compute metrics for an empty workload."
        )

    volumes = [r.data_volume_mb for r in records]
    proc_times = [r.processing_time_seconds for r in records]
    total_cpu = sum(r.cpu_cores_required for r in records)
    total_mem = sum(r.memory_gb_required for r in records)
    intensity = (
        sum(r.data_volume_mb * r.cpu_cores_required for r in records)
        / len(records)
    )

    return WorkloadMetrics(
        run_id=run_id,
        total_tasks=len(records),
        total_data_volume_mb=round(sum(volumes), 2),
        avg_data_volume_mb=round(sum(volumes) / len(volumes), 2),
        peak_data_volume_mb=round(max(volumes), 2),
        avg_processing_time_seconds=round(sum(proc_times) / len(proc_times), 2),
        total_cpu_demand=total_cpu,
        total_memory_demand_gb=round(total_mem, 2),
        workload_intensity=round(intensity, 2),
    )


def detect_spikes(
    run_id: str,
    records: List[WorkloadRecord],
    config: Optional[SpikeDetectionConfig] = None,
) -> SpikeAnalysis:
    if config is None:
        config = SpikeDetectionConfig()
    if not records:
        raise WorkloadMonitorError("Cannot detect spikes in an empty workload.")

    intensities = [
        r.data_volume_mb * r.cpu_cores_required for r in records
    ]
    avg_intensity = sum(intensities) / len(intensities)
    peak_intensity = max(intensities)

    threshold = avg_intensity * config.spike_threshold_multiplier
    spike_records = [
        r for r, i in zip(records, intensities) if i >= threshold
    ]
    spike_ids = [r.task_id for r in spike_records]
    spike_detected = len(spike_ids) > 0

    ratio = (peak_intensity / avg_intensity) if avg_intensity > 0 else 1.0
    severity = _classify_severity(ratio, spike_detected, config.severity_thresholds)

    recommendation = _spike_recommendation(severity, spike_ids)

    return SpikeAnalysis(
        run_id=run_id,
        spike_detected=spike_detected,
        spike_severity=severity,
        spike_task_ids=spike_ids,
        intensity_ratio=round(ratio, 2),
        avg_intensity=round(avg_intensity, 2),
        peak_intensity=round(peak_intensity, 2),
        recommendation=recommendation,
    )


def _classify_severity(
    ratio: float,
    spike_detected: bool,
    thresholds: Dict[str, float],
) -> str:
    if not spike_detected:
        return "none"
    if ratio >= thresholds.get("high", 3.0):
        return "high"
    if ratio >= thresholds.get("medium", 2.0):
        return "medium"
    return "low"


def _spike_recommendation(severity: str, spike_ids: List[str]) -> str:
    if severity == "none":
        return (
            "No workload spike detected. Pipeline is operating within "
            "normal intensity bounds."
        )
    if severity == "low":
        return (
            f"Minor workload spike detected in {len(spike_ids)} task(s). "
            "Consider pre-emptive resource scaling for the next scheduling window."
        )
    if severity == "medium":
        return (
            f"Significant workload spike across {len(spike_ids)} task(s). "
            "Activate burst resource capacity and defer low-priority tasks."
        )
    return (
        f"Critical workload spike across {len(spike_ids)} task(s). "
        "Immediately scale resources, enforce priority queuing, and "
        "defer all non-critical workloads."
    )
