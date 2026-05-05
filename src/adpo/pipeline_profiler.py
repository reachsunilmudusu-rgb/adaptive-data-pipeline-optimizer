from dataclasses import dataclass, field
from typing import List, Optional

from .config import OptimizationConfig
from .exceptions import ProfilerError
from .ingestion import WorkloadRecord


@dataclass
class TaskProfile:
    task_id: str
    task_name: str
    task_type: str
    efficiency_ratio: float
    is_bottleneck: bool
    bottleneck_reason: str
    cpu_utilization_pct: float
    sla_utilization_pct: float


@dataclass
class PipelineProfile:
    run_id: str
    total_tasks: int
    bottleneck_count: int
    bottleneck_task_ids: List[str]
    avg_efficiency_ratio: float
    critical_path_estimate_seconds: float
    task_profiles: List[TaskProfile]


def profile_pipeline(
    run_id: str,
    records: List[WorkloadRecord],
    config: Optional[OptimizationConfig] = None,
) -> PipelineProfile:
    if config is None:
        config = OptimizationConfig()
    if not records:
        raise ProfilerError("Cannot profile an empty workload.")

    profiles: List[TaskProfile] = []
    for rec in records:
        profile = _profile_task(rec, config)
        profiles.append(profile)

    bottlenecks = [p for p in profiles if p.is_bottleneck]
    all_efficiencies = [p.efficiency_ratio for p in profiles]
    avg_efficiency = sum(all_efficiencies) / len(all_efficiencies)

    critical_path = _estimate_critical_path(records, config.bottleneck_efficiency_threshold)

    return PipelineProfile(
        run_id=run_id,
        total_tasks=len(records),
        bottleneck_count=len(bottlenecks),
        bottleneck_task_ids=[p.task_id for p in bottlenecks],
        avg_efficiency_ratio=round(avg_efficiency, 3),
        critical_path_estimate_seconds=round(critical_path, 1),
        task_profiles=profiles,
    )


def _profile_task(rec: WorkloadRecord, config: OptimizationConfig) -> TaskProfile:
    # MB per second per CPU core
    if rec.processing_time_seconds > 0 and rec.cpu_cores_required > 0:
        efficiency = rec.data_volume_mb / (
            rec.processing_time_seconds * rec.cpu_cores_required
        )
    else:
        efficiency = 0.0

    sla_util = (
        (rec.processing_time_seconds / rec.sla_deadline_seconds * 100.0)
        if rec.sla_deadline_seconds > 0
        else 100.0
    )

    # Utilise declared CPU as a proxy for how saturated the task is
    # (comparing declared cores against a per-core throughput model)
    optimal_cores = (
        rec.data_volume_mb / (rec.processing_time_seconds * config.bottleneck_efficiency_threshold)
        if rec.processing_time_seconds > 0
        else rec.cpu_cores_required
    )
    cpu_util = min(100.0, (optimal_cores / rec.cpu_cores_required * 100.0)) if rec.cpu_cores_required > 0 else 100.0

    is_bottleneck, reason = _check_bottleneck(rec, efficiency, config)

    return TaskProfile(
        task_id=rec.task_id,
        task_name=rec.task_name,
        task_type=rec.task_type,
        efficiency_ratio=round(efficiency, 3),
        is_bottleneck=is_bottleneck,
        bottleneck_reason=reason,
        cpu_utilization_pct=round(cpu_util, 1),
        sla_utilization_pct=round(sla_util, 1),
    )


def _check_bottleneck(
    rec: WorkloadRecord,
    efficiency: float,
    config: OptimizationConfig,
) -> tuple:
    if rec.task_type not in ("batch", "interactive"):
        return False, ""
    if rec.data_volume_mb < config.bottleneck_min_volume_mb:
        return False, ""
    if efficiency < config.bottleneck_efficiency_threshold:
        return (
            True,
            f"Efficiency {efficiency:.3f} MB/s·core is below the "
            f"{config.bottleneck_efficiency_threshold} threshold.",
        )
    return False, ""


def _estimate_critical_path(
    records: List[WorkloadRecord], efficiency_threshold: float
) -> float:
    return sum(
        r.processing_time_seconds
        for r in records
        if r.task_type == "batch"
        and r.data_volume_mb / max(r.processing_time_seconds * r.cpu_cores_required, 1) < efficiency_threshold
    ) + max((r.processing_time_seconds for r in records if r.task_type == "batch"), default=0.0)
