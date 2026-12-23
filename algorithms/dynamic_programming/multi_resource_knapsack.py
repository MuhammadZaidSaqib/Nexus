"""Multi-Resource 0/1 Knapsack Dynamic Programming engine (CPU + RAM)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Iterable
from algorithms.greedy.allocator import (
    AllocationDecision,
    GreedyScheduleResult,
    TaskSpec,
    allocate_ordered_tasks,
    clone_vms,
)

# Guardrail against multi-million cell 3D table allocations on huge synthetic capacities
MAX_3D_DP_STATES = 5_000_000


@dataclass
class KnapsackResult:
    """Output of the Multi-Resource 0/1 Knapsack DP solver."""

    selected_task_ids: list[int]
    unselected_task_ids: list[int]
    total_cpu: int
    total_ram: int
    total_profit: int
    remaining_cpu: int
    remaining_ram: int
    cpu_capacity: int
    ram_capacity: int
    execution_time_ms: float
    state_count: int
    space_mode: str = "3d_table"
    dp_snapshot: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "selected_task_ids": self.selected_task_ids,
            "unselected_task_ids": self.unselected_task_ids,
            "total_cpu": self.total_cpu,
            "total_ram": self.total_ram,
            "total_profit": self.total_profit,
            "remaining_cpu": self.remaining_cpu,
            "remaining_ram": self.remaining_ram,
            "cpu_capacity": self.cpu_capacity,
            "ram_capacity": self.ram_capacity,
            "execution_time_ms": self.execution_time_ms,
            "state_count": self.state_count,
            "space_mode": self.space_mode,
            "dp_snapshot": self.dp_snapshot,
        }


def solve_multi_resource_knapsack(
    tasks: Iterable[Any],
    cpu_capacity: int,
    ram_capacity: int,
    include_snapshot: bool = False,
) -> KnapsackResult:
    """Solve 2D-constraint 0/1 Knapsack using exact 3D DP[i][c][r] + backtracking.

    State:
        dp[i][c][r] = maximum profit from first i tasks with CPU <= c and RAM <= r.
    Time Complexity:  O(n * C * R)
    Space Complexity: O(n * C * R)
    """
    if cpu_capacity < 0 or ram_capacity < 0:
        raise ValueError("CPU and RAM capacities must be non-negative.")

    specs = [TaskSpec.from_any(t) for t in tasks]
    n = len(specs)
    state_count = (n + 1) * (cpu_capacity + 1) * (ram_capacity + 1)
    if state_count > MAX_3D_DP_STATES:
        raise ValueError(
            f"3D DP state space ({state_count:,} states) exceeds safety limit "
            f"({MAX_3D_DP_STATES:,}). Use space-optimized DP or reduce capacity."
        )

    t_start = time.perf_counter()

    # Initialize DP[0..n][0..C][0..R] = 0
    dp: list[list[list[int]]] = [
        [[0] * (ram_capacity + 1) for _ in range(cpu_capacity + 1)]
        for _ in range(n + 1)
    ]

    snapshot: list[dict[str, Any]] = []

    for i in range(1, n + 1):
        task = specs[i - 1]
        t_cpu = task.cpu_required
        t_ram = task.ram_required
        t_val = task.profit
        prev_layer = dp[i - 1]
        curr_layer = dp[i]

        for c in range(cpu_capacity + 1):
            prev_row = prev_layer[c]
            curr_row = curr_layer[c]
            if t_cpu > c:
                curr_row[:] = prev_row[:]
                continue
            prev_cpu_row = prev_layer[c - t_cpu]
            for r in range(ram_capacity + 1):
                best = prev_row[r]
                if t_ram <= r:
                    candidate = t_val + prev_cpu_row[r - t_ram]
                    if candidate > best:
                        best = candidate
                curr_row[r] = best

        if include_snapshot:
            snapshot.append(
                {
                    "step": i,
                    "task_id": task.task_id,
                    "task_name": task.name,
                    "cpu_required": t_cpu,
                    "ram_required": t_ram,
                    "profit": t_val,
                    "best_profit_so_far": curr_layer[cpu_capacity][ram_capacity],
                }
            )

    # Backtrack to reconstruct selected task IDs
    selected_specs: list[TaskSpec] = []
    c_rem = cpu_capacity
    r_rem = ram_capacity
    for i in range(n, 0, -1):
        if dp[i][c_rem][r_rem] != dp[i - 1][c_rem][r_rem]:
            chosen = specs[i - 1]
            selected_specs.append(chosen)
            c_rem -= chosen.cpu_required
            r_rem -= chosen.ram_required

    selected_specs.reverse()
    selected_ids = [t.task_id for t in selected_specs]
    selected_id_set = set(selected_ids)
    unselected_ids = [t.task_id for t in specs if t.task_id not in selected_id_set]

    total_cpu = sum(t.cpu_required for t in selected_specs)
    total_ram = sum(t.ram_required for t in selected_specs)
    total_profit = dp[n][cpu_capacity][ram_capacity]
    elapsed_ms = (time.perf_counter() - t_start) * 1000.0

    return KnapsackResult(
        selected_task_ids=selected_ids,
        unselected_task_ids=unselected_ids,
        total_cpu=total_cpu,
        total_ram=total_ram,
        total_profit=total_profit,
        remaining_cpu=cpu_capacity - total_cpu,
        remaining_ram=ram_capacity - total_ram,
        cpu_capacity=cpu_capacity,
        ram_capacity=ram_capacity,
        execution_time_ms=round(elapsed_ms, 4),
        state_count=state_count,
        space_mode="3d_table",
        dp_snapshot=snapshot,
    )


def solve_multi_resource_knapsack_optimized(
    tasks: Iterable[Any],
    cpu_capacity: int,
    ram_capacity: int,
) -> KnapsackResult:
    """Memory-optimized O(C * R) DP table with bitmask selection tracking.

    Trades an integer bitmask per (c, r) state for eliminating the O(n) table
    dimension, reducing DP table storage from O(n * C * R) to O(C * R).
    """
    if cpu_capacity < 0 or ram_capacity < 0:
        raise ValueError("CPU and RAM capacities must be non-negative.")

    specs = [TaskSpec.from_any(t) for t in tasks]
    n = len(specs)
    t_start = time.perf_counter()

    dp = [[0] * (ram_capacity + 1) for _ in range(cpu_capacity + 1)]
    choice_mask = [[0] * (ram_capacity + 1) for _ in range(cpu_capacity + 1)]

    for idx, task in enumerate(specs):
        t_cpu = task.cpu_required
        t_ram = task.ram_required
        t_val = task.profit
        if t_cpu > cpu_capacity or t_ram > ram_capacity:
            continue
        bit = 1 << idx
        for c in range(cpu_capacity, t_cpu - 1, -1):
            for r in range(ram_capacity, t_ram - 1, -1):
                candidate = dp[c - t_cpu][r - t_ram] + t_val
                if candidate > dp[c][r]:
                    dp[c][r] = candidate
                    choice_mask[c][r] = choice_mask[c - t_cpu][r - t_ram] | bit

    best_mask = choice_mask[cpu_capacity][ram_capacity]
    selected_specs = [specs[idx] for idx in range(n) if (best_mask >> idx) & 1]
    selected_ids = [t.task_id for t in selected_specs]
    selected_set = set(selected_ids)
    unselected_ids = [t.task_id for t in specs if t.task_id not in selected_set]

    total_cpu = sum(t.cpu_required for t in selected_specs)
    total_ram = sum(t.ram_required for t in selected_specs)
    elapsed_ms = (time.perf_counter() - t_start) * 1000.0

    return KnapsackResult(
        selected_task_ids=selected_ids,
        unselected_task_ids=unselected_ids,
        total_cpu=total_cpu,
        total_ram=total_ram,
        total_profit=dp[cpu_capacity][ram_capacity],
        remaining_cpu=cpu_capacity - total_cpu,
        remaining_ram=ram_capacity - total_ram,
        cpu_capacity=cpu_capacity,
        ram_capacity=ram_capacity,
        execution_time_ms=round(elapsed_ms, 4),
        state_count=(cpu_capacity + 1) * (ram_capacity + 1),
        space_mode="2d_space_optimized",
    )


def dp_select_and_schedule(
    tasks: Iterable[Any],
    vms: Iterable[Any],
    cpu_capacity: int | None = None,
    ram_capacity: int | None = None,
    vm_strategy: str = "min_completion_time",
    execution_model: str = "concurrent",
    space_optimized: bool = False,
) -> tuple[KnapsackResult, GreedyScheduleResult]:
    """Two-stage workflow: DP optimal subset selection + documented VM assignment.

    Section 9.7 Design Constraint:
    Aggregate knapsack optimizes subset value for total cluster (C, R) capacity;
    it does not solve multi-VM bin-packing directly. Selected tasks are forwarded
    to the documented VM allocator stage, while unselected tasks are recorded
    as rejected by the knapsack capacity bound.
    """
    specs = [TaskSpec.from_any(t) for t in tasks]
    sim_vms = clone_vms(vms)
    online_vms = [vm for vm in sim_vms if vm.status != "offline"]

    agg_cpu = (
        cpu_capacity
        if cpu_capacity is not None
        else sum(vm.total_cpu for vm in online_vms)
    )
    agg_ram = (
        ram_capacity
        if ram_capacity is not None
        else sum(vm.total_ram for vm in online_vms)
    )

    if space_optimized:
        knapsack_result = solve_multi_resource_knapsack_optimized(
            tasks=specs, cpu_capacity=agg_cpu, ram_capacity=agg_ram
        )
    else:
        knapsack_result = solve_multi_resource_knapsack(
            tasks=specs,
            cpu_capacity=agg_cpu,
            ram_capacity=agg_ram,
            include_snapshot=True,
        )

    selected_set = set(knapsack_result.selected_task_ids)
    selected_tasks = sorted(
        [t for t in specs if t.task_id in selected_set],
        key=lambda t: (-t.profit, t.deadline, t.task_id),
    )
    unselected_tasks = [t for t in specs if t.task_id not in selected_set]

    schedule_result = allocate_ordered_tasks(
        ordered_tasks=selected_tasks,
        vms_input=sim_vms,
        algorithm_name="DP_Knapsack",
        vm_strategy=vm_strategy,
        execution_model=execution_model,
        pre_elapsed_ms=knapsack_result.execution_time_ms,
    )

    # Record unselected tasks explicitly as rejected by DP optimization stage
    for task in unselected_tasks:
        schedule_result.decisions.append(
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
                rejection_reason="Not selected in optimal DP knapsack subset.",
            )
        )

    return knapsack_result, schedule_result
