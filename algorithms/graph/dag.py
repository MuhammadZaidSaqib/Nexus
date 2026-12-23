"""Directed Acyclic Graph (DAG) representation for task dependencies."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable


@dataclass
class DAGNode:
    """Represents a task vertex inside a dependency DAG."""

    node_id: str
    duration: float = 1.0
    label: str | None = None


@dataclass
class TaskDAG:
    """Adjacency-list Directed Acyclic Graph for task dependencies.

    An edge u -> v indicates task u must complete before task v can start.
    """

    nodes: dict[str, DAGNode] = field(default_factory=dict)
    adjacency: dict[str, list[str]] = field(default_factory=dict)
    reverse_adjacency: dict[str, list[str]] = field(default_factory=dict)

    def add_node(self, node_id: str, duration: float = 1.0, label: str | None = None) -> None:
        if duration < 0:
            raise ValueError("Task duration in DAG cannot be negative.")
        if node_id not in self.nodes:
            self.nodes[node_id] = DAGNode(
                node_id=node_id,
                duration=float(duration),
                label=label or node_id,
            )
            self.adjacency[node_id] = []
            self.reverse_adjacency[node_id] = []
        else:
            self.nodes[node_id].duration = float(duration)
            if label is not None:
                self.nodes[node_id].label = label

    def add_dependency(self, prerequisite: str, dependent: str) -> None:
        """Add directed edge prerequisite -> dependent."""
        if prerequisite not in self.nodes:
            self.add_node(prerequisite)
        if dependent not in self.nodes:
            self.add_node(dependent)
        if dependent not in self.adjacency[prerequisite]:
            self.adjacency[prerequisite].append(dependent)
            self.reverse_adjacency[dependent].append(prerequisite)

    @classmethod
    def from_edges(
        cls,
        nodes: Iterable[tuple[str, float]] | Iterable[str],
        edges: Iterable[tuple[str, str]],
    ) -> "TaskDAG":
        """Build a TaskDAG from node definitions and (prerequisite, dependent) pairs."""
        dag = cls()
        for item in nodes:
            if isinstance(item, tuple):
                dag.add_node(str(item[0]), duration=float(item[1]))
            else:
                dag.add_node(str(item))
        for u, v in edges:
            dag.add_dependency(str(u), str(v))
        return dag

    def in_degrees(self) -> dict[str, int]:
        """Compute in-degree for every vertex in O(V + E)."""
        degrees = {node_id: 0 for node_id in self.nodes}
        for u, neighbors in self.adjacency.items():
            for v in neighbors:
                degrees[v] += 1
        return degrees
