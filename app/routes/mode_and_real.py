"""Global mode context API, strictly REAL execution APIs, and SIMULATION trace APIs."""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template, request
from flask.typing import ResponseReturnValue

from app.models import ExecutionJob, JobExecution, TraceDataset, VirtualMachine, db
from app.services import (
    dependency_service,
    execution_mode_service,
    real_scheduler_service,
    runtime_estimator,
    trace_service,
    vmware_service,
)

mode_bp = Blueprint("mode_and_real", __name__)


def _guard_stale_context() -> ResponseReturnValue | None:
    ok, msg = execution_mode_service.check_stale_mode_header()
    if not ok:
        return jsonify({"status": "error", "message": msg, "code": "STALE_MODE_CONTEXT"}), 409
    return None


# ── Global Mode Context (Zero execution side effects) ────────────────────────


@mode_bp.get("/api/mode")
def api_get_mode() -> ResponseReturnValue:
    return jsonify({"status": "success", "data": execution_mode_service.get_mode_metadata()}), 200


@mode_bp.put("/api/mode")
def api_set_mode() -> ResponseReturnValue:
    payload = request.get_json(silent=True) or {}
    mode = str(payload.get("mode", "")).strip()
    try:
        execution_mode_service.set_active_mode(mode)
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400
    return jsonify({"status": "success", "data": execution_mode_service.get_mode_metadata()}), 200


# ── Web Views ────────────────────────────────────────────────────────────────


@mode_bp.get("/real-jobs")
def real_jobs_page() -> ResponseReturnValue:
    return render_template(
        "real_jobs.html",
        active_page="real_jobs",
        workloads=sorted(real_scheduler_service.REAL_ALLOWED_WORKLOADS),
    )


@mode_bp.get("/traces")
def traces_page() -> ResponseReturnValue:
    return render_template(
        "traces.html",
        active_page="traces",
        sources=trace_service.SUPPORTED_TRACE_SOURCES,
    )


# ── Strictly REAL MODE APIs ──────────────────────────────────────────────────


@mode_bp.get("/api/real/dashboard")
def api_real_dashboard() -> ResponseReturnValue:
    return jsonify({"status": "success", "data": real_scheduler_service.get_real_dashboard_summary()}), 200


@mode_bp.get("/api/real/jobs")
def api_real_list_jobs() -> ResponseReturnValue:
    status_filter = request.args.get("status")
    query = ExecutionJob.query
    if status_filter:
        query = query.filter_by(status=status_filter.strip().upper())
    jobs = query.order_by(ExecutionJob.id.desc()).all()
    return jsonify({"status": "success", "domain": "REAL", "data": [j.to_dict() for j in jobs]}), 200


@mode_bp.post("/api/real/jobs")
def api_real_submit_job() -> ResponseReturnValue:
    stale = _guard_stale_context()
    if stale:
        return stale
    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify({"status": "error", "message": "Request body must be valid JSON."}), 400
    try:
        job = real_scheduler_service.submit_real_job(payload)
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400
    return jsonify({"status": "success", "domain": "REAL", "data": job.to_dict()}), 201


@mode_bp.get("/api/real/jobs/<int:job_id>")
def api_real_job_detail(job_id: int) -> ResponseReturnValue:
    job = db.session.get(ExecutionJob, job_id)
    if job is None:
        return jsonify({"status": "error", "message": f"Real job #{job_id} not found."}), 404
    data = job.to_dict()
    data["attempts"] = [
        e.to_dict() for e in sorted(job.executions, key=lambda x: x.attempt_number, reverse=True)
    ]
    return jsonify({"status": "success", "domain": "REAL", "data": data}), 200


@mode_bp.get("/api/real/jobs/<int:job_id>/logs")
def api_real_job_logs(job_id: int) -> ResponseReturnValue:
    job = db.session.get(ExecutionJob, job_id)
    if job is None:
        return jsonify({"status": "error", "message": f"Real job #{job_id} not found."}), 404
    logs = [
        {
            "attempt_id": e.attempt_id,
            "attempt_number": e.attempt_number,
            "status": e.status,
            "logs": e.logs,
            "error_message": e.error_message,
        }
        for e in sorted(job.executions, key=lambda x: x.attempt_number, reverse=True)
    ]
    return jsonify({"status": "success", "domain": "REAL", "data": logs}), 200


@mode_bp.post("/api/real/jobs/<int:job_id>/cancel")
def api_real_cancel_job(job_id: int) -> ResponseReturnValue:
    stale = _guard_stale_context()
    if stale:
        return stale
    try:
        data = real_scheduler_service.cancel_real_job(job_id)
    except LookupError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400
    return jsonify({"status": "success", "domain": "REAL", "data": data}), 200


