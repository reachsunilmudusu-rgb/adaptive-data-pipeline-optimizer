class ADPOError(Exception):
    """Base exception for all Adaptive Data Pipeline Optimizer errors."""


class IngestionError(ADPOError):
    """Raised when workload ingestion fails."""


class WorkloadMonitorError(ADPOError):
    """Raised when workload monitoring or spike detection fails."""


class ProfilerError(ADPOError):
    """Raised when pipeline profiling fails."""


class ResourceModelError(ADPOError):
    """Raised when resource estimation fails."""


class SLAError(ADPOError):
    """Raised when SLA evaluation fails."""


class SchedulerError(ADPOError):
    """Raised when adaptive scheduling fails."""


class OptimizerError(ADPOError):
    """Raised when optimization recommendation generation fails."""


class AuditError(ADPOError):
    """Raised when audit logging fails."""


class StorageError(ADPOError):
    """Raised when metadata persistence fails."""
