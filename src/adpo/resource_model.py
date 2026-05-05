import math
from dataclasses import dataclass, field
from typing import List, Optional

from .config import ResourceConfig
from .exceptions import ResourceModelError
from .ingestion import WorkloadRecord


@dataclass
class ResourceEstimate:
    task_id: str
    task_name: str
    task_type: str
    declared_cpu_cores: int
    declared_memory_gb: float
    estimated_cpu_cores: int
    estimated_memory_gb: float
    confidence: str
    scaling_recommendation: str


@dataclass
class ResourceAllocation:
    run_id: str
    total_declared_cpu: int
    total_declared_memory_gb: float
    total_estimated_cpu: int
    total_estimated_memory_gb: float
    peak_concurrent_cpu: int
    peak_concurrent_memory_gb: float
    contention_detected: bool
    contention_task_ids: List[str]
    estimates: List[ResourceEstimate]


def estimate_resources(
    run_id: str,
    records: List[WorkloadRecord],
    config: Optional[ResourceConfig] = None,
    max_concurrent: int = 4,
) -> ResourceAllocation:
    if config is None:
        config = ResourceConfig()
    if not records:
        raise ResourceModelError("Cannot estimate resources for an empty workload.")

    estimates: List[ResourceEstimate] = []
    for rec in records:
        est = _estimate_task(rec, config)
        estimates.append(est)

    total_decl_cpu = sum(r.cpu_cores_required for r in records)
    total_decl_mem = sum(r.memory_gb_required for r in records)
    total_est_cpu = sum(e.estimated_cpu_cores for e in estimates)
    total_est_mem = sum(e.estimated_memory_gb for e in estimates)

    # Peak concurrent demand: worst-case max_concurrent tasks running together
    sorted_by_cpu = sorted(records, key=lambda r: r.cpu_cores_required, reverse=True)
    peak_cpu = sum(r.cpu_cores_required for r in sorted_by_cpu[:max_concurrent])
    sorted_by_mem = sorted(records, key=lambda r: r.memory_gb_required, reverse=True)
    peak_mem = sum(r.memory_gb_required for r in sorted_by_mem[:max_concurrent])

    contention_ids: List[str] = []
    if peak_cpu > config.max_cpu_cores:
        heavy = sorted_by_cpu[:max_concurrent]
        contention_ids.extend(r.task_id for r in heavy if r.task_id not in contention_ids)
    if peak_mem > config.max_memory_gb:
        heavy_mem = sorted_by_mem[:max_concurrent]
        contention_ids.extend(
            r.task_id for r in heavy_mem if r.task_id not in contention_ids
        )
    contention_ids = list(dict.fromkeys(contention_ids))

    return ResourceAllocation(
        run_id=run_id,
        total_declared_cpu=total_decl_cpu,
        total_declared_memory_gb=round(total_decl_mem, 2),
        total_estimated_cpu=total_est_cpu,
        total_estimated_memory_gb=round(total_est_mem, 2),
        peak_concurrent_cpu=peak_cpu,
        peak_concurrent_memory_gb=round(peak_mem, 2),
        contention_detected=len(contention_ids) > 0,
        contention_task_ids=contention_ids,
        estimates=estimates,
    )


def _estimate_task(rec: WorkloadRecord, config: ResourceConfig) -> ResourceEstimate:
    if rec.task_type == "stream":
        est_cpu = max(config.default_cpu_cores, rec.cpu_cores_required)
        est_mem = max(config.default_memory_gb, rec.memory_gb_required * 1.2)
    elif rec.task_type == "batch":
        throughput_needed = rec.data_volume_mb / max(rec.processing_time_seconds, 1)
        optimal_cores = math.ceil(
            throughput_needed / config.target_throughput_mbps_per_core
        )
        est_cpu = max(config.default_cpu_cores, min(optimal_cores, config.max_cpu_cores))
        est_mem = max(
            config.default_memory_gb,
            min(math.ceil(rec.data_volume_mb / 512), config.max_memory_gb),
        )
    elif rec.task_type == "maintenance":
        est_cpu = config.default_cpu_cores
        est_mem = config.default_memory_gb
    else:
        est_cpu = rec.cpu_cores_required
        est_mem = rec.memory_gb_required

    est_mem = round(min(est_mem, config.max_memory_gb), 2)

    diff_cpu = abs(est_cpu - rec.cpu_cores_required) / max(rec.cpu_cores_required, 1) * 100
    diff_mem = abs(est_mem - rec.memory_gb_required) / max(rec.memory_gb_required, 1) * 100
    avg_diff = (diff_cpu + diff_mem) / 2
    if avg_diff <= 20:
        confidence = "high"
    elif avg_diff <= 50:
        confidence = "medium"
    else:
        confidence = "low"

    if est_cpu > rec.cpu_cores_required * 1.2:
        scaling_rec = "scale_up_cpu"
    elif est_cpu < rec.cpu_cores_required * 0.8:
        scaling_rec = "scale_down_cpu"
    elif est_mem > rec.memory_gb_required * 1.2:
        scaling_rec = "scale_up_memory"
    else:
        scaling_rec = "optimal"

    return ResourceEstimate(
        task_id=rec.task_id,
        task_name=rec.task_name,
        task_type=rec.task_type,
        declared_cpu_cores=rec.cpu_cores_required,
        declared_memory_gb=rec.memory_gb_required,
        estimated_cpu_cores=est_cpu,
        estimated_memory_gb=est_mem,
        confidence=confidence,
        scaling_recommendation=scaling_rec,
    )