@mode_bp.get("/api/real/queue")
def api_real_queue() -> ResponseReturnValue:
    states = ("BLOCKED", "READY", "QUEUED", "RESERVED", "DISPATCHING", "RUNNING")
    jobs = (
        ExecutionJob.query.filter(ExecutionJob.status.in_(states))
        .order_by(ExecutionJob.created_at.asc(), ExecutionJob.id.asc())
        .all()
    )
    return jsonify({"status": "success", "domain": "REAL", "data": [j.to_dict() for j in jobs]}), 200


@mode_bp.post("/api/real/scheduler/tick")
def api_real_scheduler_tick() -> ResponseReturnValue:
    stale = _guard_stale_context()
    if stale:
        return stale
    payload = request.get_json(silent=True) or {}
    algorithm = str(payload.get("algorithm", "edf")).strip()
    placement_strategy = str(payload.get("placement_strategy", "best_fit")).strip()
    use_dp = bool(payload.get("use_dp_admission", False))
    try:
        result = real_scheduler_service.run_scheduler_tick(
            algorithm=algorithm,
            placement_strategy=placement_strategy,
            use_dp_admission=use_dp,
        )
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400
    return jsonify({"status": "success", "domain": "REAL", "data": result}), 200


@mode_bp.get("/api/real/workflows")
def api_real_workflows() -> ResponseReturnValue:
    wf_id = request.args.get("workflow_id")
    return jsonify({"status": "success", "domain": "REAL", "data": dependency_service.get_workflow_dag_summary(wf_id)}), 200


@mode_bp.get("/api/real/workers")
def api_real_workers() -> ResponseReturnValue:
    workers = VirtualMachine.query.filter_by(backend_type="vmware").order_by(VirtualMachine.vm_id.asc()).all()
    out = []
    for w in workers:
        d = vmware_service.serialize_vmware_vm(w)
        fc, fr_mb, active = real_scheduler_service.get_worker_unreserved_capacity(w)
        d["unreserved_cpu"] = fc
        d["unreserved_ram_mb"] = fr_mb
        d["active_reservations"] = active
        out.append(d)
    return jsonify({"status": "success", "domain": "REAL", "data": out}), 200


@mode_bp.get("/api/real/executions")
def api_real_executions() -> ResponseReturnValue:
    rows = JobExecution.query.order_by(JobExecution.id.desc()).limit(50).all()
    return jsonify({"status": "success", "domain": "REAL", "data": [r.to_dict() for r in rows]}), 200


@mode_bp.get("/api/real/estimator/stats")
def api_real_estimator_stats() -> ResponseReturnValue:
    wl = request.args.get("workload_type")
    return jsonify({"status": "success", "domain": "REAL", "data": runtime_estimator.compute_prediction_error_stats(wl)}), 200


# ── Strictly SIMULATION MODE Public Cloud Trace APIs ─────────────────────────


@mode_bp.get("/api/simulation/traces")
def api_sim_list_traces() -> ResponseReturnValue:
    rows = TraceDataset.query.order_by(TraceDataset.id.desc()).all()
    return jsonify(
        {"status": "success", "domain": "SIMULATION", "data": [r.to_dict() for r in rows]}
    ), 200


@mode_bp.post("/api/simulation/traces/import")
def api_sim_import_trace() -> ResponseReturnValue:
    stale = _guard_stale_context()
    if stale:
        return stale
    payload = request.get_json(silent=True) or {}
    try:
        ds = trace_service.import_public_trace(
            name=str(payload.get("name", "Imported Trace")),
            source_name=str(payload.get("source_name", "borg")),
            raw_content=str(payload.get("content", "")),
            fmt=str(payload.get("format", "csv")),
            release_version=str(payload.get("release_version", "")),
            max_rows=int(payload.get("max_rows", 500)),
        )
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400
    return jsonify(
        {"status": "success", "domain": "SIMULATION", "data": ds.to_dict()}
    ), 201


@mode_bp.post("/api/simulation/traces/<int:trace_id>/replay")
def api_sim_replay_trace(trace_id: int) -> ResponseReturnValue:
    stale = _guard_stale_context()
    if stale:
        return stale
    payload = request.get_json(silent=True) or {}
    try:
        result = trace_service.replay_trace_dataset(
            trace_id=trace_id,
            algorithm=str(payload.get("algorithm", "edf")),
            vm_strategy=str(payload.get("vm_strategy", "min_completion_time")),
            execution_model=str(payload.get("execution_model", "concurrent")),
            time_scale=float(payload.get("time_scale", 1.0)),
            sample_size=int(payload["sample_size"]) if payload.get("sample_size") else None,
        )
    except LookupError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400
    return jsonify({"status": "success", "domain": "SIMULATION", "data": result}), 200
