from dataclasses import dataclass, field
from typing import List, Optional

from .config import SLAConfig
from .exceptions import SLAError
from .ingestion import WorkloadRecord


@dataclass
class SLAViolation:
    task_id: str
    task_name: str
    priority: str
    deadline_seconds: float
    actual_seconds: float
    overage_seconds: float
    overage_pct: float
    severity: str


@dataclass
class SLAReport:
    run_id: str
    total_tasks: int
    compliant_count: int
    violation_count: int
    compliance_rate: float
    violations: List[SLAViolation]
    overall_status: str


def evaluate_sla(
    run_id: str,
    records: List[WorkloadRecord],
    config: Optional[SLAConfig] = None,
) -> SLAReport:
    if config is None:
        config = SLAConfig()
    if not records:
        raise SLAError("Cannot evaluate SLA for an empty workload.")

    violations: List[SLAViolation] = []
    for rec in records:
        overage = rec.processing_time_seconds - rec.sla_deadline_seconds
        if overage > 0:
            overage_pct = (overage / rec.sla_deadline_seconds) * 100.0
            severity = _classify_violation(
                overage_pct, config.violation_thresholds
            )
            violations.append(
                SLAViolation(
                    task_id=rec.task_id,
                    task_name=rec.task_name,
                    priority=rec.priority,
                    deadline_seconds=rec.sla_deadline_seconds,
                    actual_seconds=rec.processing_time_seconds,
                    overage_seconds=round(overage, 1),
                    overage_pct=round(overage_pct, 1),
                    severity=severity,
                )
            )

    compliant = len(records) - len(violations)
    compliance_rate = compliant / len(records) * 100.0
    overall_status = _overall_status(violations, compliance_rate)

    return SLAReport(
        run_id=run_id,
        total_tasks=len(records),
        compliant_count=compliant,
        violation_count=len(violations),
        compliance_rate=round(compliance_rate, 1),
        violations=violations,
        overall_status=overall_status,
    )


def _classify_violation(overage_pct: float, thresholds: dict) -> str:
    major_threshold = thresholds.get("major", 25.0)
    minor_threshold = thresholds.get("minor", 10.0)
    if overage_pct > major_threshold:
        return "critical"
    if overage_pct > minor_threshold:
        return "major"
    return "minor"


def _overall_status(violations: List[SLAViolation], compliance_rate: float) -> str:
    if not violations:
        return "compliant"
    has_critical = any(v.severity == "critical" for v in violations)
    high_priority_violations = [
        v for v in violations if v.priority in ("critical", "high")
    ]
    if has_critical or len(high_priority_violations) >= 2:
        return "critical"
    if compliance_rate < 85.0 or len(violations) >= 3:
        return "warning"
    return "warning"
