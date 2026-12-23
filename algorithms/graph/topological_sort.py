"""Topological sorting and cycle detection for TaskDAG in O(V + E)."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from algorithms.graph.dag import TaskDAG


class CycleDetectedError(ValueError):
    """Raised when a dependency graph contains at least one cycle."""


@dataclass
class TopologicalResult:
    """Result of cycle detection and topological ordering."""

    is_dag: bool
    order: list[str]
    cycle_nodes: list[str]


def detect_cycle(dag: TaskDAG) -> list[str]:
    """Detect a cycle via 3-color DFS in O(V + E). Returns cycle nodes or []."""
    WHITE, GRAY, BLACK = 0, 1, 2
    color: dict[str, int] = {node_id: WHITE for node_id in dag.nodes}
    parent: dict[str, str | None] = {node_id: None for node_id in dag.nodes}

    def dfs(u: str) -> list[str]:
        color[u] = GRAY
        for v in dag.adjacency[u]:
            if color[v] == GRAY:
                # Reconstruct cycle path v -> ... -> u -> v
                cycle = [v]
                curr: str | None = u
                while curr is not None and curr != v:
                    cycle.append(curr)
                    curr = parent[curr]
                cycle.append(v)
                cycle.reverse()
                return cycle
            if color[v] == WHITE:
                parent[v] = u
                found = dfs(v)
                if found:
                    return found
        color[u] = BLACK
        return []

    for node_id in sorted(dag.nodes):
        if color[node_id] == WHITE:
            found = dfs(node_id)
            if found:
                return found
    return []


def topological_sort(dag: TaskDAG) -> TopologicalResult:
    """Compute topological order via Kahn's algorithm in O(V + E)."""
    in_degree = dag.in_degrees()
    queue: deque[str] = deque(sorted(n for n, deg in in_degree.items() if deg == 0))
    order: list[str] = []

    while queue:
        u = queue.popleft()
        order.append(u)
        for v in sorted(dag.adjacency[u]):
            in_degree[v] -= 1
            if in_degree[v] == 0:
                queue.append(v)

    if len(order) != len(dag.nodes):
        cycle = detect_cycle(dag)
        return TopologicalResult(is_dag=False, order=[], cycle_nodes=cycle)

    return TopologicalResult(is_dag=True, order=order, cycle_nodes=[])
