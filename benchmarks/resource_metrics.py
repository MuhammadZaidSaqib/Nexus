"""Consistent simulation and benchmarking resource metrics (Section 12.1)."""

from __future__ import annotations

from typing import Any, Iterable
from algorithms.greedy.allocator import AllocationDecision
from simulator.vm_manager import SimulatedVM


def compute_simulation_metrics(
    decisions: Iterable[AllocationDecision],
    vms: Iterable[SimulatedVM],
    runtime_ms: float,
) -> dict[str, Any]:
    """Compute standardized metrics from allocation decisions and VM capacities.

    Definitions & Units:
    - Makespan (time units): max finish_time among completed tasks.
    - CPU Utilization (%): (sum(task_cpu * task_duration) / (total_online_cpu * makespan)) * 100
    - RAM Utilization (%): (sum(task_ram * task_duration) / (total_online_ram * makespan)) * 100
    - Throughput (tasks/time unit): completed_tasks / makespan
    - Total Cost (cost units): sum(task_duration * vm.cost_per_unit)
    """
    decision_list = list(decisions)
    vm_list = list(vms)
    online_vms = [vm for vm in vm_list if vm.status != "offline"]

    total_tasks = len(decision_list)
    completed = [d for d in decision_list if d.completion_status == "completed"]
    rejected = [d for d in decision_list if d.completion_status != "completed"]

    scheduled_tasks = len(completed)
    rejected_tasks = len(rejected)
    deadline_violations = sum(1 for d in completed if d.deadline_met is False)

    makespan = max((d.finish_time or 0.0 for d in completed), default=0.0)
    total_cost = round(sum(d.execution_cost for d in completed), 4)
    avg_waiting = (
        round(sum(d.waiting_time or 0.0 for d in completed) / scheduled_tasks, 4)
        if scheduled_tasks > 0
        else 0.0
    )

    total_cluster_cpu = sum(vm.total_cpu for vm in online_vms)
    total_cluster_ram = sum(vm.total_ram for vm in online_vms)

    cpu_work = sum(d.cpu_required * (d.duration or 0.0) for d in completed)
    ram_work = sum(d.ram_required * (d.duration or 0.0) for d in completed)

    if makespan > 0 and total_cluster_cpu > 0:
        cpu_utilization = min(100.0, round((cpu_work / (total_cluster_cpu * makespan)) * 100.0, 2))
    else:
        cpu_utilization = 0.0

    if makespan > 0 and total_cluster_ram > 0:
        ram_utilization = min(100.0, round((ram_work / (total_cluster_ram * makespan)) * 100.0, 2))
    else:
        ram_utilization = 0.0

    throughput = round(scheduled_tasks / makespan, 4) if makespan > 0 else 0.0
    completion_rate = round((scheduled_tasks / total_tasks) * 100.0, 2) if total_tasks > 0 else 0.0

    return {
        "total_tasks": total_tasks,
        "scheduled_tasks": scheduled_tasks,
        "rejected_tasks": rejected_tasks,
        "deadline_violations": deadline_violations,
        "cpu_utilization": cpu_utilization,
        "ram_utilization": ram_utilization,
        "total_cost": total_cost,
        "makespan": round(makespan, 4),
        "throughput": throughput,
        "avg_waiting_time": avg_waiting,
        "completion_rate": completion_rate,
        "algorithm_runtime_ms": round(runtime_ms, 4),
    }
