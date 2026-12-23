"""Theoretical time/space complexity profiles and case descriptions."""

from __future__ import annotations

from typing import Any

ALGORITHM_COMPLEXITY_PROFILES: dict[str, dict[str, Any]] = {
    "EDF": {
        "display_name": "Earliest Deadline First (EDF)",
        "category": "Greedy Scheduling",
        "best_case_time": "O(n log n + nm)",
        "expected_case_time": "O(n log n + nm)",
        "worst_case_time": "O(n log n + nm)",
        "space_complexity": "O(n + m)",
        "optimality_note": (
            "Optimal for minimizing maximum lateness on a single machine, "
            "but does not guarantee global optimality across heterogeneous multi-resource VMs."
        ),
    },
    "SJF": {
        "display_name": "Shortest Job First (SJF)",
        "category": "Greedy Scheduling",
        "best_case_time": "O(n log n + nm)",
        "expected_case_time": "O(n log n + nm)",
        "worst_case_time": "O(n log n + nm)",
        "space_complexity": "O(n + m)",
        "optimality_note": (
            "Minimizes average waiting time on a single uniform queue; "
            "may cause starvation or deadline misses for long tasks under heavy load."
        ),
    },
    "Priority": {
        "display_name": "Highest Priority First",
        "category": "Greedy Scheduling",
        "best_case_time": "O(n log n + nm)",
        "expected_case_time": "O(n log n + nm)",
        "worst_case_time": "O(n log n + nm)",
        "space_complexity": "O(n + m)",
        "optimality_note": (
            "Maximizes early service for high-priority jobs; low-priority jobs may "
            "experience higher waiting time and deadline violations."
        ),
    },
    "DP_Knapsack": {
        "display_name": "Multi-Resource 0/1 Knapsack (DP)",
        "category": "Dynamic Programming Optimization",
        "best_case_time": "O(n * C * R)",
        "expected_case_time": "O(n * C * R)",
        "worst_case_time": "O(n * C * R)",
        "space_complexity": "O(n * C * R) standard / O(C * R) optimized",
        "optimality_note": (
            "Finds exact optimal profit subset within aggregate (C, R) capacity; "
            "paired with VM assignment for multi-VM execution."
        ),
    },
    "DAG_Critical_Path": {
        "display_name": "DAG Topological Sort & Critical Path",
        "category": "Graph-Based Scheduling",
        "best_case_time": "O(V + E)",
        "expected_case_time": "O(V + E)",
        "worst_case_time": "O(V + E)",
        "space_complexity": "O(V + E)",
        "optimality_note": (
            "Exact dependency ordering and minimum makespan bound when task precedence constraints form a DAG."
        ),
    },
}


SCENARIO_DESCRIPTIONS: dict[str, dict[str, str]] = {
    "best_case": {
        "title": "Best Case — Uniform & Low-Contention Workload",
        "characteristics": (
            "Uniform CPU/RAM requirements fit comfortably inside available VMs, "
            "relaxed deadlines prevent contention, and small aggregate capacities keep DP state space compact."
        ),
        "prediction": (
            "100% completion rate, zero or near-zero deadline violations, minimal waiting time, "
            "and fast execution for both Greedy O(n log n + nm) and DP O(n*C*R)."
        ),
    },
    "expected_case": {
        "title": "Expected Case — Heterogeneous Mixed Workload",
        "characteristics": (
            "Varied CPU/RAM demands, staggered arrival times, mixed priorities, and realistic deadlines."
        ),
        "prediction": (
            "EDF minimizes deadline violations, SJF lowers average waiting time, Priority protects high-priority jobs, "
            "and DP maximizes profit within aggregate cluster capacity."
        ),
    },
    "worst_case": {
        "title": "Worst Case — High Contention, Tight Deadlines & Incompatible Demands",
        "characteristics": (
            "Oversized tasks exceeding individual VM limits, tight deadlines, heavy resource contention, "
            "and large capacity states."
        ),
        "prediction": (
            "Increased task rejections and deadline misses across Greedy policies; "
            "DP runtime scales noticeably with n * C * R while Greedy remains near-linear in n."
        ),
    },
}


def get_complexity_profile(algorithm_name: str) -> dict[str, Any]:
    """Return complexity metadata for a given algorithm key."""
    return ALGORITHM_COMPLEXITY_PROFILES.get(
        algorithm_name,
        {
            "display_name": algorithm_name,
            "category": "Scheduling Algorithm",
            "best_case_time": "N/A",
            "expected_case_time": "N/A",
            "worst_case_time": "N/A",
            "space_complexity": "N/A",
            "optimality_note": "",
        },
    )
