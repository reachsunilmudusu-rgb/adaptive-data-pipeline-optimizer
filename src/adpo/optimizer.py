from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional

from .config import OptimizationConfig
from .exceptions import OptimizerError
from .ingestion import WorkloadRecord
from .pipeline_profiler import PipelineProfile
from .sla_manager import SLAReport
from .workload_monitor import SpikeAnalysis


@dataclass
class OptimizationAction:
    task_id: str
    task_name: str
    action: str
    priority: str
    reason: str
    expected_improvement_pct: float


@dataclass
class OptimizationResult:
    run_id: str
    total_tasks: int
    actions: List[OptimizationAction]
    critical_action_count: int
    high_action_count: int
    overall_health_score: float
    computed_at: str


def generate_recommendations(
    run_id: str,
    records: List[WorkloadRecord],
    profile: PipelineProfile,
    sla_report: SLAReport,
    spike_analysis: SpikeAnalysis,
    config: Optional[OptimizationConfig] = None,
) -> OptimizationResult:
    if config is None:
        config = OptimizationConfig()
    if not records:
        raise OptimizerError("Cannot generate recommendations for empty workload.")

    record_map = {r.task_id: r for r in records}
    violation_ids = {v.task_id for v in sla_report.violations}
    violation_severity_map = {v.task_id: v.severity for v in sla_report.violations}
    bottleneck_ids = set(profile.bottleneck_task_ids)

    actions: List[OptimizationAction] = []

    # SLA violations + bottleneck → highest urgency
    for task_id in violation_ids & bottleneck_ids:
        task = record_map[task_id]
        actions.append(
            OptimizationAction(
                task_id=task_id,
                task_name=task.task_name,
                action="parallelize",
                priority="critical",
                reason=(
                    f"SLA violation ({violation_severity_map[task_id]}) combined with "
                    "low processing efficiency. Parallelising reduces effective duration."
                ),
                expected_improvement_pct=round(
                    (1 - config.parallelization_speedup_factor) * 100, 1
                ),
            )
        )

    # SLA violations without bottleneck → scale up or reschedule
    for task_id in violation_ids - bottleneck_ids:
        task = record_map[task_id]
        action_name = (
            "scale_up" if task.priority in ("critical", "high") else "reschedule"
        )
        actions.append(
            OptimizationAction(
                task_id=task_id,
                task_name=task.task_name,
                action=action_name,
                priority="high",
                reason=(
                    f"SLA violation ({violation_severity_map[task_id]}). "
                    f"{'Additional resources should reduce processing time.' if action_name == 'scale_up' else 'Rescheduling to off-peak window reduces queueing delay.'}"
                ),
                expected_improvement_pct=round(
                    (1 - config.scale_up_speedup_factor) * 100, 1
                ),
            )
        )

    # Bottlenecks without SLA violation → parallelisation advisory
    for task_id in bottleneck_ids - violation_ids:
        task = record_map[task_id]
        actions.append(
            OptimizationAction(
                task_id=task_id,
                task_name=task.task_name,
                action="parallelize",
                priority="medium",
                reason=(
                    "Processing efficiency is below threshold. "
                    "Parallelising will reduce wall-clock time before SLA is at risk."
                ),
                expected_improvement_pct=round(
                    (1 - config.parallelization_speedup_factor) * 100, 1
                ),
            )
        )

    # Spike contributors that are low-priority batch jobs → defer
    if spike_analysis.spike_detected:
        for task_id in spike_analysis.spike_task_ids:
            if task_id in violation_ids or task_id in bottleneck_ids:
                continue
            task = record_map.get(task_id)
            if task is None:
                continue
            if task.priority == "low":
                actions.append(
                    OptimizationAction(
                        task_id=task_id,
                        task_name=task.task_name,
                        action="defer",
                        priority="medium",
                        reason=(
                            "Task is a major contributor to workload intensity spike. "
                            "Deferring to off-peak window reduces resource contention."
                        ),
                        expected_improvement_pct=15.0,
                    )
                )
            elif task.task_type == "batch" and task.priority == "medium":
                actions.append(
                    OptimizationAction(
                        task_id=task_id,
                        task_name=task.task_name,
                        action="compress",
                        priority="low",
                        reason=(
                            "High data volume contributes to spike intensity. "
                            "Applying data compression reduces I/O and memory pressure."
                        ),
                        expected_improvement_pct=10.0,
                    )
                )

    health_score = _compute_health_score(sla_report, profile, spike_analysis)

    critical_count = sum(1 for a in actions if a.priority == "critical")
    high_count = sum(1 for a in actions if a.priority == "high")

    return OptimizationResult(
        run_id=run_id,
        total_tasks=len(records),
        actions=actions,
        critical_action_count=critical_count,
        high_action_count=high_count,
        overall_health_score=round(health_score, 1),
        computed_at=datetime.now(timezone.utc).isoformat(),
    )


def _compute_health_score(
    sla_report: SLAReport,
    profile: PipelineProfile,
    spike: SpikeAnalysis,
) -> float:
    score = 100.0

    # SLA compliance penalty (up to 30 pts)
    violation_rate = sla_report.violation_count / max(sla_report.total_tasks, 1)
    score -= violation_rate * 30.0

    # Bottleneck penalty (up to 20 pts)
    bottleneck_rate = profile.bottleneck_count / max(profile.total_tasks, 1)
    score -= bottleneck_rate * 20.0

    # Spike penalty
    spike_penalties = {"none": 0, "low": 5, "medium": 10, "high": 15}
    score -= spike_penalties.get(spike.spike_severity, 0)

    return max(0.0, score)
