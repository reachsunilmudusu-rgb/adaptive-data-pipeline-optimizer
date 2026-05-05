# Adaptive Data Pipeline Optimizer

A production-style reference implementation of a dynamic workload optimization
framework for enterprise data platforms, demonstrating adaptive data pipelines,
SLA-aware execution, bottleneck detection, and self-optimizing recommendations.

> This framework was originally conceptualized in April 2022 and later
> formalized as a GitHub reference implementation based on the published
> research paper.

**Research paper reference:**  
*Dynamic Workload Optimization in Enterprise Data Platforms through Adaptive
Data Pipelines.*  
https://www.researchgate.net/publication/404181775

---

## What this demonstrates

- Real-time workload intensity monitoring and spike detection with severity levels
- Per-task pipeline profiling using an efficiency ratio (MB/s per CPU core)
- Adaptive scheduling via a priority-deadline composite algorithm
- SLA compliance evaluation with violation severity classification
- Resource estimation and peak-concurrency contention detection
- A self-optimizing recommendation engine that translates monitoring signals
  into prioritised corrective actions
- Full audit trail and SQLite-backed metadata persistence for every run
- 102 pytest tests covering all nine modules

---

## Architecture overview

```
Workload CSV
     │
     ▼
Ingestion          — column validation, priority check, UUID run ID
     │
     ▼
Workload Monitor   — intensity metrics, spike detection (low/medium/high)
     │
     ▼
Pipeline Profiler  — efficiency ratio, bottleneck identification
     │
     ▼
Resource Model     — CPU/memory estimation, contention detection
     │
     ▼
SLA Manager        — compliance evaluation, violation classification
     │
     ▼
Adaptive Scheduler — priority-deadline ordering, parallel groups
     │
     ▼
Optimizer          — corrective actions, pipeline health score (0–100)
     │
     ▼
Audit Logger + Metadata Store   — SQLite-backed persistence
```

Scheduling weights: `critical → high → medium → low`, then by SLA tightness
within each tier.

See `docs/architecture.md` and `docs/optimization_strategy.md` for full details.

---

## Installation

**Requirements:** Python 3.11+

```bash
git clone https://github.com/reachsunilmudusu-rgb/adaptive-data-pipeline-optimizer.git
cd adaptive-data-pipeline-optimizer

python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

pip install -e ".[dev]"
```

---

## Quick start

```bash
python examples/sample_pipeline.py
```

The pipeline analyses `examples/sample_workload.csv` (20 mixed-priority tasks)
against `examples/optimization_policies.yaml` and prints a full verification
summary.

---

## Example output

```
================================================================
  Adaptive Data Pipeline Optimizer — Workload Analysis Run
================================================================

[2] Workload Monitoring
    intensity ratio  : 3.15x  [HIGH SPIKE]
    spike tasks      : T005, T009, T010, T012, T013, T015, T018

[3] Pipeline Profiling
    bottlenecks       : 3
    BOTTLENECK [T003] inventory_reconciliation: 0.556 MB/s·core
    BOTTLENECK [T009] ml_feature_engineering:  0.521 MB/s·core
    BOTTLENECK [T013] customer_segmentation:   0.433 MB/s·core

[5] SLA Evaluation
    compliant         : 17/20 (85.0%)
    [MAJOR] T003: 240s vs 200s deadline (+20.0%)
    [MAJOR] T009: 480s vs 420s deadline (+14.3%)
    [MINOR] T013: 520s vs 480s deadline (+8.3%)

[7] Optimization Recommendations
    [CRITICAL] [parallelize] T003 — SLA violation + bottleneck (est. -40%)
    [CRITICAL] [parallelize] T009 — SLA violation + bottleneck (est. -40%)
    [CRITICAL] [parallelize] T013 — SLA violation + bottleneck (est. -40%)

  Health score      : 77.5/100
  SLA compliance    : 85.0%
  Audit events      : 8
```

Full output in `docs/test_results.md`.

---

## Tests

```bash
pytest -q
```

**102 tests — 0 failures** across all nine modules:

| Test file | Tests |
|-----------|-------|
| test_ingestion.py | 12 |
| test_workload_monitor.py | 12 |
| test_pipeline_profiler.py | 12 |
| test_resource_model.py | 11 |
| test_sla_manager.py | 12 |
| test_scheduler.py | 12 |
| test_optimizer.py | 10 |
| test_audit_logger.py | 11 |
| test_metadata_store.py | 10 |

---

## Optimization policies

Edit `examples/optimization_policies.yaml` to configure:

- Scheduling algorithm and max concurrent tasks
- Spike detection threshold and severity levels
- SLA violation classification thresholds
- Resource limits and efficiency target
- Bottleneck efficiency threshold

See `docs/optimization_strategy.md` for the full policy schema.

---

## Verification checklist

A pipeline run is healthy when:

- [ ] Zero critical SLA violations
- [ ] Zero bottleneck tasks (or parallelisation actions in place)
- [ ] No workload spike above `medium` severity
- [ ] `SLAReport.compliance_rate >= 90%`
- [ ] `OptimizationResult.overall_health_score >= 80`
- [ ] All stages have audit events
- [ ] Results persisted to `MetadataStore`

Full checklist in `docs/verification_checklist.md`.

---

## Repository structure

```
adaptive-data-pipeline-optimizer/
  src/adpo/
    ingestion.py        — CSV loading, validation, run ID
    workload_monitor.py — intensity metrics, spike detection
    pipeline_profiler.py — efficiency, bottleneck identification
    resource_model.py   — CPU/memory estimation, contention
    sla_manager.py      — SLA compliance, violation severity
    scheduler.py        — priority-deadline ordering, parallel groups
    optimizer.py        — corrective actions, health score
    audit_logger.py     — immutable event log
    metadata_store.py   — SQLite persistence
    config.py           — configuration dataclasses
    exceptions.py       — typed exception hierarchy
  examples/
    sample_pipeline.py         — end-to-end pipeline
    sample_workload.csv        — 20-task mixed-priority demo workload
    optimization_policies.yaml — governance and tuning policies
  tests/                       — 102 pytest tests
  docs/                        — architecture, paper mapping, strategy
```

---

## License

MIT License — see `LICENSE`.

---

## Citation

*Dynamic Workload Optimization in Enterprise Data Platforms through Adaptive
Data Pipelines.*  
https://www.researchgate.net/publication/404181775
