import pytest

from adpo.metadata_store import MetadataStore
from adpo.ingestion import load_workload
from adpo.workload_monitor import compute_metrics, detect_spikes
from adpo.pipeline_profiler import profile_pipeline
from adpo.sla_manager import evaluate_sla
from adpo.scheduler import schedule_tasks
from adpo.optimizer import generate_recommendations


def _full_run(csv_file, tmp_db):
    store = MetadataStore(tmp_db)
    ingestion, records = load_workload(csv_file)
    store.save_workload_run(ingestion)

    metrics = compute_metrics(ingestion.run_id, records)
    store.save_workload_metrics(metrics)

    spike = detect_spikes(ingestion.run_id, records)
    store.save_spike_analysis(spike)

    sla = evaluate_sla(ingestion.run_id, records)
    store.save_sla_report(sla)

    sched = schedule_tasks(ingestion.run_id, records)
    store.save_schedule_result(sched)

    prof = profile_pipeline(ingestion.run_id, records)
    opt = generate_recommendations(ingestion.run_id, records, prof, sla, spike)
    store.save_optimization_result(opt)

    return store, ingestion, opt


def test_save_workload_run_and_list(csv_file, tmp_db):
    store = MetadataStore(tmp_db)
    ingestion, _ = load_workload(csv_file)
    store.save_workload_run(ingestion)
    runs = store.list_runs()
    assert len(runs) == 1
    assert runs[0]["run_id"] == ingestion.run_id


def test_list_runs_empty_initially(tmp_db):
    store = MetadataStore(tmp_db)
    assert store.list_runs() == []


def test_save_and_retrieve_optimization_result(csv_file, tmp_db):
    store, ingestion, original_opt = _full_run(csv_file, tmp_db)
    retrieved = store.get_optimization_result(ingestion.run_id)
    assert retrieved is not None
    assert retrieved.overall_health_score == original_opt.overall_health_score
    assert retrieved.total_tasks == original_opt.total_tasks


def test_get_optimization_result_none_for_unknown(tmp_db):
    store = MetadataStore(tmp_db)
    assert store.get_optimization_result("no-such-run") is None


def test_save_workload_metrics(csv_file, tmp_db):
    store = MetadataStore(tmp_db)
    ingestion, records = load_workload(csv_file)
    metrics = compute_metrics(ingestion.run_id, records)
    store.save_workload_metrics(metrics)


def test_save_spike_analysis(csv_file, tmp_db):
    store = MetadataStore(tmp_db)
    ingestion, records = load_workload(csv_file)
    spike = detect_spikes(ingestion.run_id, records)
    store.save_spike_analysis(spike)


def test_save_sla_report(csv_file, tmp_db):
    store = MetadataStore(tmp_db)
    ingestion, records = load_workload(csv_file)
    sla = evaluate_sla(ingestion.run_id, records)
    store.save_sla_report(sla)


def test_save_schedule_result(csv_file, tmp_db):
    store = MetadataStore(tmp_db)
    ingestion, records = load_workload(csv_file)
    sched = schedule_tasks(ingestion.run_id, records)
    store.save_schedule_result(sched)


def test_multiple_runs_listed(tmp_path, tmp_db):
    import pandas as pd

    store = MetadataStore(tmp_db)
    for i in range(3):
        p = tmp_path / f"wl_{i}.csv"
        pd.DataFrame(
            {
                "task_id": [f"T{i}"],
                "task_name": [f"task_{i}"],
                "priority": ["medium"],
                "data_volume_mb": [100.0],
                "processing_time_seconds": [50.0],
                "cpu_cores_required": [2],
                "memory_gb_required": [4.0],
                "arrival_time": ["2024-01-01"],
                "sla_deadline_seconds": [100.0],
                "task_type": ["batch"],
            }
        ).to_csv(p, index=False)
        ingestion, _ = load_workload(str(p))
        store.save_workload_run(ingestion)

    assert len(store.list_runs()) == 3


def test_idempotent_save_replaces(csv_file, tmp_db):
    store = MetadataStore(tmp_db)
    ingestion, _ = load_workload(csv_file)
    store.save_workload_run(ingestion)
    store.save_workload_run(ingestion)
    assert len(store.list_runs()) == 1
