"""Experiment and scheduling report generation routes."""

from __future__ import annotations

from flask import Blueprint, Response, jsonify, render_template, request
from flask.typing import ResponseReturnValue
from app.models import Experiment, SchedulingRun, db
from benchmarks.complexity import get_complexity_profile

reports_bp = Blueprint("reports", __name__)


def _build_experiment_markdown(exp: Experiment) -> str:
    """Format a structured Markdown report for an experiment and its runs."""
    lines = [
        f"# NEXUS Cloud Experiment Report: {exp.name}",
        "",
        f"- **Experiment ID:** {exp.experiment_id}",
        f"- **Workload Pattern:** `{exp.workload_pattern}`",
        f"- **Workload Size:** {exp.workload_size} tasks",
        f"- **Random Seed:** {exp.random_seed if exp.random_seed is not None else 'N/A'}",
        f"- **Created At:** {exp.created_at.isoformat() if exp.created_at else 'N/A'}",
        f"- **Notes:** {exp.notes or 'None'}",
        "",
        "## Performance Comparison",
        "",
        "| Algorithm | Model | Scheduled | Rejected | Violations | CPU % | RAM % | Cost | Makespan | Runtime (ms) |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for run in exp.scheduling_runs:
        lines.append(
            f"| {run.algorithm_name} | {run.execution_model} | {run.scheduled_tasks} | "
            f"{run.rejected_tasks} | {run.deadline_violations} | {run.cpu_utilization:.2f}% | "
            f"{run.ram_utilization:.2f}% | {run.total_cost:.2f} | {run.makespan:.2f} | "
            f"{run.algorithm_runtime_ms:.4f} |"
        )
    lines.extend(["", "## Complexity Reference", ""])
    seen = set()
    for run in exp.scheduling_runs:
        if run.algorithm_name in seen:
            continue
        seen.add(run.algorithm_name)
        prof = get_complexity_profile(run.algorithm_name)
        lines.append(
            f"- **{prof['display_name']}**: Time `{prof['expected_case_time']}`, "
            f"Space `{prof['space_complexity']}` — {prof['optimality_note']}"
        )
    return "\n".join(lines) + "\n"


@reports_bp.get("/reports")
def reports_page() -> ResponseReturnValue:
    """Render the downloadable Reports UI page."""
    return render_template("reports.html", active_page="reports")


@reports_bp.get("/api/reports/experiment/<int:experiment_id>")
def api_experiment_report(experiment_id: int) -> ResponseReturnValue:
    """Return a downloadable JSON or Markdown report for an experiment."""
    exp = db.session.get(Experiment, experiment_id)
    if exp is None:
        return jsonify({"status": "error", "message": f"Experiment {experiment_id} not found."}), 404

    fmt = request.args.get("format", "json").strip().lower()
    if fmt == "md":
        md_content = _build_experiment_markdown(exp)
        return Response(
            md_content,
            mimetype="text/markdown",
            headers={
                "Content-Disposition": f"attachment; filename=nexus_experiment_{experiment_id}.md"
            },
        )

    runs_data = [
        {**r.to_dict(), "complexity": get_complexity_profile(r.algorithm_name)}
        for r in exp.scheduling_runs
    ]
    return jsonify(
        {
            "status": "success",
            "data": {
                "experiment": exp.to_dict(),
                "runs": runs_data,
            },
        }
    ), 200


@reports_bp.get("/api/reports/run/<int:run_id>")
def api_run_report(run_id: int) -> ResponseReturnValue:
    """Return a JSON report for a single scheduling run."""
    run = db.session.get(SchedulingRun, run_id)
    if run is None:
        return jsonify({"status": "error", "message": f"Run {run_id} not found."}), 404

    return jsonify(
        {
            "status": "success",
            "data": {
                "run": run.to_dict(),
                "complexity": get_complexity_profile(run.algorithm_name),
                "results": [r.to_dict() for r in run.results],
            },
        }
    ), 200
