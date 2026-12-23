"""Unit tests for Graph DAG representation, cycle detection, topo sort, and CPM."""

import pytest
from algorithms.graph.critical_path import compute_critical_path
from algorithms.graph.dag import TaskDAG
from algorithms.graph.topological_sort import CycleDetectedError, detect_cycle, topological_sort


def test_valid_dag_topological_sort_and_critical_path() -> None:
    # Classic diamond + tail DAG from Section 10: T1 -> {T2, T3} -> T4 -> T5
    dag = TaskDAG.from_edges(
        nodes=[("T1", 4), ("T2", 6), ("T3", 2), ("T4", 5), ("T5", 3)],
        edges=[("T1", "T2"), ("T1", "T3"), ("T2", "T4"), ("T3", "T4"), ("T4", "T5")],
    )
    topo = topological_sort(dag)
    assert topo.is_dag is True
    assert topo.order[0] == "T1"
    assert topo.order[-1] == "T5"
    assert topo.order.index("T2") < topo.order.index("T4")
    assert topo.order.index("T3") < topo.order.index("T4")

    cpm = compute_critical_path(dag)
    assert cpm.critical_path == ["T1", "T2", "T4", "T5"]
    assert cpm.total_duration == 18.0
    assert cpm.slack["T3"] == 4.0
    assert cpm.slack["T2"] == 0.0


def test_disconnected_dag() -> None:
    dag = TaskDAG.from_edges(
        nodes=[("A", 3), ("B", 4), ("C", 5), ("D", 2)],
        edges=[("A", "B"), ("C", "D")],
    )
    topo = topological_sort(dag)
    assert topo.is_dag is True
    assert len(topo.order) == 4
    cpm = compute_critical_path(dag)
    assert cpm.total_duration == 7.0


def test_cycle_detection_blocks_critical_path() -> None:
    dag = TaskDAG.from_edges(
        nodes=[("T1", 2), ("T2", 3), ("T3", 4)],
        edges=[("T1", "T2"), ("T2", "T3"), ("T3", "T1")],
    )
    cycle = detect_cycle(dag)
    assert len(cycle) >= 3
    topo = topological_sort(dag)
    assert topo.is_dag is False
    assert topo.order == []

    with pytest.raises(CycleDetectedError):
        compute_critical_path(dag)
