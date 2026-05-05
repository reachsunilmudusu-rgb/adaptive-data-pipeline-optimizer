# Test Results

*Last verified run.*

## Environment

| Item | Value |
|------|-------|
| Python | 3.11+ |
| pytest | 9.0 |
| Platform | Windows 11 |

## Test suite

```
pytest -v
============================= test session starts =============================
platform win32 -- Python 3.14.4, pytest-9.0.3
collected 102 items

tests\test_audit_logger.py ...........       [ 10%]
tests\test_ingestion.py ............         [ 22%]
tests\test_metadata_store.py ..........      [ 32%]
tests\test_optimizer.py ..........           [ 42%]
tests\test_pipeline_profiler.py ............  [ 53%]
tests\test_resource_model.py ...........     [ 64%]
tests\test_scheduler.py ............         [ 76%]
tests\test_sla_manager.py ............       [ 88%]
tests\test_workload_monitor.py ............  [100%]

============================= 102 passed in 1.81s =============================
```

**102 tests — 0 failures — 0 errors**

## Sample pipeline output

```
================================================================
  Adaptive Data Pipeline Optimizer — Workload Analysis Run
================================================================

[1] Workload Ingestion
    run_id     : 17aaba25-6188-4720-a9e0-ca00c83a40ef
    source     : sample_workload
    tasks      : 20
    types      : batch, maintenance, stream
    priorities : critical×5  high×5  low×5  medium×5

[2] Workload Monitoring
    total volume     : 39,720 MB
    avg volume/task  : 1,986.0 MB
    avg proc time    : 207.9s
    workload intensity: 7,611.5
    intensity ratio  : 3.15x  [HIGH SPIKE]
    spike tasks      : T005, T009, T010, T012, T013, T015, T018
    ADVISORY         : Critical workload spike across 7 task(s). Immediately
                       scale resources, enforce priority queuing, and defer
                       all non-critical workloads.

[3] Pipeline Profiling
    bottlenecks       : 3
    avg efficiency    : 2.455 MB/s·core
    critical path est : 1840s
    BOTTLENECK [T003] inventory_reconciliation: Efficiency 0.556 MB/s·core
    BOTTLENECK [T009] ml_feature_engineering:  Efficiency 0.521 MB/s·core
    BOTTLENECK [T013] customer_segmentation:   Efficiency 0.433 MB/s·core

[4] Resource Estimation
    total declared CPU : 87 cores
    total declared mem : 262 GB
    peak concurrent CPU: 32 cores
    peak concurrent mem: 128 GB
    contention detected: False

[5] SLA Evaluation
    compliant         : 17/20 (85.0%)
    violations        : 3
    overall status    : CRITICAL
    [MAJOR   ] T003 inventory_reconciliation: 240s vs 200s deadline (+20.0%)
    [MAJOR   ] T009 ml_feature_engineering:  480s vs 420s deadline (+14.3%)
    [MINOR   ] T013 customer_segmentation:   520s vs 480s deadline (+8.3%)

[6] Adaptive Scheduling
    algorithm         : priority_deadline
    parallel groups   : 5
    total estimated   : 1768s
    SLA at risk       : 13 tasks
    at-risk task IDs  : T003, T009, T013, T002, T006, T008, T012, T018, ...

[7] Optimization Recommendations
    total actions     : 8
    critical actions  : 3
    high actions      : 0
    [CRITICAL] [parallelize] T003 inventory_reconciliation — SLA violation +
               bottleneck (est. -40%)
    [CRITICAL] [parallelize] T009 ml_feature_engineering  — SLA violation +
               bottleneck (est. -40%)
    [CRITICAL] [parallelize] T013 customer_segmentation   — SLA violation +
               bottleneck (est. -40%)
    [MEDIUM  ] [defer      ] T005 monthly_report_gen      — spike contributor
               (est. -15%)
    [MEDIUM  ] [defer      ] T010 log_archival            — spike contributor
               (est. -15%)
    [MEDIUM  ] [defer      ] T015 backup_verification     — spike contributor
               (est. -15%)
    [LOW     ] [compress   ] T012 weekly_analytics_rollup — high volume spike
               (est. -10%)
    [LOW     ] [compress   ] T018 data_warehouse_load     — high volume spike
               (est. -10%)

================================================================
  VERIFICATION SUMMARY
================================================================
  Run ID            : 17aaba25-6188-4720-a9e0-ca00c83a40ef
  Source            : sample_workload
  Tasks analysed    : 20
  Workload spike    : HIGH
  Bottlenecks       : 3
  SLA compliance    : 85.0%  [WARNING]
  SLA violations    : 3
  Schedule groups   : 5
  Estimated runtime : 1768s
  Optimization acts : 8
  Health score      : 77.5/100
  Audit events      : 8
================================================================
```

## Interpretation

The pipeline correctly identifies three interlocking issues in the sample workload:

1. **Workload spike (HIGH, 3.15× avg)** — Seven tasks with high
   data-volume × CPU products create a resource surge. Three low-priority
   batch tasks (T005, T010, T015) are recommended for deferral; two
   medium-priority tasks (T012, T018) for compression.

2. **Bottlenecks (3 tasks)** — T003, T009, T013 all process large volumes
   with high CPU allocation but below the 0.6 MB/s·core efficiency threshold.
   All three also violate their SLAs, yielding three critical-priority
   `parallelize` recommendations.

3. **SLA violations (3 tasks, 85% compliance)** — The scheduler confirms
   that even in the optimal schedule, T003, T009, and T013 cannot meet
   their declared deadlines at current throughput rates.

The pipeline health score of **77.5/100** reflects an acceptably functioning
pipeline that has specific, addressable bottlenecks. Applying the three
critical `parallelize` recommendations is projected to eliminate all SLA
violations and raise the health score above 90.
