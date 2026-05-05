# Workload Model

## WorkloadRecord schema

Each row in the workload CSV maps to a `WorkloadRecord`:

| Field | Type | Description |
|-------|------|-------------|
| `task_id` | str | Unique task identifier |
| `task_name` | str | Human-readable task label |
| `priority` | str | One of: `critical`, `high`, `medium`, `low` |
| `data_volume_mb` | float | Input data volume in megabytes |
| `processing_time_seconds` | float | Observed or estimated execution time |
| `cpu_cores_required` | int | CPU cores allocated to the task |
| `memory_gb_required` | float | RAM allocated to the task in GB |
| `arrival_time` | str | ISO-8601 timestamp when the task entered the queue |
| `sla_deadline_seconds` | float | Maximum allowed execution time in seconds |
| `task_type` | str | One of: `batch`, `stream`, `interactive`, `maintenance` |

## Workload intensity

Workload intensity is the primary signal used for spike detection:

```
intensity(task) = data_volume_mb × cpu_cores_required
avg_intensity    = mean(intensity) over all tasks
```

A task is flagged as a spike contributor when:
```
intensity(task) ≥ avg_intensity × spike_threshold_multiplier
```

## Spike severity classification

| Intensity ratio (peak / avg) | Severity |
|------------------------------|----------|
| < threshold (default 1.5×) | none |
| 1.5× – 2.0× | low |
| 2.0× – 3.0× | medium |
| ≥ 3.0× | high |

## Pipeline efficiency ratio

Efficiency is computed per task to identify bottlenecks:

```
efficiency = data_volume_mb / (processing_time_seconds × cpu_cores_required)
           = MB/s per CPU core
```

Tasks are flagged as bottlenecks when:
- `task_type` is `batch` or `interactive`
- `data_volume_mb` ≥ `bottleneck_min_volume_mb` (default 100 MB)
- `efficiency` < `bottleneck_efficiency_threshold` (default 0.6 MB/s·core)

Stream and maintenance tasks are excluded because their small data volumes
naturally produce lower efficiency ratios.
