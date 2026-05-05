import json
import sqlite3
from dataclasses import asdict
from typing import Any, Dict, List, Optional

from .ingestion import WorkloadIngestionResult
from .workload_monitor import WorkloadMetrics, SpikeAnalysis
from .pipeline_profiler import PipelineProfile
from .sla_manager import SLAReport
from .scheduler import ScheduleResult
from .optimizer import OptimizationResult
from .exceptions import StorageError


class MetadataStore:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._init_db()

    def _init_db(self) -> None:
        conn = sqlite3.connect(self.db_path)
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS workload_runs (
                    run_id                TEXT PRIMARY KEY,
                    source_path           TEXT,
                    source_name           TEXT,
                    total_tasks           INTEGER,
                    task_types            TEXT,
                    priority_distribution TEXT,
                    loaded_at             TEXT
                );

                CREATE TABLE IF NOT EXISTS workload_metrics (
                    run_id                       TEXT PRIMARY KEY,
                    total_data_volume_mb         REAL,
                    avg_data_volume_mb           REAL,
                    peak_data_volume_mb          REAL,
                    avg_processing_time_seconds  REAL,
                    total_cpu_demand             INTEGER,
                    total_memory_demand_gb       REAL,
                    workload_intensity           REAL
                );

                CREATE TABLE IF NOT EXISTS spike_analyses (
                    run_id           TEXT PRIMARY KEY,
                    spike_detected   INTEGER,
                    spike_severity   TEXT,
                    spike_task_ids   TEXT,
                    intensity_ratio  REAL,
                    avg_intensity    REAL,
                    peak_intensity   REAL,
                    recommendation   TEXT
                );

                CREATE TABLE IF NOT EXISTS sla_reports (
                    run_id           TEXT PRIMARY KEY,
                    total_tasks      INTEGER,
                    compliant_count  INTEGER,
                    violation_count  INTEGER,
                    compliance_rate  REAL,
                    violations       TEXT,
                    overall_status   TEXT
                );

                CREATE TABLE IF NOT EXISTS schedule_results (
                    run_id                  TEXT PRIMARY KEY,
                    algorithm               TEXT,
                    total_tasks             INTEGER,
                    parallelization_groups  INTEGER,
                    total_estimated_seconds REAL,
                    sla_at_risk_count       INTEGER,
                    sla_at_risk_task_ids    TEXT,
                    computed_at             TEXT
                );

                CREATE TABLE IF NOT EXISTS optimization_results (
                    run_id               TEXT PRIMARY KEY,
                    total_tasks          INTEGER,
                    action_count         INTEGER,
                    critical_actions     INTEGER,
                    high_actions         INTEGER,
                    overall_health_score REAL,
                    actions              TEXT,
                    computed_at          TEXT
                );
                """
            )
            conn.commit()
        finally:
            conn.close()

    def save_workload_run(self, result: WorkloadIngestionResult) -> None:
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                "INSERT OR REPLACE INTO workload_runs VALUES (?,?,?,?,?,?,?)",
                (
                    result.run_id,
                    result.source_path,
                    result.source_name,
                    result.total_tasks,
                    json.dumps(result.task_types),
                    json.dumps(result.priority_distribution),
                    result.loaded_at.isoformat(),
                ),
            )
            conn.commit()
        finally:
            conn.close()

    def save_workload_metrics(self, metrics: WorkloadMetrics) -> None:
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                "INSERT OR REPLACE INTO workload_metrics VALUES (?,?,?,?,?,?,?,?)",
                (
                    metrics.run_id,
                    metrics.total_data_volume_mb,
                    metrics.avg_data_volume_mb,
                    metrics.peak_data_volume_mb,
                    metrics.avg_processing_time_seconds,
                    metrics.total_cpu_demand,
                    metrics.total_memory_demand_gb,
                    metrics.workload_intensity,
                ),
            )
            conn.commit()
        finally:
            conn.close()

    def save_spike_analysis(self, analysis: SpikeAnalysis) -> None:
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                "INSERT OR REPLACE INTO spike_analyses VALUES (?,?,?,?,?,?,?,?)",
                (
                    analysis.run_id,
                    int(analysis.spike_detected),
                    analysis.spike_severity,
                    json.dumps(analysis.spike_task_ids),
                    analysis.intensity_ratio,
                    analysis.avg_intensity,
                    analysis.peak_intensity,
                    analysis.recommendation,
                ),
            )
            conn.commit()
        finally:
            conn.close()

    def save_sla_report(self, report: SLAReport) -> None:
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                "INSERT OR REPLACE INTO sla_reports VALUES (?,?,?,?,?,?,?)",
                (
                    report.run_id,
                    report.total_tasks,
                    report.compliant_count,
                    report.violation_count,
                    report.compliance_rate,
                    json.dumps([asdict(v) for v in report.violations]),
                    report.overall_status,
                ),
            )
            conn.commit()
        finally:
            conn.close()

    def save_schedule_result(self, result: ScheduleResult) -> None:
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                "INSERT OR REPLACE INTO schedule_results VALUES (?,?,?,?,?,?,?,?)",
                (
                    result.run_id,
                    result.algorithm,
                    result.total_tasks,
                    result.parallelization_groups,
                    result.total_estimated_seconds,
                    result.sla_at_risk_count,
                    json.dumps(result.sla_at_risk_task_ids),
                    result.computed_at,
                ),
            )
            conn.commit()
        finally:
            conn.close()

    def save_optimization_result(self, result: OptimizationResult) -> None:
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                "INSERT OR REPLACE INTO optimization_results VALUES (?,?,?,?,?,?,?,?)",
                (
                    result.run_id,
                    result.total_tasks,
                    len(result.actions),
                    result.critical_action_count,
                    result.high_action_count,
                    result.overall_health_score,
                    json.dumps([asdict(a) for a in result.actions]),
                    result.computed_at,
                ),
            )
            conn.commit()
        finally:
            conn.close()

    def list_runs(self) -> List[Dict[str, Any]]:
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.execute(
                "SELECT run_id, source_name, total_tasks, loaded_at "
                "FROM workload_runs ORDER BY loaded_at DESC"
            )
            rows = cursor.fetchall()
        finally:
            conn.close()
        return [
            {
                "run_id": r[0],
                "source_name": r[1],
                "total_tasks": r[2],
                "loaded_at": r[3],
            }
            for r in rows
        ]

    def get_optimization_result(self, run_id: str) -> Optional[OptimizationResult]:
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.execute(
                "SELECT run_id, total_tasks, action_count, critical_actions, "
                "high_actions, overall_health_score, actions, computed_at "
                "FROM optimization_results WHERE run_id = ?",
                (run_id,),
            )
            row = cursor.fetchone()
        finally:
            conn.close()
        if row is None:
            return None
        from .optimizer import OptimizationAction

        actions = [OptimizationAction(**a) for a in json.loads(row[6])]
        return OptimizationResult(
            run_id=row[0],
            total_tasks=row[1],
            actions=actions,
            critical_action_count=row[3],
            high_action_count=row[4],
            overall_health_score=row[5],
            computed_at=row[7],
        )
