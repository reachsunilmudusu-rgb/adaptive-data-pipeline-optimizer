from dataclasses import dataclass, field
from typing import Dict


@dataclass
class SchedulingConfig:
    algorithm: str = "priority_deadline"
    max_concurrent_tasks: int = 4
    time_slot_seconds: int = 60


@dataclass
class SpikeDetectionConfig:
    baseline_window_tasks: int = 5
    spike_threshold_multiplier: float = 1.5
    severity_thresholds: Dict[str, float] = field(
        default_factory=lambda: {"low": 1.5, "medium": 2.0, "high": 3.0}
    )


@dataclass
class SLAConfig:
    default_slack_buffer_pct: float = 10.0
    violation_thresholds: Dict[str, float] = field(
        default_factory=lambda: {"minor": 10.0, "major": 25.0}
    )


@dataclass
class ResourceConfig:
    default_cpu_cores: int = 2
    default_memory_gb: float = 4.0
    max_cpu_cores: int = 32
    max_memory_gb: float = 128.0
    efficiency_threshold: float = 0.6
    target_throughput_mbps_per_core: float = 5.0


@dataclass
class OptimizationConfig:
    bottleneck_efficiency_threshold: float = 0.6
    bottleneck_min_volume_mb: float = 100.0
    parallelization_speedup_factor: float = 0.60
    scale_up_speedup_factor: float = 0.40


@dataclass
class StorageConfig:
    db_path: str = "adpo_metadata.db"


@dataclass
class PipelineConfig:
    scheduling: SchedulingConfig = field(default_factory=SchedulingConfig)
    spike_detection: SpikeDetectionConfig = field(default_factory=SpikeDetectionConfig)
    sla: SLAConfig = field(default_factory=SLAConfig)
    resource: ResourceConfig = field(default_factory=ResourceConfig)
    optimization: OptimizationConfig = field(default_factory=OptimizationConfig)
    storage: StorageConfig = field(default_factory=StorageConfig)
