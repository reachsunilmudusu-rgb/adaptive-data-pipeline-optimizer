# Verification Checklist

A workload run is considered successfully optimized when all of the following pass.

## Ingestion
- [ ] Workload CSV exists and is non-empty
- [ ] All required columns are present
- [ ] Priority values are in `{critical, high, medium, low}`
- [ ] `WorkloadIngestionResult.run_id` is a valid UUID
- [ ] `WorkloadIngestionResult.loaded_at` is populated

## Workload monitoring
- [ ] `WorkloadMetrics.total_data_volume_mb` is positive
- [ ] `SpikeAnalysis` evaluated successfully
- [ ] Spike severity is `none` or escalation plan documented
- [ ] Audit event logged for monitoring stage

## Pipeline profiling
- [ ] All tasks profiled
- [ ] Bottleneck tasks identified
- [ ] Bottleneck reasons are human-readable
- [ ] Audit event logged for profiling stage

## Resource estimation
- [ ] Resource estimates produced for all tasks
- [ ] `ResourceAllocation.contention_detected` is `False` (or contention plan in place)
- [ ] No task exceeds `ResourceConfig.max_cpu_cores` or `max_memory_gb`

## SLA evaluation
- [ ] `SLAReport.compliance_rate >= 90%` for healthy pipeline
- [ ] Zero `critical` severity violations for critical-priority tasks
- [ ] All violations have documented remediation actions
- [ ] `SLAReport.overall_status` is `"compliant"` or `"warning"` with action plan

## Adaptive scheduling
- [ ] All tasks scheduled into parallel groups
- [ ] `sla_at_risk_count == 0` (or at-risk tasks are addressed by optimizer)
- [ ] Schedule algorithm is `priority_deadline`
- [ ] Audit event logged for scheduling stage

## Optimization
- [ ] `OptimizationResult.overall_health_score >= 80` for healthy pipeline
- [ ] All `critical` priority actions reviewed before next run
- [ ] `OptimizationResult` persisted to `MetadataStore`
- [ ] Audit event logged for optimization stage

## Audit trail
- [ ] At least one audit event per pipeline stage (≥ 7 events for a full run)
- [ ] No `"fail"` or `"error"` status events without corresponding corrective action
- [ ] All events have populated `stage`, `action`, `status`, `detail`

## Pipeline health score thresholds

| Score | Status | Action |
|-------|--------|--------|
| ≥ 90 | Healthy | No action required |
| 75 – 89 | Acceptable | Review high-priority actions |
| 60 – 74 | Degraded | Address bottlenecks and SLA violations |
| < 60 | Critical | Halt non-critical workloads; immediate remediation |
