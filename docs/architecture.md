# Architecture

## Pipeline data flow

```
Workload CSV
        │
        ▼
┌──────────────────────┐
│  Ingestion           │  CSV loading, column validation, priority check
└────────┬─────────────┘
         │ WorkloadIngestionResult + List[WorkloadRecord]
         ▼
┌──────────────────────┐
│  Workload Monitor    │  Intensity metrics, spike detection, severity
└────────┬─────────────┘
         │ WorkloadMetrics, SpikeAnalysis
         ▼
┌──────────────────────┐
│  Pipeline Profiler   │  Per-task efficiency, bottleneck detection
└────────┬─────────────┘
         │ PipelineProfile
         ▼
┌──────────────────────┐
│  Resource Model      │  CPU / memory estimation, contention detection
└────────┬─────────────┘
         │ ResourceAllocation
         ▼
┌──────────────────────┐
│  SLA Manager         │  Violation detection, severity classification
└────────┬─────────────┘
         │ SLAReport
         ▼
┌──────────────────────┐
│  Adaptive Scheduler  │  Priority-deadline ordering, parallel groups
└────────┬─────────────┘
         │ ScheduleResult
         ▼
┌──────────────────────┐
│  Optimizer           │  Corrective actions, health score, recommendations
└────────┬─────────────┘
         │ OptimizationResult
         ▼
┌──────────────────────┐
│  Audit Logger        │  Immutable event trail per stage
├──────────────────────┤
│  Metadata Store      │  SQLite persistence for all stage outputs
└──────────────────────┘
```

## Module responsibilities

| Module | Responsibility |
|--------|---------------|
| `ingestion.py` | CSV loading, required column checks, priority/type validation |
| `workload_monitor.py` | Workload intensity metrics, spike detection with severity classification |
| `pipeline_profiler.py` | Per-task efficiency ratio, bottleneck identification, critical path estimate |
| `resource_model.py` | CPU/memory estimation, peak concurrency, contention detection |
| `sla_manager.py` | SLA compliance evaluation, violation classification (minor/major/critical) |
| `scheduler.py` | Priority-deadline task ordering, parallel execution group assignment |
| `optimizer.py` | Corrective action generation, pipeline health score computation |
| `audit_logger.py` | Timestamped, run-scoped event log stored in SQLite |
| `metadata_store.py` | SQLite persistence and retrieval for all stage result types |
| `config.py` | Dataclass-based configuration for all pipeline components |
| `exceptions.py` | Typed exception hierarchy, one class per pipeline stage |

## Storage

`MetadataStore` and `AuditLogger` share a single SQLite database file (configurable
via `StorageConfig.db_path`). Seven tables:

- `workload_runs`
- `workload_metrics`
- `spike_analyses`
- `sla_reports`
- `schedule_results`
- `optimization_results`
- `audit_events`

No external database server is required.
