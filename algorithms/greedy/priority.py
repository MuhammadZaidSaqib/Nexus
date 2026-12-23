"""Highest Priority First Greedy Scheduling Strategy."""

from __future__ import annotations

import time
from typing import Any, Iterable
from algorithms.greedy.allocator import (
    GreedyScheduleResult,
    TaskSpec,
    allocate_ordered_tasks,
)


def order_tasks_priority(tasks: Iterable[Any]) -> list[TaskSpec]:
    """Sort tasks by descending priority with deterministic tie-breakers.

    Tie-breaking order: higher priority -> earlier deadline -> earlier arrival
    -> shorter execution time -> lower task_id.
    """
    specs = [TaskSpec.from_any(t) for t in tasks]
    return sorted(
        specs,
        key=lambda t: (-t.priority, t.deadline, t.arrival_time, t.execution_time, t.task_id),
    )


def schedule_priority(
    tasks: Iterable[Any],
    vms: Iterable[Any],
    vm_strategy: str = "min_completion_time",
    execution_model: str = "sequential",
) -> GreedyScheduleResult:
    """Run Highest Priority First scheduling across the given VMs."""
    t_sort_start = time.perf_counter()
    ordered = order_tasks_priority(tasks)
    sort_ms = (time.perf_counter() - t_sort_start) * 1000.0

    return allocate_ordered_tasks(
        ordered_tasks=ordered,
        vms_input=vms,
        algorithm_name="Priority",
        vm_strategy=vm_strategy,
        execution_model=execution_model,
        pre_elapsed_ms=sort_ms,
    )
