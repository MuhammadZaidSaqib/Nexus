"""Benchmarking web page and REST API routes."""

from __future__ import annotations

from flask import Blueprint, Response, jsonify, render_template, request
from flask.typing import ResponseReturnValue
from app.services import benchmark_service
from benchmarks.complexity import SCENARIO_DESCRIPTIONS
from simulator.task_generator import PRESET_WORKLOAD_SIZES

benchmarks_bp = Blueprint("benchmarks", __name__)


@benchmarks_bp.get("/benchmarks")
def benchmarks_page() -> ResponseReturnValue:
    """Render the Benchmarks & Algorithm Comparison page."""
    return render_template(
        "benchmarks.html",
        active_page="benchmarks",
        preset_sizes=PRESET_WORKLOAD_SIZES,
        scenarios=SCENARIO_DESCRIPTIONS,
    )


@benchmarks_bp.post("/api/benchmarks/run")
def api_run_benchmark() -> ResponseReturnValue:
    """Run a comparative benchmark experiment across selected algorithms."""
    payload = request.get_json(silent=True) or {}
    scenario = str(payload.get("scenario", "expected_case"))
    algorithms = payload.get("algorithms", ["edf", "sjf", "priority", "dp"])
    execution_model = str(payload.get("execution_model", "concurrent"))
    vm_strategy = str(payload.get("vm_strategy", "min_completion_time"))
    use_db_data = bool(payload.get("use_db_data", False))
    experiment_name = payload.get("experiment_name")

    try:
        workload_size = int(payload.get("workload_size", 20))
        seed = int(payload.get("seed", 42))
    except (TypeError, ValueError):
        return (
            jsonify({"status": "error", "message": "workload_size and seed must be integers."}),
            400,
        )

    if not isinstance(algorithms, list) or not algorithms:
        return (
            jsonify({"status": "error", "message": "Select at least one algorithm."}),
            400,
        )

    try:
        result = benchmark_service.run_and_store_benchmark(
            scenario=scenario,
            workload_size=workload_size,
            seed=seed,
            algorithms=[str(a) for a in algorithms],
            execution_model=execution_model,
            vm_strategy=vm_strategy,
            use_db_data=use_db_data,
            experiment_name=str(experiment_name) if experiment_name else None,
        )
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400

    return jsonify({"status": "success", "data": result}), 200


@benchmarks_bp.get("/api/benchmarks/results")
def api_benchmark_results() -> ResponseReturnValue:
    """Return stored benchmark experiments and algorithm comparison runs."""
    experiments = benchmark_service.list_benchmark_experiments()
    return jsonify({"status": "success", "data": experiments}), 200


@benchmarks_bp.get("/api/benchmarks/export")
def api_export_benchmarks() -> ResponseReturnValue:
    """Export stored benchmark results as a downloadable CSV file."""
    exp_id_raw = request.args.get("experiment_id")
    experiment_id: int | None = None
    if exp_id_raw not in (None, ""):
        try:
            experiment_id = int(exp_id_raw)
        except ValueError:
            return jsonify({"status": "error", "message": "experiment_id must be an integer."}), 400

    csv_text = benchmark_service.export_benchmarks_csv(experiment_id=experiment_id)
    return Response(
        csv_text,
        mimetype="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=nexus_cloud_benchmarks.csv"
        },
    )
