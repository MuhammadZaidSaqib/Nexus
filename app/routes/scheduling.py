"""Scheduling, Algorithms Explorer, and DAG Analysis routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template, request
from flask.typing import ResponseReturnValue
from algorithms.dynamic_programming.dp_visualizer import build_dp_trace
from algorithms.greedy.allocator import VALID_VM_STRATEGIES
from algorithms.graph.critical_path import compute_critical_path
from algorithms.graph.dag import TaskDAG
from algorithms.graph.topological_sort import CycleDetectedError, topological_sort
from app.services import scheduling_service
from benchmarks.complexity import ALGORITHM_COMPLEXITY_PROFILES

scheduling_bp = Blueprint("scheduling", __name__)


@scheduling_bp.get("/scheduler")
def scheduler_page() -> ResponseReturnValue:
    """Render the interactive Scheduler UI page."""
    return render_template(
        "scheduler.html",
        active_page="scheduler",
        vm_strategies=sorted(VALID_VM_STRATEGIES),
    )


@scheduling_bp.get("/algorithms")
def algorithms_page() -> ResponseReturnValue:
    """Render the Algorithms & Complexity Analysis educational page."""
    return render_template(
        "algorithms.html",
        active_page="algorithms",
        profiles=ALGORITHM_COMPLEXITY_PROFILES,
    )


@scheduling_bp.post("/api/schedule/greedy")
def api_schedule_greedy() -> ResponseReturnValue:
    """Execute a Greedy scheduling strategy (EDF, SJF, Priority)."""
    payload = request.get_json(silent=True) or {}
    algorithm = str(payload.get("algorithm", "edf"))
    vm_strategy = str(payload.get("vm_strategy", "min_completion_time"))
    execution_model = str(payload.get("execution_model", "sequential"))
    task_ids = payload.get("task_ids")

    try:
        result = scheduling_service.execute_greedy_run(
            algorithm=algorithm,
            vm_strategy=vm_strategy,
            execution_model=execution_model,
            task_ids=task_ids,
        )
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400

    return jsonify({"status": "success", "data": result}), 200


@scheduling_bp.post("/api/schedule/dp")
def api_schedule_dp() -> ResponseReturnValue:
    """Execute Multi-Resource 0/1 Knapsack DP optimization + VM assignment."""
    payload = request.get_json(silent=True) or {}
    vm_strategy = str(payload.get("vm_strategy", "min_completion_time"))
    execution_model = str(payload.get("execution_model", "concurrent"))
    task_ids = payload.get("task_ids")

    cpu_capacity = payload.get("cpu_capacity")
    ram_capacity = payload.get("ram_capacity")
    try:
        cpu_cap = int(cpu_capacity) if cpu_capacity not in (None, "") else None
        ram_cap = int(ram_capacity) if ram_capacity not in (None, "") else None
    except (TypeError, ValueError):
        return jsonify({"status": "error", "message": "Capacities must be integers."}), 400

    try:
        result = scheduling_service.execute_dp_run(
            cpu_capacity=cpu_cap,
            ram_capacity=ram_cap,
            vm_strategy=vm_strategy,
            execution_model=execution_model,
            task_ids=task_ids,
        )
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400

    return jsonify({"status": "success", "data": result}), 200


@scheduling_bp.get("/api/schedule/results")
def api_schedule_results() -> ResponseReturnValue:
    """List recent scheduling runs stored in SQLite."""
    runs = scheduling_service.list_scheduling_runs()
    return jsonify({"status": "success", "data": runs}), 200


@scheduling_bp.get("/api/schedule/results/<int:run_id>")
def api_schedule_result_detail(run_id: int) -> ResponseReturnValue:
    """Retrieve detailed per-task decisions for a specific scheduling run."""
    detail = scheduling_service.get_scheduling_run_detail(run_id)
    if detail is None:
        return jsonify({"status": "error", "message": f"Run {run_id} not found."}), 404
    return jsonify({"status": "success", "data": detail}), 200


@scheduling_bp.post("/api/algorithms/dp-trace")
def api_dp_trace() -> ResponseReturnValue:
    """Compute an educational DP state transition trace for provided items."""
    payload = request.get_json(silent=True) or {}
    tasks = payload.get("tasks", [])
    try:
        cpu_capacity = int(payload.get("cpu_capacity", 6))
        ram_capacity = int(payload.get("ram_capacity", 12))
    except (TypeError, ValueError):
        return jsonify({"status": "error", "message": "Capacities must be integers."}), 400

    if not tasks:
        return jsonify({"status": "error", "message": "Provide at least one task."}), 400

    try:
        trace = build_dp_trace(tasks=tasks, cpu_capacity=cpu_capacity, ram_capacity=ram_capacity)
    except (ValueError, KeyError) as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400

    return jsonify({"status": "success", "data": trace}), 200


@scheduling_bp.post("/api/algorithms/dag-analyze")
def api_dag_analyze() -> ResponseReturnValue:
    """Analyze a task dependency graph for cycles, topological order, and critical path."""
    payload = request.get_json(silent=True) or {}
    nodes = payload.get("nodes", [])
    edges = payload.get("edges", [])

    if not nodes:
        return jsonify({"status": "error", "message": "Provide at least one DAG node."}), 400

    try:
        parsed_nodes = [
            (str(n["id"]), float(n.get("duration", 1.0)))
            for n in nodes
        ]
        parsed_edges = [(str(e[0]), str(e[1])) for e in edges]
        dag = TaskDAG.from_edges(parsed_nodes, parsed_edges)
        topo = topological_sort(dag)
        if not topo.is_dag:
            return (
                jsonify(
                    {
                        "status": "success",
                        "data": {
                            "is_dag": False,
                            "cycle_nodes": topo.cycle_nodes,
                            "topological_order": [],
                        },
                    }
                ),
                200,
            )
        cpm = compute_critical_path(dag)
    except (ValueError, KeyError, IndexError, CycleDetectedError) as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400

    return (
        jsonify(
            {
                "status": "success",
                "data": {
                    "is_dag": True,
                    "cycle_nodes": [],
                    **cpm.to_dict(),
                },
            }
        ),
        200,
    )
