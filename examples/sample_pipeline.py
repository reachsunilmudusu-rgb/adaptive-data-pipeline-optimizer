"""
End-to-end Adaptive Data Pipeline Optimizer demonstration.

Run from the repository root:
    python examples/sample_pipeline.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import yaml

from adpo.ingestion import load_workload
from adpo.workload_monitor import compute_metrics, detect_spikes
from adpo.pipeline_profiler import profile_pipeline
from adpo.resource_model import estimate_resources
from adpo.sla_manager import evaluate_sla
from adpo.scheduler import schedule_tasks
from adpo.optimizer import generate_recommendations
from adpo.audit_logger import AuditLogger
from adpo.metadata_store import MetadataStore
from adpo.config import (
    PipelineConfig,
    SchedulingConfig,
    SpikeDetectionConfig,
    SLAConfig,
    ResourceConfig,
    OptimizationConfig,
)

WORKLOAD = Path(__file__).parent / "sample_workload.csv"
POLICIES = Path(__file__).parent / "optimization_policies.yaml"
DB_PATH = str(Path(__file__).parent / "pipeline_run.db")


def _load_config(policies_path: str) -> PipelineConfig:
    with open(policies_path) as fh:
        p = yaml.safe_load(fh)

    s = p.get("scheduling", {})
    sd = p.get("spike_detection", {})
    sl = p.get("sla", {})
    r = p.get("resource", {})
    o = p.get("optimization", {})

    return PipelineConfig(
        scheduling=SchedulingConfig(
            algorithm=s.get("algorithm", "priority_deadline"),
            max_concurrent_tasks=s.get("max_concurrent_tasks", 4),
            time_slot_seconds=s.get("time_slot_seconds", 60),
        ),
        spike_detection=SpikeDetectionConfig(
            baseline_window_tasks=sd.get("baseline_window_tasks", 5),
            spike_threshold_multiplier=sd.get("spike_threshold_multiplier", 1.5),
            severity_thresholds=sd.get(
                "severity_thresholds", {"low": 1.5, "medium": 2.0, "high": 3.0}
            ),
        ),
        sla=SLAConfig(
            default_slack_buffer_pct=sl.get("default_slack_buffer_pct", 10.0),
            violation_thresholds=sl.get(
                "violation_thresholds", {"minor": 10.0, "major": 25.0}
            ),
        ),
        resource=ResourceConfig(
            default_cpu_cores=r.get("default_cpu_cores", 2),
            default_memory_gb=r.get("default_memory_gb", 4.0),
            max_cpu_cores=r.get("max_cpu_cores", 32),
            max_memory_gb=r.get("max_memory_gb", 128.0),
            efficiency_threshold=r.get("efficiency_threshold", 0.6),
            target_throughput_mbps_per_core=r.get("target_throughput_mbps_per_core", 5.0),
        ),
        optimization=OptimizationConfig(
            bottleneck_efficiency_threshold=o.get("bottleneck_efficiency_threshold", 0.6),
            bottleneck_min_volume_mb=o.get("bottleneck_min_volume_mb", 100.0),
            parallelization_speedup_factor=o.get("parallelization_speedup_factor", 0.60),
            scale_up_speedup_factor=o.get("scale_up_speedup_factor", 0.40),
        ),
    )


def run_pipeline(
    workload_path: str = str(WORKLOAD),
    policies_path: str = str(POLICIES),
    db_path: str = DB_PATH,
):
    cfg = _load_config(policies_path)
    auditor = AuditLogger(db_path)
    store = MetadataStore(db_path)

    _banner("Adaptive Data Pipeline Optimizer — Workload Analysis Run")

    # ------------------------------------------------------------------ #
    # Step 1: Workload ingestion                                           #
    # ------------------------------------------------------------------ #
    _section("1", "Workload Ingestion")
    ingestion, records = load_workload(workload_path)
    store.save_workload_run(ingestion)
    auditor.log(
        ingestion.run_id, "ingestion", "load_workload", "success",
        f"Loaded {ingestion.total_tasks} tasks from '{ingestion.source_name}'",
    )
    print(f"    run_id     : {ingestion.run_id}")
    print(f"    source     : {ingestion.source_name}")
    print(f"    tasks      : {ingestion.total_tasks}")
    print(f"    types      : {', '.join(ingestion.task_types)}")
    dist_str = "  ".join(f"{p}×{c}" for p, c in sorted(ingestion.priority_distribution.items()))
    print(f"    priorities : {dist_str}")

    # ------------------------------------------------------------------ #
    # Step 2: Workload monitoring                                          #
    # ------------------------------------------------------------------ #
    _section("2", "Workload Monitoring")
    metrics = compute_metrics(ingestion.run_id, records)
    spike = detect_spikes(ingestion.run_id, records, cfg.spike_detection)
    store.save_workload_metrics(metrics)
    store.save_spike_analysis(spike)
    auditor.log(
        ingestion.run_id, "monitoring", "compute_metrics", "success",
        f"Total volume {metrics.total_data_volume_mb:.0f} MB, "
        f"avg {metrics.avg_processing_time_seconds:.0f}s/task",
    )
    auditor.log(
        ingestion.run_id, "monitoring", "detect_spikes",
        "alert" if spike.spike_detected else "success",
        f"Spike: {spike.spike_severity.upper()}, ratio {spike.intensity_ratio:.2f}x",
    )
    print(f"    total volume     : {metrics.total_data_volume_mb:,.0f} MB")
    print(f"    avg volume/task  : {metrics.avg_data_volume_mb:,.1f} MB")
    print(f"    avg proc time    : {metrics.avg_processing_time_seconds:.1f}s")
    print(f"    workload intensity: {metrics.workload_intensity:,.1f}")
    print(f"    intensity ratio  : {spike.intensity_ratio:.2f}x  [{spike.spike_severity.upper()} SPIKE]")
    if spike.spike_detected:
        print(f"    spike tasks      : {', '.join(spike.spike_task_ids)}")
        print(f"    ADVISORY         : {spike.recommendation}")

    # ------------------------------------------------------------------ #
    # Step 3: Pipeline profiling                                           #
    # ------------------------------------------------------------------ #
    _section("3", "Pipeline Profiling")
    pipeline_profile = profile_pipeline(ingestion.run_id, records, cfg.optimization)
    auditor.log(
        ingestion.run_id, "profiling", "profile_pipeline", "success",
        f"Bottlenecks: {pipeline_profile.bottleneck_count}, "
        f"avg efficiency {pipeline_profile.avg_efficiency_ratio:.3f} MB/s·core",
    )
    print(f"    bottlenecks       : {pipeline_profile.bottleneck_count}")
    print(f"    avg efficiency    : {pipeline_profile.avg_efficiency_ratio:.3f} MB/s·core")
    print(f"    critical path est : {pipeline_profile.critical_path_estimate_seconds:.0f}s")
    if pipeline_profile.bottleneck_task_ids:
        for tid in pipeline_profile.bottleneck_task_ids:
            tp = next(p for p in pipeline_profile.task_profiles if p.task_id == tid)
            print(f"    BOTTLENECK [{tid}] {tp.task_name}: {tp.bottleneck_reason}")

    # ------------------------------------------------------------------ #
    # Step 4: Resource estimation                                          #
    # ------------------------------------------------------------------ #
    _section("4", "Resource Estimation")
    resources = estimate_resources(
        ingestion.run_id, records, cfg.resource, cfg.scheduling.max_concurrent_tasks
    )
    auditor.log(
        ingestion.run_id, "resource", "estimate_resources",
        "alert" if resources.contention_detected else "success",
        f"Peak CPU {resources.peak_concurrent_cpu} cores, "
        f"Peak Memory {resources.peak_concurrent_memory_gb:.0f} GB, "
        f"Contention: {resources.contention_detected}",
    )
    print(f"    total declared CPU : {resources.total_declared_cpu} cores")
    print(f"    total declared mem : {resources.total_declared_memory_gb:.0f} GB")
    print(f"    peak concurrent CPU: {resources.peak_concurrent_cpu} cores")
    print(f"    peak concurrent mem: {resources.peak_concurrent_memory_gb:.0f} GB")
    print(f"    contention detected: {resources.contention_detected}")
    if resources.contention_task_ids:
        print(f"    contention tasks   : {', '.join(resources.contention_task_ids)}")

    # ------------------------------------------------------------------ #
    # Step 5: SLA evaluation                                               #
    # ------------------------------------------------------------------ #
    _section("5", "SLA Evaluation")
    sla_report = evaluate_sla(ingestion.run_id, records, cfg.sla)
    store.save_sla_report(sla_report)
    auditor.log(
        ingestion.run_id, "sla", "evaluate_sla",
        "fail" if sla_report.violations else "pass",
        f"Compliance {sla_report.compliance_rate:.1f}%, "
        f"violations: {sla_report.violation_count}",
    )
    print(f"    compliant         : {sla_report.compliant_count}/{sla_report.total_tasks} "
          f"({sla_report.compliance_rate:.1f}%)")
    print(f"    violations        : {sla_report.violation_count}")
    print(f"    overall status    : {sla_report.overall_status.upper()}")
    for v in sla_report.violations:
        print(
            f"    [{v.severity.upper():8}] {v.task_id} {v.task_name}: "
            f"{v.actual_seconds:.0f}s vs {v.deadline_seconds:.0f}s deadline "
            f"(+{v.overage_pct:.1f}%)"
        )

    # ------------------------------------------------------------------ #
    # Step 6: Adaptive scheduling                                          #
    # ------------------------------------------------------------------ #
    _section("6", "Adaptive Scheduling")
    schedule = schedule_tasks(ingestion.run_id, records, cfg.scheduling)
    store.save_schedule_result(schedule)
    auditor.log(
        ingestion.run_id, "scheduling", "schedule_tasks", "success",
        f"Algorithm: {schedule.algorithm}, groups: {schedule.parallelization_groups}, "
        f"estimated: {schedule.total_estimated_seconds:.0f}s",
    )
    print(f"    algorithm         : {schedule.algorithm}")
    print(f"    parallel groups   : {schedule.parallelization_groups}")
    print(f"    total estimated   : {schedule.total_estimated_seconds:.0f}s")
    print(f"    SLA at risk       : {schedule.sla_at_risk_count} tasks")
    if schedule.sla_at_risk_task_ids:
        print(f"    at-risk task IDs  : {', '.join(schedule.sla_at_risk_task_ids)}")

    # ------------------------------------------------------------------ #
    # Step 7: Optimization recommendations                                 #
    # ------------------------------------------------------------------ #
    _section("7", "Optimization Recommendations")
    optimization = generate_recommendations(
        ingestion.run_id, records, pipeline_profile, sla_report, spike, cfg.optimization
    )
    store.save_optimization_result(optimization)
    auditor.log(
        ingestion.run_id, "optimization", "generate_recommendations", "success",
        f"Health score {optimization.overall_health_score:.1f}/100, "
        f"actions: {len(optimization.actions)} "
        f"(critical: {optimization.critical_action_count})",
    )
    print(f"    total actions     : {len(optimization.actions)}")
    print(f"    critical actions  : {optimization.critical_action_count}")
    print(f"    high actions      : {optimization.high_action_count}")
    for action in sorted(
        optimization.actions,
        key=lambda a: {"critical": 0, "high": 1, "medium": 2, "low": 3}.get(a.priority, 9),
    ):
        print(
            f"    [{action.priority.upper():8}] [{action.action:12}] {action.task_id} "
            f"{action.task_name} — {action.reason[:60]}… "
            f"(est. -{action.expected_improvement_pct:.0f}%)"
        )

    # ------------------------------------------------------------------ #
    # Verification summary                                                 #
    # ------------------------------------------------------------------ #
    _banner("VERIFICATION SUMMARY")
    audit_count = auditor.event_count(ingestion.run_id)
    status_icon = "WARNING" if sla_report.overall_status != "compliant" else "OK"
    print(f"  Run ID            : {ingestion.run_id}")
    print(f"  Source            : {ingestion.source_name}")
    print(f"  Tasks analysed    : {ingestion.total_tasks}")
    print(f"  Workload spike    : {spike.spike_severity.upper()}")
    print(f"  Bottlenecks       : {pipeline_profile.bottleneck_count}")
    print(f"  SLA compliance    : {sla_report.compliance_rate:.1f}%  [{status_icon}]")
    print(f"  SLA violations    : {sla_report.violation_count}")
    print(f"  Schedule groups   : {schedule.parallelization_groups}")
    print(f"  Estimated runtime : {schedule.total_estimated_seconds:.0f}s")
    print(f"  Optimization acts : {len(optimization.actions)}")
    print(f"  Health score      : {optimization.overall_health_score:.1f}/100")
    print(f"  Audit events      : {audit_count}")
    print("=" * 64)

    return optimization


def _banner(title: str) -> None:
    print("\n" + "=" * 64)
    print(f"  {title}")
    print("=" * 64)


def _section(num: str, title: str) -> None:
    print(f"\n[{num}] {title}")


if __name__ == "__main__":
    run_pipeline()
