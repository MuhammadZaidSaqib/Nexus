"""Deterministic execution simulator for Greedy and DP scheduling policies."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable
from algorithms.dynamic_programming.multi_resource_knapsack import (
    KnapsackResult,
    dp_select_and_schedule,
)
from algorithms.greedy.allocator import AllocationDecision, GreedyScheduleResult
from algorithms.greedy.edf import schedule_edf
from algorithms.greedy.priority import schedule_priority
from algorithms.greedy.sjf import schedule_sjf
from benchmarks.resource_metrics import compute_simulation_metrics

GREEDY_STRATEGIES = {
    "edf": schedule_edf,
    "sjf": schedule_sjf,
    "priority": schedule_priority,
}


@dataclass
class SimulationReport:
    """Complete simulation report produced by deterministic clock evaluation."""

    algorithm_name: str
    vm_strategy: str
    execution_model: str
    metrics: dict[str, Any]
    decisions: list[AllocationDecision]
    vm_summaries: list[dict[str, Any]]
    knapsack_summary: dict[str, Any] | None = None
    assumptions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "algorithm_name": self.algorithm_name,
            "vm_strategy": self.vm_strategy,
            "execution_model": self.execution_model,
            "metrics": self.metrics,
            "decisions": [d.to_dict() for d in self.decisions],
            "vm_summaries": self.vm_summaries,
            "knapsack_summary": self.knapsack_summary,
            "assumptions": self.assumptions,
        }


def run_execution_simulation(
    tasks: Iterable[Any],
    vms: Iterable[Any],
    algorithm: str = "edf",
    vm_strategy: str = "min_completion_time",
    execution_model: str = "sequential",
    cpu_capacity: int | None = None,
    ram_capacity: int | None = None,
) -> SimulationReport:
    """Simulate scheduling execution using a deterministic simulation clock."""
    task_list = list(tasks)
    vm_list = list(vms)
    algo_key = algorithm.strip().lower()

    knapsack_result: KnapsackResult | None = None
    if algo_key in GREEDY_STRATEGIES:
        schedule_result: GreedyScheduleResult = GREEDY_STRATEGIES[algo_key](
            tasks=task_list,
            vms=vm_list,
            vm_strategy=vm_strategy,
            execution_model=execution_model,
        )
    elif algo_key in {"dp", "dp_knapsack"}:
        knapsack_result, schedule_result = dp_select_and_schedule(
            tasks=task_list,
            vms=vm_list,
            cpu_capacity=cpu_capacity,
            ram_capacity=ram_capacity,
            vm_strategy=vm_strategy,
            execution_model=execution_model,
        )
    else:
        raise ValueError(
            f"Unsupported algorithm '{algorithm}'. "
            "Supported: 'edf', 'sjf', 'priority', 'dp'."
        )

    metrics = compute_simulation_metrics(
        decisions=schedule_result.decisions,
        vms=schedule_result.vms,
        runtime_ms=schedule_result.runtime_ms,
    )

    vm_summaries: list[dict[str, Any]] = []
    for sim_vm in schedule_result.vms:
        assigned = [
            d for d in schedule_result.decisions if d.allocated_vm_id == sim_vm.vm_id
        ]
        vm_summaries.append(
            {
                "vm_id": sim_vm.vm_id,
                "name": sim_vm.name,
                "total_cpu": sim_vm.total_cpu,
                "total_ram": sim_vm.total_ram,
                "processing_speed": sim_vm.processing_speed,
                "cost_per_unit": sim_vm.cost_per_unit,
                "status": sim_vm.status,
                "tasks_assigned": len(assigned),
                "total_cost": round(sum(d.execution_cost for d in assigned), 4),
                "busy_until": round(
                    max((r.finish_time for r in sim_vm.reservations), default=0.0), 4
                ),
            }
        )

    assumptions = [
        "Deterministic simulation clock (no OS sleep or real task execution).",
        "Task duration on a VM is computed as task.execution_time / vm.processing_speed.",
        f"Execution model: {execution_model} resource reservation.",
        f"VM selection rule: {vm_strategy}.",
    ]
    if knapsack_result is not None:
        assumptions.append(
            "DP Knapsack selects an optimal profit subset for aggregate (CPU, RAM) capacity, "
            "then assigns selected tasks to compatible VMs."
        )

    return SimulationReport(
        algorithm_name=schedule_result.algorithm_name,
        vm_strategy=vm_strategy,
        execution_model=execution_model,
        metrics=metrics,
        decisions=schedule_result.decisions,
        vm_summaries=vm_summaries,
        knapsack_summary=knapsack_result.to_dict() if knapsack_result else None,
        assumptions=assumptions,
    )
