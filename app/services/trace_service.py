"""SIMULATION-ONLY public cloud trace ingestion and deterministic replay.

Supports normalized subsets of:
- Google Borg Cluster Trace (csv/json)
- Alibaba Cluster Trace (csv/json)
- Azure Public Dataset (csv/json)

Missing source fields are preserved as None/unavailable — never fabricated.
Explicit scenario defaults are applied only during replay and documented in metadata.
"""

from __future__ import annotations

import csv
import io
import json
from typing import Any

from app.models import Experiment, SchedulingRun, TraceDataset, VirtualMachine, db
from benchmarks.comparison import DEFAULT_BENCHMARK_VMS
from simulator.execution_simulator import run_execution_simulation

SUPPORTED_TRACE_SOURCES = ("borg", "alibaba", "azure")

_SOURCE_FIELD_MAPS: dict[str, dict[str, str]] = {
    "borg": {
        "record_id": "task_index",
        "timestamp": "time",  # microseconds in Borg v2/v3
        "duration": "duration_sec",
        "cpu": "cpu_request",
        "ram": "memory_request",
        "priority": "priority",
    },
    "alibaba": {
        "record_id": "task_name",
        "timestamp": "start_time",  # seconds
        "duration": "duration",
        "cpu": "plan_cpu",  # 100 = 1 core in Alibaba v2018
        "ram": "plan_mem",  # normalized 0..100
        "priority": "priority",
    },
    "azure": {
        "record_id": "vm_id",
        "timestamp": "timestamp_vm_created",  # seconds
        "duration": "lifetime_sec",
        "cpu": "vm_virtual_core_count",
        "ram": "vm_memory_gb",
        "priority": "priority",
    },
}


def _to_float(val: Any) -> float | None:
    if val in (None, "", "null", "None"):
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _parse_rows(raw_text: str, fmt: str) -> list[dict[str, Any]]:
    normalized = fmt.strip().lower()
    if normalized == "json":
        parsed = json.loads(raw_text)
        if isinstance(parsed, dict) and "records" in parsed:
            return list(parsed["records"])
        if isinstance(parsed, list):
            return list(parsed)
        raise ValueError("JSON trace must be a list of objects or {'records': [...]}.")
    if normalized == "csv":
        reader = csv.DictReader(io.StringIO(raw_text.strip()))
        if not reader.fieldnames:
            raise ValueError("CSV trace is missing a header row.")
        return [dict(r) for r in reader if any(r.values())]
    raise ValueError("Trace format must be 'csv' or 'json'.")


def import_public_trace(
    name: str,
    source_name: str,
    raw_content: str,
    fmt: str = "csv",
    release_version: str = "",
    max_rows: int = 500,
) -> TraceDataset:
    """Parse, normalize, and persist a bounded public-trace subset for SIMULATION MODE."""
    src = source_name.strip().lower()
    if src not in SUPPORTED_TRACE_SOURCES:
        raise ValueError(
            f"Unsupported trace source '{source_name}'. Allowed: {list(SUPPORTED_TRACE_SOURCES)}"
        )

    rows = _parse_rows(raw_content, fmt=fmt)
    fmap = _SOURCE_FIELD_MAPS[src]
    missing_counts: dict[str, int] = {
        "timestamp": 0,
        "duration": 0,
        "cpu": 0,
        "ram": 0,
        "priority": 0,
        "deadline": 0,
        "profit": 0,
        "dependencies": 0,
    }
    normalized_records: list[dict[str, Any]] = []
    skipped = 0

    for idx, row in enumerate(rows[:max_rows], start=1):
        rec_id = str(row.get(fmap["record_id"]) or f"{src}-{idx}")
        ts_raw = _to_float(row.get(fmap["timestamp"]))
        dur_raw = _to_float(row.get(fmap["duration"]))
        cpu_raw = _to_float(row.get(fmap["cpu"]))
        ram_raw = _to_float(row.get(fmap["ram"]))
        prio_raw = _to_float(row.get(fmap["priority"]))

        if ts_raw is None:
            missing_counts["timestamp"] += 1
        if dur_raw is None:
            missing_counts["duration"] += 1
        if cpu_raw is None:
            missing_counts["cpu"] += 1
        if ram_raw is None:
            missing_counts["ram"] += 1
        if prio_raw is None:
            missing_counts["priority"] += 1
        # Deadlines, profit, and dependencies are generally absent from public traces
        missing_counts["deadline"] += 1
        missing_counts["profit"] += 1
        missing_counts["dependencies"] += 1

        # Unit conversion preserving original timestamp
        ts_sec: float | None = None
        if ts_raw is not None:
            ts_sec = round(ts_raw / 1_000_000.0, 4) if src == "borg" else round(ts_raw, 4)

        cpu_cores: float | None = None
        if cpu_raw is not None:
            cpu_cores = round(cpu_raw / 100.0, 4) if src == "alibaba" else round(cpu_raw, 4)

        if ts_sec is None and cpu_cores is None and ram_raw is None:
            skipped += 1
            continue

        normalized_records.append(
            {
                "source_name": src,
                "original_id": rec_id,
                "source_timestamp_raw": ts_raw,
                "arrival_sec": ts_sec,
                "duration_sec": dur_raw,
                "cpu_requested": cpu_cores,
                "ram_requested": ram_raw,
                "priority": int(prio_raw) if prio_raw is not None else None,
                "deadline": None,
                "profit": None,
                "dependencies": None,
                "provenance": "SIMULATION · TRACE REPLAY",
            }
        )

    assumptions = (
        f"Imported from {src} ({release_version or 'unspecified version'}). "
        "Borg timestamps converted from microseconds to seconds; Alibaba plan_cpu divided by 100. "
        "Missing fields remain NULL and are NOT fabricated during import."
    )

    dataset = TraceDataset(
        name=name.strip() or f"{src}-trace-subset",
        source_name=src,
        release_version=release_version.strip() or None,
        rows_read=min(len(rows), max_rows),
        rows_accepted=len(normalized_records),
        rows_skipped=skipped,
        missing_fields_json=json.dumps(missing_counts),
        mapping_assumptions=assumptions,
        records_json=json.dumps(normalized_records),
    )
    db.session.add(dataset)
    db.session.commit()
    return dataset


