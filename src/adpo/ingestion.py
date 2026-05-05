import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd

from .exceptions import IngestionError

REQUIRED_COLUMNS = {
    "task_id",
    "task_name",
    "priority",
    "data_volume_mb",
    "processing_time_seconds",
    "cpu_cores_required",
    "memory_gb_required",
    "arrival_time",
    "sla_deadline_seconds",
    "task_type",
}

VALID_PRIORITIES = {"critical", "high", "medium", "low"}
VALID_TASK_TYPES = {"batch", "stream", "interactive", "maintenance"}


@dataclass
class WorkloadRecord:
    task_id: str
    task_name: str
    priority: str
    data_volume_mb: float
    processing_time_seconds: float
    cpu_cores_required: int
    memory_gb_required: float
    arrival_time: str
    sla_deadline_seconds: float
    task_type: str


@dataclass
class WorkloadIngestionResult:
    run_id: str
    source_path: str
    source_name: str
    total_tasks: int
    task_types: List[str]
    priority_distribution: Dict[str, int]
    loaded_at: datetime


def load_workload(
    path: str,
) -> Tuple[WorkloadIngestionResult, List[WorkloadRecord]]:
    p = Path(path)
    if not p.exists():
        raise IngestionError(f"Workload file not found: {path}")
    if p.suffix.lower() != ".csv":
        raise IngestionError(
            f"Expected a CSV file, got '{p.suffix}'. Only .csv is supported."
        )

    try:
        df = pd.read_csv(path)
    except Exception as exc:
        raise IngestionError(f"Failed to parse workload CSV: {exc}") from exc

    if df.empty:
        raise IngestionError("Workload file is empty — no tasks found.")

    missing_cols = REQUIRED_COLUMNS - set(df.columns)
    if missing_cols:
        raise IngestionError(
            f"Missing required columns: {sorted(missing_cols)}"
        )

    invalid_priorities = set(df["priority"].unique()) - VALID_PRIORITIES
    if invalid_priorities:
        raise IngestionError(
            f"Invalid priority values: {invalid_priorities}. "
            f"Allowed: {VALID_PRIORITIES}"
        )

    records: List[WorkloadRecord] = []
    for _, row in df.iterrows():
        records.append(
            WorkloadRecord(
                task_id=str(row["task_id"]),
                task_name=str(row["task_name"]),
                priority=str(row["priority"]),
                data_volume_mb=float(row["data_volume_mb"]),
                processing_time_seconds=float(row["processing_time_seconds"]),
                cpu_cores_required=int(row["cpu_cores_required"]),
                memory_gb_required=float(row["memory_gb_required"]),
                arrival_time=str(row["arrival_time"]),
                sla_deadline_seconds=float(row["sla_deadline_seconds"]),
                task_type=str(row["task_type"]),
            )
        )

    priority_dist: Dict[str, int] = df["priority"].value_counts().to_dict()

    result = WorkloadIngestionResult(
        run_id=str(uuid.uuid4()),
        source_path=str(p.resolve()),
        source_name=p.stem,
        total_tasks=len(records),
        task_types=sorted(df["task_type"].unique().tolist()),
        priority_distribution=priority_dist,
        loaded_at=datetime.now(timezone.utc),
    )
    return result, records
