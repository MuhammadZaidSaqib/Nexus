"""Shared VM selection and deterministic allocation engine for Greedy strategies."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Iterable
from simulator.vm_manager import SimulatedVM

VALID_VM_STRATEGIES = {
    "min_completion_time",
    "best_fit",
    "min_cost",
    "first_fit",
}


@dataclass(frozen=True)
class TaskSpec:
    """Algorithm-facing immutable representation of a task."""

    task_id: int
    name: str
    cpu_required: int
    ram_required: int
    execution_time: int
    deadline: int
    priority: int = 1
    profit: int = 0
    arrival_time: int = 0

    @classmethod
    def from_any(cls, obj: Any) -> "TaskSpec":
        """Create TaskSpec from a dict, ORM model, or dataclass."""
        if isinstance(obj, cls):
            return obj
        if isinstance(obj, dict):
            return cls(
                task_id=int(obj["task_id"]),
                name=str(obj.get("name", f"Task-{obj['task_id']}")),
                cpu_required=int(obj["cpu_required"]),
                ram_required=int(obj["ram_required"]),
                execution_time=int(obj["execution_time"]),
                deadline=int(obj["deadline"]),
                priority=int(obj.get("priority", 1)),
                profit=int(obj.get("profit", 0)),
                arrival_time=int(obj.get("arrival_time", 0)),
            )
        return cls(
            task_id=int(obj.task_id),
            name=str(obj.name),
            cpu_required=int(obj.cpu_required),
            ram_required=int(obj.ram_required),
            execution_time=int(obj.execution_time),
            deadline=int(obj.deadline),
            priority=int(getattr(obj, "priority", 1)),
            profit=int(getattr(obj, "profit", 0)),
            arrival_time=int(getattr(obj, "arrival_time", 0)),
        )


@dataclass
class AllocationDecision:
    """Allocation outcome for a single task."""

    task_id: int
    task_name: str
    allocated_vm_id: int | None
    allocated_vm_name: str | None
    start_time: float | None
    finish_time: float | None
    waiting_time: float | None
    duration: float | None
    completion_status: str
    deadline_met: bool | None
    execution_cost: float
    cpu_required: int
    ram_required: int
    deadline: int
    priority: int
    rejection_reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "task_name": self.task_name,
            "allocated_vm_id": self.allocated_vm_id,
            "allocated_vm_name": self.allocated_vm_name,
            "start_time": self.start_time,
            "finish_time": self.finish_time,
            "waiting_time": self.waiting_time,
            "duration": self.duration,
            "completion_status": self.completion_status,
            "deadline_met": self.deadline_met,
            "execution_cost": self.execution_cost,
            "cpu_required": self.cpu_required,
            "ram_required": self.ram_required,
            "deadline": self.deadline,
            "priority": self.priority,
            "rejection_reason": self.rejection_reason,
        }


@dataclass
class GreedyScheduleResult:
    """Aggregate result returned by Greedy scheduling algorithms."""

    algorithm_name: str
    vm_strategy: str
    execution_model: str
    decisions: list[AllocationDecision]
    runtime_ms: float
    vms: list[SimulatedVM] = field(default_factory=list)


def clone_vms(vms: Iterable[Any]) -> list[SimulatedVM]:
    """Build fresh SimulatedVM instances from dicts, ORM models, or SimulatedVMs."""
    cloned: list[SimulatedVM] = []
    for vm in vms:
        if isinstance(vm, SimulatedVM):
            cloned.append(
                SimulatedVM(
                    vm_id=vm.vm_id,
                    name=vm.name,
                    total_cpu=vm.total_cpu,
                    total_ram=vm.total_ram,
                    processing_speed=vm.processing_speed,
                    cost_per_unit=vm.cost_per_unit,
                    status=vm.status,
                )
            )
        elif isinstance(vm, dict):
            cloned.append(
                SimulatedVM(
                    vm_id=int(vm["vm_id"]),
                    name=str(vm["name"]),
                    total_cpu=int(vm["total_cpu"]),
                    total_ram=int(vm["total_ram"]),
                    processing_speed=float(vm.get("processing_speed", 1.0)),
                    cost_per_unit=float(vm.get("cost_per_unit", 1.0)),
                    status=str(vm.get("status", "available")),
                )
            )
        else:
            cloned.append(
                SimulatedVM(
                    vm_id=int(vm.vm_id),
                    name=str(vm.name),
                    total_cpu=int(vm.total_cpu),
                    total_ram=int(vm.total_ram),
                    processing_speed=float(vm.processing_speed),
                    cost_per_unit=float(vm.cost_per_unit),
                    status=str(vm.status),
                )
            )
    return cloned


def select_vm_for_task(
    task: TaskSpec,
    vms: list[SimulatedVM],
    strategy: str = "min_completion_time",
    execution_model: str = "sequential",
) -> tuple[SimulatedVM, float, float, float] | None:
    """Evaluate all compatible VMs and return (vm, start_time, finish_time, cost).

    Task ordering is strictly separated from VM selection so any ordering
    policy (EDF, SJF, Priority) can compose with any VM selection rule.
    """
    if strategy not in VALID_VM_STRATEGIES:
        raise ValueError(
            f"Unsupported VM strategy '{strategy}'. Choose from {sorted(VALID_VM_STRATEGIES)}."
        )

    best_score: tuple[float, ...] | None = None
    best_choice: tuple[SimulatedVM, float, float, float] | None = None

    for vm in vms:
        start_time = vm.find_earliest_start(
            cpu_required=task.cpu_required,
            ram_required=task.ram_required,
            arrival_time=task.arrival_time,
            duration=vm.estimate_duration(task.execution_time),
            execution_model=execution_model,
        )
        if start_time is None:
            continue

        duration = vm.estimate_duration(task.execution_time)
        finish_time = round(start_time + duration, 4)
        cost = round(duration * vm.cost_per_unit, 4)
        wastage = float((vm.total_cpu - task.cpu_required) + (vm.total_ram - task.ram_required))

        if strategy == "min_completion_time":
            score = (finish_time, cost, wastage, float(vm.vm_id))
        elif strategy == "best_fit":
            score = (wastage, finish_time, cost, float(vm.vm_id))
        elif strategy == "min_cost":
            score = (cost, finish_time, wastage, float(vm.vm_id))
        else:  # first_fit
            score = (start_time, float(vm.vm_id))

        if best_score is None or score < best_score:
            best_score = score
            best_choice = (vm, start_time, finish_time, cost)

    return best_choice


def allocate_ordered_tasks(
    ordered_tasks: list[TaskSpec],
    vms_input: Iterable[Any],
    algorithm_name: str,
    vm_strategy: str = "min_completion_time",
    execution_model: str = "sequential",
    pre_elapsed_ms: float = 0.0,
) -> GreedyScheduleResult:
    """Assign an ordered list of tasks onto simulated VMs."""
    sim_vms = clone_vms(vms_input)
    decisions: list[AllocationDecision] = []

    t_start = time.perf_counter()
    for task in ordered_tasks:
        choice = select_vm_for_task(
            task=task,
            vms=sim_vms,
            strategy=vm_strategy,
            execution_model=execution_model,
        )
        if choice is None:
            decisions.append(
                AllocationDecision(
                    task_id=task.task_id,
                    task_name=task.name,
                    allocated_vm_id=None,
                    allocated_vm_name=None,
                    start_time=None,
                    finish_time=None,
                    waiting_time=None,
                    duration=None,
                    completion_status="rejected",
                    deadline_met=False,
                    execution_cost=0.0,
                    cpu_required=task.cpu_required,
                    ram_required=task.ram_required,
                    deadline=task.deadline,
                    priority=task.priority,
                    rejection_reason="No available VM meets CPU and RAM requirements.",
                )
            )
            continue

        vm, start_time, finish_time, cost = choice
        vm.reserve(
            task_id=task.task_id,
            cpu_required=task.cpu_required,
            ram_required=task.ram_required,
            start_time=start_time,
            finish_time=finish_time,
            execution_model=execution_model,
        )
        duration = round(finish_time - start_time, 4)
        waiting_time = round(max(0.0, start_time - task.arrival_time), 4)
        deadline_met = finish_time <= float(task.deadline)

        decisions.append(
            AllocationDecision(
                task_id=task.task_id,
                task_name=task.name,
                allocated_vm_id=vm.vm_id,
                allocated_vm_name=vm.name,
                start_time=start_time,
                finish_time=finish_time,
                waiting_time=waiting_time,
                duration=duration,
                completion_status="completed",
                deadline_met=deadline_met,
                execution_cost=cost,
                cpu_required=task.cpu_required,
                ram_required=task.ram_required,
                deadline=task.deadline,
                priority=task.priority,
                rejection_reason=None,
            )
        )

    elapsed_ms = ((time.perf_counter() - t_start) * 1000.0) + pre_elapsed_ms
    return GreedyScheduleResult(
        algorithm_name=algorithm_name,
        vm_strategy=vm_strategy,
        execution_model=execution_model,
        decisions=decisions,
        runtime_ms=round(elapsed_ms, 4),
        vms=sim_vms,
    )