def replay_trace_dataset(
    trace_id: int,
    algorithm: str = "edf",
    vm_strategy: str = "min_completion_time",
    execution_model: str = "concurrent",
    time_scale: float = 1.0,
    sample_size: int | None = None,
) -> dict[str, Any]:
    """Replay a trace subset strictly inside SIMULATION MODE using virtual clock."""
    dataset = db.session.get(TraceDataset, trace_id)
    if dataset is None:
        raise LookupError(f"Trace dataset #{trace_id} not found.")
    if time_scale <= 0:
        raise ValueError("time_scale must be > 0.")

    records: list[dict[str, Any]] = json.loads(dataset.records_json or "[]")
    if sample_size is not None and sample_size > 0:
        records = records[:sample_size]
    if not records:
        raise ValueError("Trace dataset contains no replayable records.")

    # Normalize timestamps relative to earliest arrival and apply explicit replay assumptions
    base_ts = min((r["arrival_sec"] for r in records if r["arrival_sec"] is not None), default=0.0)
    replay_tasks: list[dict[str, Any]] = []
    for idx, rec in enumerate(records, start=1):
        arrival_raw = rec["arrival_sec"] if rec["arrival_sec"] is not None else base_ts
        arrival_scaled = max(0, int(round((arrival_raw - base_ts) / time_scale)))
        duration_val = max(1, int(round(rec["duration_sec"] if rec["duration_sec"] is not None else 5)))
        cpu_val = max(1, int(round(rec["cpu_requested"] if rec["cpu_requested"] is not None else 1)))
        ram_val = max(1, int(round(rec["ram_requested"] if rec["ram_requested"] is not None else 1)))
        prio_val = max(1, min(10, int(rec["priority"] if rec["priority"] is not None else 3)))
        replay_tasks.append(
            {
                "task_id": idx,
                "name": f"{dataset.source_name}:{rec['original_id']}",
                "cpu_required": cpu_val,
                "ram_required": ram_val,
                "execution_time": duration_val,
                "arrival_time": arrival_scaled,
                # Explicit scenario assumption when deadline/profit absent from trace
                "deadline": arrival_scaled + duration_val + 20,
                "priority": prio_val,
                "profit": cpu_val * 10 + ram_val * 4,
            }
        )

    sim_vms = VirtualMachine.query.filter_by(backend_type="simulated").all()
    vm_pool = [v.to_dict() for v in sim_vms] if sim_vms else list(DEFAULT_BENCHMARK_VMS)

    report = run_execution_simulation(
        tasks=replay_tasks,
        vms=vm_pool,
        algorithm=algorithm,
        vm_strategy=vm_strategy,
        execution_model=execution_model,
    )

    exp = Experiment(
        name=f"TRACE_REPLAY-{dataset.source_name}-{dataset.name}",
        workload_pattern=f"trace_replay:{dataset.source_name}",
        workload_size=len(replay_tasks),
        random_seed=None,
        notes=(
            f"SIMULATION · TRACE REPLAY from dataset #{dataset.id} ({dataset.source_name}), "
            f"time_scale={time_scale}. Missing deadlines/profits used explicit scenario defaults."
        ),
    )
    db.session.add(exp)
    db.session.flush()

    run = SchedulingRun(
        algorithm_name=report.algorithm_name,
        execution_model=f"trace_replay:{execution_model}",
        total_tasks=report.metrics["total_tasks"],
        scheduled_tasks=report.metrics["scheduled_tasks"],
        rejected_tasks=report.metrics["rejected_tasks"],
        deadline_violations=report.metrics["deadline_violations"],
        cpu_utilization=report.metrics["cpu_utilization"],
        ram_utilization=report.metrics["ram_utilization"],
        total_cost=report.metrics["total_cost"],
        makespan=report.metrics["makespan"],
        algorithm_runtime_ms=report.metrics["algorithm_runtime_ms"],
        is_sample=False,
        experiment_id=exp.experiment_id,
    )
    db.session.add(run)
    db.session.commit()

    return {
        "domain": "SIMULATION",
        "source_label": "SIMULATION · TRACE REPLAY",
        "trace": dataset.to_dict(include_records=False),
        "experiment_id": exp.experiment_id,
        "run_id": run.run_id,
        "time_scale": time_scale,
        "metrics": report.metrics,
        "assumptions": [
            "Trace replay executed purely on the simulated clock — zero real containers invoked.",
            "Missing durations default to 5, CPU/RAM default to 1, priority defaults to 3, deadline defaults to arrival + duration + 20.",
        ],
    }
