"""Educational DP state inspection helper for Multi-Resource 0/1 Knapsack."""

from __future__ import annotations

from typing import Any, Iterable
from algorithms.dynamic_programming.multi_resource_knapsack import (
    solve_multi_resource_knapsack,
)


def build_dp_trace(
    tasks: Iterable[Any],
    cpu_capacity: int,
    ram_capacity: int,
) -> dict[str, Any]:
    """Run 3D DP with per-task snapshots and return structured visualization data."""
    result = solve_multi_resource_knapsack(
        tasks=tasks,
        cpu_capacity=cpu_capacity,
        ram_capacity=ram_capacity,
        include_snapshot=True,
    )
    return {
        "summary": result.to_dict(),
        "complexity": {
            "time": "O(n * C * R)",
            "space_standard": "O(n * C * R)",
            "space_optimized": "O(C * R)",
            "state_count": result.state_count,
        },
        "steps": result.dp_snapshot,
    }
