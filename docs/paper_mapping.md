# Paper Mapping

Maps the conceptual contributions of the published research paper to
implementation modules.

> This framework was originally conceptualized in April 2022 and later
> formalized as a GitHub reference implementation based on the published
> research paper.

**Reference:**  
*Dynamic Workload Optimization in Enterprise Data Platforms through Adaptive
Data Pipelines.*  
ResearchGate, 2022.  
https://www.researchgate.net/publication/404181775

---

## Paper concept → implementation

| Paper concept | Module | Notes |
|--------------|--------|-------|
| Adaptive data pipelines | `scheduler.py` | Priority-deadline algorithm with dynamic parallel group assignment |
| Dynamic workload monitoring | `workload_monitor.py` | Per-run intensity metrics and spike detection with severity levels |
| Pipeline bottleneck detection | `pipeline_profiler.py` | Efficiency ratio (MB/s·core) identifies under-performing tasks |
| Resource-aware execution | `resource_model.py` | CPU/memory estimation, peak-concurrency modelling, contention detection |
| SLA-aware scheduling | `sla_manager.py` + `scheduler.py` | Violation classification, at-risk task identification |
| Self-optimizing recommendations | `optimizer.py` | Translates monitoring signals into prioritised corrective actions |
| Governance and auditability | `audit_logger.py` + `metadata_store.py` | Immutable event trail and SQLite persistence for all run results |
| Declarative policy configuration | `optimization_policies.yaml` | Thresholds, weights, and algorithm selection in human-readable YAML |

## Design decisions aligned with the paper

**Why intensity-based spike detection rather than a fixed threshold?**  
The paper argues that adaptive pipelines must respond to *relative* workload
changes, not absolute limits. Comparing each task's intensity against the
rolling run average captures contextual spikes regardless of the absolute
data volume.

**Why a priority-deadline composite sort?**  
The paper identifies two competing scheduling objectives: service-level
compliance (deadline) and business criticality (priority). The composite key
resolves this by honouring priority tier first, then deadline tightness within
that tier — matching the paper's SLA-aware execution framework.

**Why separate profiling from optimization?**  
The paper treats pipeline profiling as an observational stage and optimization
as a decision stage. Conflating them would make it harder to replay historical
profiles against new optimization policies without re-running ingestion.

**Why a single composite health score?**  
Operational dashboards need a clear go/no-go signal. The 0–100 health score
distils multi-dimensional pipeline state into one actionable indicator, while
the component breakdown (compliance rate, bottleneck rate, spike severity)
preserves the detail needed for root-cause analysis.
