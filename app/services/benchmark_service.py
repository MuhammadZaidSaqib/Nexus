"""Benchmark execution, persistence, and CSV export service."""

from __future__ import annotations

import csv
import io
from typing import Any
from app.models import Experiment, SchedulingRun, Task, VirtualMachine, db
from benchmarks.comparison import DEFAULT_BENCHMARK_VMS, run_benchmark_comparison
from benchmarks.complexity import get_complexity_profile


def run_and_store_benchmark(
    scenario: str = "expected_case",
    workload_size: int = 20,
    seed: int = 42,
    algorithms: list[str] | None = None,
    execution_model: str = "concurrent",
    vm_strategy: str = "min_completion_time",
    use_db_data: bool = False,
    experiment_name: str | None = None,
) -> dict[str, Any]:
    """Execute a multi-algorithm benchmark and persist Experiment + SchedulingRun rows."""
    algo_list = algorithms or ["edf", "sjf", "priority", "dp"]

    vms_input: list[dict[str, Any]] | None = None
    tasks_override: list[dict[str, Any]] | None = None
    if use_db_data:
        db_vms = VirtualMachine.query.order_by(VirtualMachine.vm_id.asc()).all()
        db_tasks = Task.query.order_by(Task.task_id.asc()).all()
        if db_vms:
            vms_input = [vm.to_dict() for vm in db_vms]
        if db_tasks:
            tasks_override = [t.to_dict() for t in db_tasks]

    comparison = run_benchmark_comparison(
        algorithms=algo_list,
        scenario=scenario,
        size=workload_size,
        seed=seed,
        vms=vms_input if vms_input is not None else DEFAULT_BENCHMARK_VMS,
        execution_model=execution_model,
        vm_strategy=vm_strategy,
        tasks_override=tasks_override,
    )

    experiment = Experiment(
        name=experiment_name or f"Benchmark-{scenario}-{comparison['workload_size']}t-s{seed}",
        workload_pattern=scenario,
        workload_size=comparison["workload_size"],
        random_seed=seed,
        notes=comparison["scenario_meta"].get("characteristics", ""),
    )
    db.session.add(experiment)
    db.session.flush()

    for item in comparison["results"]:
        if item["status"] != "completed" or not item["metrics"]:
            continue
        m = item["metrics"]
        run = SchedulingRun(
            algorithm_name=item["algorithm_name"],
            execution_model=execution_model,
            total_tasks=m["total_tasks"],
            scheduled_tasks=m["scheduled_tasks"],
            rejected_tasks=m["rejected_tasks"],
            deadline_violations=m["deadline_violations"],
            cpu_utilization=m["cpu_utilization"],
            ram_utilization=m["ram_utilization"],
            total_cost=m["total_cost"],
            makespan=m["makespan"],
            algorithm_runtime_ms=m["algorithm_runtime_ms"],
            is_sample=False,
            experiment_id=experiment.experiment_id,
        )
        db.session.add(run)

    db.session.commit()
    comparison["experiment"] = experiment.to_dict()
    return comparison


def list_benchmark_experiments(limit: int = 20) -> list[dict[str, Any]]:
    """Return stored benchmark experiments along with their algorithm run rows."""
    experiments = (
        Experiment.query.order_by(Experiment.experiment_id.desc())
        .limit(limit)
        .all()
    )
    output: list[dict[str, Any]] = []
    for exp in experiments:
        runs = [
            {**run.to_dict(), "complexity": get_complexity_profile(run.algorithm_name)}
            for run in exp.scheduling_runs
        ]
        output.append(
            {
                **exp.to_dict(),
                "runs": runs,
            }
        )
    return output


def export_benchmarks_csv(experiment_id: int | None = None) -> str:
    """Export stored benchmark runs to RFC-4180 CSV text."""
    query = SchedulingRun.query
    if experiment_id is not None:
        query = query.filter(SchedulingRun.experiment_id == experiment_id)
    else:
        query = query.filter(SchedulingRun.experiment_id.isnot(None))

    runs = query.order_by(SchedulingRun.run_id.desc()).all()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "run_id",
            "experiment_id",
            "experiment_name",
            "workload_pattern",
            "workload_size",
            "random_seed",
            "algorithm_name",
            "execution_model",
            "total_tasks",
            "scheduled_tasks",
            "rejected_tasks",
            "deadline_violations",
            "cpu_utilization_pct",
            "ram_utilization_pct",
            "total_cost",
            "makespan",
            "algorithm_runtime_ms",
            "created_at",
        ]
    )
    for r in runs:
        exp = r.experiment
        writer.writerow(
            [
                r.run_id,
                r.experiment_id or "",
                exp.name if exp else "",
                exp.workload_pattern if exp else "",
                exp.workload_size if exp else r.total_tasks,
                exp.random_seed if exp and exp.random_seed is not None else "",
                r.algorithm_name,
                r.execution_model,
                r.total_tasks,
                r.scheduled_tasks,
                r.rejected_tasks,
                r.deadline_violations,
                r.cpu_utilization,
                r.ram_utilization,
                r.total_cost,
                r.makespan,
                r.algorithm_runtime_ms,
                r.created_at.isoformat() if r.created_at else "",
            ]
        )
    return buf.getvalue()
