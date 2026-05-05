import pytest

from adpo.audit_logger import AuditLogger, AuditEvent


def test_log_creates_event(tmp_db):
    logger = AuditLogger(tmp_db)
    event = logger.log("run-1", "ingestion", "load_workload", "success", "20 tasks")
    assert isinstance(event, AuditEvent)
    assert event.run_id == "run-1"
    assert event.stage == "ingestion"
    assert event.action == "load_workload"
    assert event.status == "success"
    assert event.detail == "20 tasks"


def test_event_id_is_uuid(tmp_db):
    logger = AuditLogger(tmp_db)
    event = logger.log("run-1", "monitoring", "detect_spikes", "alert")
    assert len(event.event_id) == 36
    assert event.event_id.count("-") == 4


def test_timestamp_populated(tmp_db):
    logger = AuditLogger(tmp_db)
    event = logger.log("run-1", "sla", "evaluate_sla", "pass")
    assert "T" in event.timestamp


def test_get_events_returns_all_for_run(tmp_db):
    logger = AuditLogger(tmp_db)
    for stage in ("ingestion", "monitoring", "profiling", "sla"):
        logger.log("run-1", stage, "run", "success")
    events = logger.get_events("run-1")
    assert len(events) == 4


def test_get_events_empty_for_unknown_run(tmp_db):
    logger = AuditLogger(tmp_db)
    assert logger.get_events("ghost-run") == []


def test_event_count(tmp_db):
    logger = AuditLogger(tmp_db)
    logger.log("run-2", "scheduling", "schedule_tasks", "success")
    logger.log("run-2", "optimization", "generate_recommendations", "success")
    assert logger.event_count("run-2") == 2


def test_event_count_zero_for_unknown(tmp_db):
    logger = AuditLogger(tmp_db)
    assert logger.event_count("no-such-run") == 0


def test_events_isolated_per_run(tmp_db):
    logger = AuditLogger(tmp_db)
    logger.log("run-A", "ingestion", "load", "success")
    logger.log("run-B", "ingestion", "load", "success")
    assert logger.event_count("run-A") == 1
    assert logger.event_count("run-B") == 1


def test_events_in_chronological_order(tmp_db):
    logger = AuditLogger(tmp_db)
    for action in ("a", "b", "c", "d", "e"):
        logger.log("run-3", "test", action, "success")
    events = logger.get_events("run-3")
    actions = [e.action for e in events]
    assert actions == ["a", "b", "c", "d", "e"]


def test_unique_event_ids(tmp_db):
    logger = AuditLogger(tmp_db)
    e1 = logger.log("run-4", "stage1", "action1", "success")
    e2 = logger.log("run-4", "stage2", "action2", "success")
    assert e1.event_id != e2.event_id


def test_empty_detail_defaults_to_empty_string(tmp_db):
    logger = AuditLogger(tmp_db)
    event = logger.log("run-5", "stage", "action", "success")
    assert event.detail == ""
