"""Scheduling persistence service bridging simulation engine and SQLite."""

from __future__ import annotations

from typing import Any
from app.models import SchedulingResult, SchedulingRun, Task, VirtualMachine, db
from benchmarks.complexity import get_complexity_profile
from simulator.execution_simulator import SimulationReport, run_execution_simulation


def _persist_simulation_report(
    report: SimulationReport,
    experiment_id: int | None = None,
    update_task_statuses: bool = True,
    task_map: dict[int, Task] | None = None,
) -> SchedulingRun:
    """Persist a SimulationReport into scheduling_runs and scheduling_results."""
    metrics = report.metrics
    run = SchedulingRun(
        algorithm_name=report.algorithm_name,
        execution_model=report.execution_model,
        total_tasks=metrics["total_tasks"],
        scheduled_tasks=metrics["scheduled_tasks"],
        rejected_tasks=metrics["rejected_tasks"],
        deadline_violations=metrics["deadline_violations"],
        cpu_utilization=metrics["cpu_utilization"],
        ram_utilization=metrics["ram_utilization"],
        total_cost=metrics["total_cost"],
        makespan=metrics["makespan"],
        algorithm_runtime_ms=metrics["algorithm_runtime_ms"],
        is_sample=False,
        experiment_id=experiment_id,
    )
    db.session.add(run)
    db.session.flush()

    vm_lookup = {vm.vm_id: vm for vm in VirtualMachine.query.all()}

    for d in report.decisions:
        if task_map is not None and d.task_id in task_map:
            if update_task_statuses:
                task_map[d.task_id].status = d.completion_status
        elif update_task_statuses:
            db_task = db.session.get(Task, d.task_id)
            if db_task is not None:
                db_task.status = d.completion_status

        vm_obj = vm_lookup.get(d.allocated_vm_id) if d.allocated_vm_id else None
        cpu_pct = (
            round((d.cpu_required / vm_obj.total_cpu) * 100.0, 2)
            if vm_obj and vm_obj.total_cpu > 0
            else 0.0
        )
        ram_pct = (
            round((d.ram_required / vm_obj.total_ram) * 100.0, 2)
            if vm_obj and vm_obj.total_ram > 0
            else 0.0
        )

        # Only attach FK if task_id exists in DB tasks table
        db_task_exists = (
            (task_map is not None and d.task_id in task_map)
            or db.session.get(Task, d.task_id) is not None
        )
        if db_task_exists:
            result_row = SchedulingResult(
                run_id=run.run_id,
                algorithm_name=report.algorithm_name,
                task_id=d.task_id,
                allocated_vm_id=d.allocated_vm_id if vm_obj else None,
                start_time=d.start_time,
                finish_time=d.finish_time,
                completion_status=d.completion_status,
                deadline_met=d.deadline_met,
                cpu_utilization=cpu_pct,
                ram_utilization=ram_pct,
                execution_cost=d.execution_cost,
            )
            db.session.add(result_row)

    db.session.commit()
    return run


def execute_greedy_run(
    algorithm: str = "edf",
    vm_strategy: str = "min_completion_time",
    execution_model: str = "sequential",
    task_ids: list[int] | None = None,
) -> dict[str, Any]:
    """Run a Greedy scheduling strategy over database tasks and VMs."""
    algo_key = algorithm.strip().lower()
    if algo_key not in {"edf", "sjf", "priority"}:
        raise ValueError("Greedy algorithm must be one of: 'edf', 'sjf', 'priority'.")

    tasks = (
        Task.query.filter(Task.task_id.in_(task_ids)).order_by(Task.task_id.asc()).all()
        if task_ids
        else Task.query.order_by(Task.task_id.asc()).all()
    )
    if not tasks:
        raise ValueError("No tasks found in the database. Create or generate tasks first.")

    vms = VirtualMachine.query.order_by(VirtualMachine.vm_id.asc()).all()
    if not vms:
        raise ValueError("No virtual machines found. Add or seed VMs first.")

    report = run_execution_simulation(
        tasks=tasks,
        vms=vms,
        algorithm=algo_key,
        vm_strategy=vm_strategy,
        execution_model=execution_model,
    )
    task_map = {t.task_id: t for t in tasks}
    run = _persist_simulation_report(report, update_task_statuses=True, task_map=task_map)

    payload = report.to_dict()
    payload["run_id"] = run.run_id
    payload["complexity"] = get_complexity_profile(report.algorithm_name)
    return payload


def execute_dp_run(
    cpu_capacity: int | None = None,
    ram_capacity: int | None = None,
    vm_strategy: str = "min_completion_time",
    execution_model: str = "concurrent",
    task_ids: list[int] | None = None,
) -> dict[str, Any]:
    """Run Multi-Resource 0/1 Knapsack DP + VM assignment over database tasks and VMs."""
    tasks = (
        Task.query.filter(Task.task_id.in_(task_ids)).order_by(Task.task_id.asc()).all()
        if task_ids
        else Task.query.order_by(Task.task_id.asc()).all()
    )
    if not tasks:
        raise ValueError("No tasks found in the database. Create or generate tasks first.")

    vms = VirtualMachine.query.order_by(VirtualMachine.vm_id.asc()).all()
    if not vms:
        raise ValueError("No virtual machines found. Add or seed VMs first.")

    report = run_execution_simulation(
        tasks=tasks,
        vms=vms,
        algorithm="dp",
        vm_strategy=vm_strategy,
        execution_model=execution_model,
        cpu_capacity=cpu_capacity,
        ram_capacity=ram_capacity,
    )
    task_map = {t.task_id: t for t in tasks}
    run = _persist_simulation_report(report, update_task_statuses=True, task_map=task_map)

    payload = report.to_dict()
    payload["run_id"] = run.run_id
    payload["complexity"] = get_complexity_profile(report.algorithm_name)
    return payload


def list_scheduling_runs(limit: int = 25) -> list[dict[str, Any]]:
    """Return recent scheduling runs with summary metrics."""
    runs = (
        SchedulingRun.query.order_by(SchedulingRun.run_id.desc())
        .limit(limit)
        .all()
    )
    return [r.to_dict() for r in runs]


def get_scheduling_run_detail(run_id: int) -> dict[str, Any] | None:
    """Return a scheduling run along with its per-task allocation results."""
    run = db.session.get(SchedulingRun, run_id)
    if run is None:
        return None
    data = run.to_dict()
    data["complexity"] = get_complexity_profile(run.algorithm_name)
    data["results"] = [
        {
            **res.to_dict(),
            "task_name": res.task.name if res.task else f"Task-{res.task_id}",
            "vm_name": res.virtual_machine.name if res.virtual_machine else None,
        }
        for res in run.results
    ]
    return data
