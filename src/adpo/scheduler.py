from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional

from .config import SchedulingConfig
from .exceptions import SchedulerError
from .ingestion import WorkloadRecord

PRIORITY_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}


@dataclass
class ScheduledTask:
    task_id: str
    task_name: str
    priority: str
    parallelization_group: int
    estimated_start_seconds: float
    estimated_end_seconds: float
    sla_slack_seconds: float


@dataclass
class ScheduleResult:
    run_id: str
    algorithm: str
    total_tasks: int
    parallelization_groups: int
    total_estimated_seconds: float
    sla_at_risk_count: int
    sla_at_risk_task_ids: List[str]
    scheduled_tasks: List[ScheduledTask]
    computed_at: str


def schedule_tasks(
    run_id: str,
    records: List[WorkloadRecord],
    config: Optional[SchedulingConfig] = None,
) -> ScheduleResult:
    if config is None:
        config = SchedulingConfig()
    if not records:
        raise SchedulerError("Cannot schedule an empty workload.")

    sorted_tasks = sorted(
        records,
        key=lambda r: (
            PRIORITY_RANK.get(r.priority, 9),
            r.sla_deadline_seconds,
        ),
    )

    # Partition into parallel execution groups
    groups: List[List[WorkloadRecord]] = []
    for i in range(0, len(sorted_tasks), config.max_concurrent_tasks):
        groups.append(sorted_tasks[i : i + config.max_concurrent_tasks])

    scheduled: List[ScheduledTask] = []
    current_time = 0.0

    for group_idx, group in enumerate(groups):
        group_duration = max(t.processing_time_seconds for t in group)
        for task in group:
            end_time = current_time + task.processing_time_seconds
            sla_slack = task.sla_deadline_seconds - task.processing_time_seconds - current_time
            scheduled.append(
                ScheduledTask(
                    task_id=task.task_id,
                    task_name=task.task_name,
                    priority=task.priority,
                    parallelization_group=group_idx,
                    estimated_start_seconds=round(current_time, 1),
                    estimated_end_seconds=round(end_time, 1),
                    sla_slack_seconds=round(sla_slack, 1),
                )
            )
        current_time += group_duration

    at_risk = [s for s in scheduled if s.sla_slack_seconds < 0]

    return ScheduleResult(
        run_id=run_id,
        algorithm=config.algorithm,
        total_tasks=len(records),
        parallelization_groups=len(groups),
        total_estimated_seconds=round(current_time, 1),
        sla_at_risk_count=len(at_risk),
        sla_at_risk_task_ids=[s.task_id for s in at_risk],
        scheduled_tasks=scheduled,
        computed_at=datetime.now(timezone.utc).isoformat(),
    )
