# Optimization Strategy

## Pipeline health score

The overall health score is a single 0–100 indicator computed at the end of each
pipeline run:

```
score = 100
score -= (violation_count / total_tasks) × 30    # SLA compliance (up to 30 pts)
score -= (bottleneck_count / total_tasks) × 20   # Pipeline efficiency (up to 20 pts)
score -= spike_penalty                            # Workload stability (up to 15 pts)
score = max(0, score)
```

Spike penalties: `none` → 0, `low` → 5, `medium` → 10, `high` → 15.

## Corrective action types

| Action | Trigger condition | Priority |
|--------|------------------|----------|
| `parallelize` | SLA violation + bottleneck | critical |
| `scale_up` | SLA violation, high-priority task, no bottleneck | high |
| `reschedule` | SLA violation, lower-priority task, no bottleneck | high |
| `defer` | Spike contributor, low-priority, within SLA | medium |
| `compress` | Spike contributor, medium-priority batch, within SLA | low |

## Adaptive scheduling algorithm: priority_deadline

Tasks are sorted by:

1. **Priority rank** (critical → high → medium → low)
2. **SLA tightness** (smallest `sla_deadline_seconds` first, within the same priority tier)

Then partitioned into parallel execution groups of at most `max_concurrent_tasks`
tasks. Groups execute sequentially; tasks within a group run in parallel.

```
Group 0 (t=0)   : top-N tasks by priority + tightness
Group 1 (t=T0)  : next-N tasks, starting after Group 0 completes
...
```

The SLA slack for each task is:

```
sla_slack = sla_deadline_seconds - processing_time_seconds - group_start_time
```

A negative `sla_slack` indicates the task cannot meet its SLA deadline even in
the optimal schedule, and is reported as "at risk."

## Expected improvements

| Action | Expected reduction in processing time |
|--------|--------------------------------------|
| `parallelize` | ~40% (configurable via `parallelization_speedup_factor`) |
| `scale_up` | ~60% (configurable via `scale_up_speedup_factor`) |
| `defer` | ~15% effective reduction through load redistribution |
| `compress` | ~10% effective reduction through I/O savings |

## SLA violation severity thresholds

| Overage (%) | Severity |
|-------------|----------|
| 0–10% | minor |
| 10–25% | major |
| > 25% | critical |

`GovernanceResult.overall_status` is:
- `compliant` — zero violations
- `warning` — violations present but no critical tasks affected
- `critical` — critical or major violations involving high-priority tasks

## Extending the optimizer

To add a new corrective action type:

1. Define the trigger condition in `optimizer.generate_recommendations`
2. Append an `OptimizationAction` with appropriate action name and priority
3. Document the expected improvement percentage
4. Add a test in `tests/test_optimizer.py`
