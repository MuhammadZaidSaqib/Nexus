"""Critical Path Method (CPM) for weighted DAG scheduling in O(V + E)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from algorithms.graph.dag import TaskDAG
from algorithms.graph.topological_sort import CycleDetectedError, topological_sort


@dataclass
class CriticalPathResult:
    """Complete CPM schedule metrics and critical path sequence."""

    topological_order: list[str]
    critical_path: list[str]
    total_duration: float
    earliest_start: dict[str, float]
    earliest_finish: dict[str, float]
    latest_start: dict[str, float]
    latest_finish: dict[str, float]
    slack: dict[str, float]

    def to_dict(self) -> dict[str, Any]:
        return {
            "topological_order": self.topological_order,
            "critical_path": self.critical_path,
            "total_duration": self.total_duration,
            "earliest_start": self.earliest_start,
            "earliest_finish": self.earliest_finish,
            "latest_start": self.latest_start,
            "latest_finish": self.latest_finish,
            "slack": self.slack,
        }


def compute_critical_path(dag: TaskDAG) -> CriticalPathResult:
    """Compute critical path and task timing bounds in O(V + E) after topo sort."""
    topo = topological_sort(dag)
    if not topo.is_dag:
        raise CycleDetectedError(
            f"Dependency graph contains a cycle: {' -> '.join(topo.cycle_nodes)}"
        )

    order = topo.order
    if not order:
        return CriticalPathResult(
            topological_order=[],
            critical_path=[],
            total_duration=0.0,
            earliest_start={},
            earliest_finish={},
            latest_start={},
            latest_finish={},
            slack={},
        )

    es: dict[str, float] = {n: 0.0 for n in order}
    ef: dict[str, float] = {}
    for u in order:
        preds = dag.reverse_adjacency[u]
        es[u] = max((ef[p] for p in preds), default=0.0)
        ef[u] = round(es[u] + dag.nodes[u].duration, 4)

    total_duration = max(ef.values(), default=0.0)

    lf: dict[str, float] = {}
    ls: dict[str, float] = {}
    for u in reversed(order):
        succs = dag.adjacency[u]
        lf[u] = min((ls[s] for s in succs), default=total_duration)
        ls[u] = round(lf[u] - dag.nodes[u].duration, 4)

    slack: dict[str, float] = {
        u: round(ls[u] - es[u], 4) for u in order
    }

    # Reconstruct a critical path from source critical node to sink critical node
    critical_nodes = {u for u in order if abs(slack[u]) < 1e-6}
    critical_path: list[str] = []
    start_candidates = [
        u for u in order if u in critical_nodes and not dag.reverse_adjacency[u]
    ]
    if start_candidates:
        curr: str | None = start_candidates[0]
        while curr is not None:
            critical_path.append(curr)
            next_nodes = [
                v
                for v in dag.adjacency[curr]
                if v in critical_nodes and abs(ef[curr] - es[v]) < 1e-6
            ]
            curr = next_nodes[0] if next_nodes else None

    return CriticalPathResult(
        topological_order=order,
        critical_path=critical_path,
        total_duration=round(total_duration, 4),
        earliest_start=es,
        earliest_finish=ef,
        latest_start=ls,
        latest_finish=lf,
        slack=slack,
    )
