"""Persistent real-job queue, atomic reservations, DAA placement & Docker dispatch."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from flask import current_app
from sqlalchemy import func

from algorithms.dynamic_programming.multi_resource_knapsack import (
    solve_multi_resource_knapsack,
)
from algorithms.greedy.allocator import TaskSpec
from algorithms.greedy.edf import order_tasks_edf
from algorithms.greedy.priority import order_tasks_priority
from algorithms.greedy.sjf import order_tasks_sjf
from app.models import (
    ExecutionJob,
    JobExecution,
    RuntimeObservation,
    SchedulerDecision,
    VirtualMachine,
    WorkerReservation,
    db,
)
from app.services import dependency_service, runtime_estimator, vmware_service
from simulator.backends.base import (
    VMBackendError,
    VMwareAuthError,
    VMwareUnreachableError,
)
from simulator.backends.vmware_backend import ALLOWED_WORKLOAD_TYPES

REAL_ALLOWED_WORKLOADS = set(ALLOWED_WORKLOAD_TYPES) | {"fail_probe"}
VALID_PLACEMENT_STRATEGIES = ("best_fit", "first_fit", "min_completion_time", "min_cost")


def _allowed_images() -> set[str]:
    raw = str(
        current_app.config.get(
            "NEXUS_DOCKER_ALLOWED_IMAGES", "nexus-python-worker:stable,python:3.11-slim"
        )
    )
    return {item.strip() for item in raw.split(",") if item.strip()}


def get_worker_unreserved_capacity(worker: VirtualMachine) -> tuple[float, int, int]:
    """Return (unreserved_cpu, unreserved_ram_mb, active_job_count) for a worker."""
    row = (
        db.session.query(
            func.coalesce(func.sum(WorkerReservation.cpu_reserved), 0.0),
            func.coalesce(func.sum(WorkerReservation.ram_reserved_mb), 0),
            func.count(WorkerReservation.id),
        )
        .filter(
            WorkerReservation.worker_id == worker.vm_id,
            WorkerReservation.status == "active",
        )
        .one()
    )
    reserved_cpu = float(row[0] or 0.0)
    reserved_ram_mb = int(row[1] or 0)
    active_count = int(row[2] or 0)
    total_ram_mb = int(worker.total_ram) * 1024
    return (
        round(max(0.0, float(worker.total_cpu) - reserved_cpu), 2),
        max(0, total_ram_mb - reserved_ram_mb),
        active_count,
    )


def submit_real_job(payload: dict[str, Any]) -> ExecutionJob:
    """Validate and persist a real executable container job in the real queue."""
    name = str(payload.get("name", "")).strip()
    if not name or len(name) > 140:
        raise ValueError("Job name is required and must be <= 140 characters.")

    workload_type = str(payload.get("workload_type", "")).strip()
    if workload_type not in REAL_ALLOWED_WORKLOADS:
        raise ValueError(
            f"Unsupported workload_type '{workload_type}'. "
            f"Allowed: {sorted(REAL_ALLOWED_WORKLOADS)}"
        )

    image = str(payload.get("image") or "python:3.11-slim").strip()
    allowed_imgs = _allowed_images()
    if image not in allowed_imgs:
        raise ValueError(
            f"Docker image '{image}' is not in the allowlist: {sorted(allowed_imgs)}"
        )

    max_cpu = float(current_app.config.get("NEXUS_DOCKER_MAX_CPU", 4.0))
    max_ram = int(current_app.config.get("NEXUS_DOCKER_MAX_MEMORY_MB", 4096))
    cpu_limit = float(payload.get("cpu_limit", 1.0))
    memory_limit_mb = int(payload.get("memory_limit_mb", 512))
    if cpu_limit <= 0 or cpu_limit > max_cpu:
        raise ValueError(f"cpu_limit must be > 0 and <= {max_cpu}.")
    if memory_limit_mb < 64 or memory_limit_mb > max_ram:
        raise ValueError(f"memory_limit_mb must be between 64 and {max_ram}.")

    params = payload.get("parameters") or {}
    if not isinstance(params, dict):
        raise ValueError("parameters must be a JSON object.")

    priority = int(payload.get("priority", 3))
    if priority < 1 or priority > 10:
        raise ValueError("priority must be between 1 and 10 (10 = highest).")

    profit = float(payload.get("profit", 10.0))
    if profit < 0:
        raise ValueError("profit cannot be negative.")

    est_raw = payload.get("execution_time_estimate")
    est_val = float(est_raw) if est_raw not in (None, "") else None
    if est_val is not None and est_val <= 0:
        raise ValueError("execution_time_estimate must be positive.")

    deadline_at: datetime | None = None
    deadline_raw = payload.get("deadline_at")
    if deadline_raw not in (None, ""):
        try:
            deadline_at = datetime.fromisoformat(str(deadline_raw).replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("deadline_at must be a valid ISO-8601 timestamp.") from exc

    deadline_policy = str(payload.get("deadline_policy", "soft")).strip().lower()
    if deadline_policy not in ("soft", "hard"):
        raise ValueError("deadline_policy must be 'soft' or 'hard'.")

    retry_limit = min(max(int(payload.get("retry_limit", 0)), 0), 3)
    require_docker = bool(payload.get("require_docker", True))
    workflow_id = str(payload.get("workflow_id")).strip() if payload.get("workflow_id") else None

    job = ExecutionJob(
        name=name,
        workload_type=workload_type,
        image=image,
        parameters_json=json.dumps(params),
        cpu_limit=cpu_limit,
        memory_limit_mb=memory_limit_mb,
        execution_time_estimate=est_val,
        deadline_at=deadline_at,
        deadline_policy=deadline_policy,
        priority=priority,
        profit=profit,
        network_policy="none",
        retry_limit=retry_limit,
        require_docker=require_docker,
        workflow_id=workflow_id,
        status="SUBMITTED",
    )
    db.session.add(job)
    db.session.flush()

    dep_ids = payload.get("dependency_ids") or []
    if dep_ids:
        try:
            dependency_service.validate_and_attach_dependencies(job, dep_ids)
        except ValueError:
            db.session.rollback()
            raise

    if dep_ids and not dependency_service.parents_satisfied(job.id):
        job.transition_to("BLOCKED", reason="Waiting for parent job dependencies.")
    else:
        job.transition_to("READY")
        job.transition_to("QUEUED")

    db.session.commit()
    return job


def _release_reservation_once(attempt_id: str) -> None:
    res = WorkerReservation.query.filter_by(attempt_id=attempt_id, status="active").first()
    if res is not None:
        res.status = "released"
        res.released_at = datetime.now(timezone.utc)
        db.session.commit()


def _select_real_worker(
    job: ExecutionJob,
    workers: list[VirtualMachine],
    placement_strategy: str,
) -> tuple[VirtualMachine | None, list[dict[str, Any]]]:
    """Evaluate real workers against unreserved capacity, health, and concurrency."""
    max_concurrent = int(current_app.config.get("NEXUS_WORKER_MAX_CONCURRENT_JOBS", 2))
    candidates_audit: list[dict[str, Any]] = []
    scored: list[tuple[tuple[float, ...], VirtualMachine]] = []

    for w in workers:
        audit: dict[str, Any] = {"worker_id": w.vm_id, "name": w.name, "eligible": False}
        if not w.scheduling_enabled:
            audit["reason"] = "scheduling disabled"
            candidates_audit.append(audit)
            continue
        if w.power_state != "powered_on" or w.connection_status != "connected" or not w.agent_url:
            audit["reason"] = f"unavailable (power={w.power_state}, agent={w.connection_status})"
            candidates_audit.append(audit)
            continue

        free_cpu, free_ram_mb, active_jobs = get_worker_unreserved_capacity(w)
        audit["free_cpu"] = free_cpu
        audit["free_ram_mb"] = free_ram_mb
        audit["active_jobs"] = active_jobs

        if active_jobs >= max_concurrent:
            audit["reason"] = f"concurrency limit reached ({active_jobs}/{max_concurrent})"
            candidates_audit.append(audit)
            continue
        if free_cpu + 1e-6 < job.cpu_limit or free_ram_mb < job.memory_limit_mb:
            audit["reason"] = (
                f"insufficient unreserved capacity "
                f"(free {free_cpu} CPU / {free_ram_mb} MB, need {job.cpu_limit} CPU / {job.memory_limit_mb} MB)"
            )
            candidates_audit.append(audit)
            continue

        audit["eligible"] = True
        audit["reason"] = "compatible"
        candidates_audit.append(audit)

        wastage = (free_cpu - job.cpu_limit) + ((free_ram_mb - job.memory_limit_mb) / 1024.0)
        if placement_strategy == "best_fit":
            score = (wastage, float(active_jobs), float(w.vm_id))
        elif placement_strategy == "min_cost":
            score = (float(w.cost_per_unit), wastage, float(w.vm_id))
        elif placement_strategy == "min_completion_time":
            score = (float(active_jobs) / max(float(w.processing_speed), 0.1), wastage, float(w.vm_id))
        else:  # first_fit
            score = (float(w.vm_id),)
        scored.append((score, w))

    if not scored:
        return None, candidates_audit

    scored.sort(key=lambda item: item[0])
    return scored[0][1], candidates_audit


def _order_real_jobs(
    jobs: list[ExecutionJob],
    algorithm: str,
) -> tuple[list[ExecutionJob], dict[int, dict[str, Any]]]:
    """Reuse existing DAA EDF/SJF/Priority ordering functions via TaskSpec adapter."""
    job_by_id = {j.id: j for j in jobs}
    est_map: dict[int, dict[str, Any]] = {}
    specs: list[TaskSpec] = []

    for j in jobs:
        est = runtime_estimator.estimate_runtime(
            workload_type=j.workload_type,
            fallback_estimate=j.execution_time_estimate,
        )
        est_map[j.id] = est
        deadline_key = int(j.deadline_at.timestamp()) if j.deadline_at else 9_999_999_999
        specs.append(
            TaskSpec(
                task_id=j.id,
                name=j.name,
                cpu_required=max(1, int(round(j.cpu_limit))),
                ram_required=max(1, int(round(j.memory_limit_mb / 1024.0))),
                execution_time=max(1, int(round(est["estimated_sec"]))),
                deadline=deadline_key,
                priority=int(j.priority),
                profit=int(round(j.profit)),
                arrival_time=int(j.created_at.timestamp()) if j.created_at else 0,
            )
        )

    algo_key = algorithm.strip().lower()
    if algo_key == "sjf":
        ordered_specs = order_tasks_sjf(specs)
    elif algo_key == "priority":
        ordered_specs = order_tasks_priority(specs)
    else:
        ordered_specs = order_tasks_edf(specs)

    return [job_by_id[s.task_id] for s in ordered_specs], est_map


def _apply_placement_aware_dp(
    jobs: list[ExecutionJob],
    workers: list[VirtualMachine],
) -> tuple[list[ExecutionJob], dict[str, Any]]:
    """Run existing DP Knapsack over aggregate unreserved capacity (non-selected stay QUEUED)."""
    online = [w for w in workers if w.scheduling_enabled and w.power_state == "powered_on" and w.connection_status == "connected"]
    agg_cpu = 0
    agg_ram_gb = 0
    for w in online:
        fc, fr_mb, _ = get_worker_unreserved_capacity(w)
        agg_cpu += int(fc)
        agg_ram_gb += int(fr_mb // 1024)

    specs = [
        TaskSpec(
            task_id=j.id,
            name=j.name,
            cpu_required=max(1, int(round(j.cpu_limit))),
            ram_required=max(1, int(round(j.memory_limit_mb / 1024.0))),
            execution_time=max(1, int(round(j.execution_time_estimate or 1.0))),
            deadline=9_999_999_999,
            priority=j.priority,
            profit=int(round(j.profit)),
        )
        for j in jobs
    ]
    ks = solve_multi_resource_knapsack(specs, cpu_capacity=max(0, agg_cpu), ram_capacity=max(0, agg_ram_gb))
    selected_set = set(ks.selected_task_ids)
    selected_jobs = [j for j in jobs if j.id in selected_set]
    return selected_jobs, {
        "dp_selected_ids": ks.selected_task_ids,
        "dp_deferred_ids": ks.unselected_task_ids,
        "dp_aggregate_cpu": agg_cpu,
        "dp_aggregate_ram_gb": agg_ram_gb,
        "dp_target_profit": ks.total_profit,
        "note": "Aggregate knapsack selection is followed by per-worker placement feasibility; deferred jobs remain QUEUED.",
    }


def run_scheduler_tick(
    algorithm: str = "edf",
    placement_strategy: str = "best_fit",
    use_dp_admission: bool = False,
    max_dispatch: int | None = None,
) -> dict[str, Any]:
    """Execute one deterministic scheduling pass over the persistent REAL job queue."""
    if placement_strategy not in VALID_PLACEMENT_STRATEGIES:
        raise ValueError(f"Unsupported placement_strategy '{placement_strategy}'.")

    if not current_app.config.get("NEXUS_REAL_EXECUTION_ENABLED", False):
        return {
            "dispatched": [],
            "skipped": 0,
            "dp_plan": None,
            "message": "Real execution is disabled (NEXUS_REAL_EXECUTION_ENABLED=false).",
        }

    queued_jobs = (
        ExecutionJob.query.filter_by(status="QUEUED")
        .order_by(ExecutionJob.created_at.asc(), ExecutionJob.id.asc())
        .all()
    )
    if not queued_jobs:
        return {"dispatched": [], "skipped": 0, "dp_plan": None, "message": "Queue is empty."}

    workers = (
        VirtualMachine.query.filter_by(backend_type="vmware", registration_status="registered")
        .order_by(VirtualMachine.vm_id.asc())
        .all()
    )

    dp_plan: dict[str, Any] | None = None
    candidates = queued_jobs
    if use_dp_admission:
        candidates, dp_plan = _apply_placement_aware_dp(queued_jobs, workers)

    ordered_jobs, est_map = _order_real_jobs(candidates, algorithm=algorithm)
    limit = max_dispatch or int(current_app.config.get("NEXUS_SCHEDULER_MAX_DISPATCH_PER_TICK", 10))
    dispatched: list[dict[str, Any]] = []
    skipped = 0

    for rank, job in enumerate(ordered_jobs, start=1):
        if len(dispatched) >= limit:
            break
        if not dependency_service.parents_satisfied(job.id):
            continue

        # Hard deadline expiry check
        now = datetime.now(timezone.utc)
        if job.deadline_policy == "hard" and job.deadline_at:
            dl = job.deadline_at if job.deadline_at.tzinfo else job.deadline_at.replace(tzinfo=timezone.utc)
            if now > dl:
                job.transition_to("DEADLINE_EXPIRED", reason="Hard deadline passed before dispatch.")
                dependency_service.propagate_parent_state(job.id, "DEADLINE_EXPIRED")
                db.session.commit()
                continue

        worker, audit = _select_real_worker(job, workers, placement_strategy)
        est = est_map[job.id]

        db.session.add(
            SchedulerDecision(
                job_id=job.id,
                algorithm=algorithm.upper(),
                placement_strategy=placement_strategy,
                order_rank=rank,
                selected_worker_id=worker.vm_id if worker else None,
                candidates_json=json.dumps(audit),
                estimate_used_sec=est["estimated_sec"],
                estimate_source=est["source"],
            )
        )

        if worker is None:
            skipped += 1
            db.session.commit()
            continue

        attempt_id = f"att-{job.id}-{uuid.uuid4().hex[:8]}"
        attempt_num = len(job.executions) + 1
        # Atomic reservation before dispatch
        reservation = WorkerReservation(
            worker_id=worker.vm_id,
            job_id=job.id,
            attempt_id=attempt_id,
            cpu_reserved=job.cpu_limit,
            ram_reserved_mb=job.memory_limit_mb,
            status="active",
        )
        db.session.add(reservation)
        job.assigned_worker_id = worker.vm_id
        job.transition_to("RESERVED")
        job.transition_to("DISPATCHING")

        exec_row = JobExecution(
            attempt_id=attempt_id,
            job_id=job.id,
            worker_id=worker.vm_id,
            attempt_number=attempt_num,
            execution_mode="docker_container" if job.require_docker else "allowlisted_subprocess",
            algorithm_used=algorithm.upper(),
            placement_strategy=placement_strategy,
            decision_reason=f"Selected {worker.name} via {placement_strategy} (rank #{rank}).",
            estimate_used_sec=est["estimated_sec"],
            estimate_source=est["source"],
            status="DISPATCHING",
            submitted_at=job.created_at,
            ready_at=job.ready_at,
            reserved_at=job.reserved_at,
        )
        db.session.add(exec_row)
        db.session.commit()

        # Dispatch to worker agent
        mgr = vmware_service.build_vm_manager()
        timeout_sec = int(current_app.config.get("NEXUS_DOCKER_DEFAULT_TIMEOUT_SECONDS", 300))
        started_wall = datetime.now(timezone.utc)
        exec_row.started_at = started_wall
        job.transition_to("RUNNING")
        db.session.commit()

        try:
            params = json.loads(job.parameters_json or "{}")
            resp = mgr.vmware._agent_request(
                agent_url=worker.agent_url or "",
                path="/jobs/execute",
                method="POST",
                payload={
                    "workload_type": job.workload_type,
                    "parameters": params,
                    "require_docker": bool(job.require_docker),
                    "image": job.image,
                    "attempt_id": attempt_id,
                    "timeout_sec": timeout_sec,
                    "cpu_limit": job.cpu_limit,
                    "ram_limit_mb": job.memory_limit_mb,
                },
                timeout_sec=timeout_sec + 15,
            )
            finished_wall = datetime.now(timezone.utc)
            exec_row.finished_at = finished_wall
            exec_row.exit_code = resp.get("exit_code")
            exec_row.image_digest = resp.get("image_digest")
            exec_row.execution_mode = str(resp.get("isolation_mode", exec_row.execution_mode))
            exec_row.logs = str(resp.get("logs", ""))
            if resp.get("result") is not None:
                exec_row.result_json = json.dumps(resp.get("result"))
            if resp.get("artifacts"):
                exec_row.artifacts_json = json.dumps(resp.get("artifacts"))

            tel = resp.get("telemetry") or {}
            exec_row.cpu_peak_pct = tel.get("cpu_peak_pct")
            exec_row.ram_peak_mb = tel.get("ram_peak_mb")
            exec_row.ram_peak_pct = tel.get("ram_peak_pct")
            exec_row.telemetry_source = str(tel.get("telemetry_source", "unavailable"))

            if resp.get("execution_time_ms") is not None:
                exec_row.wall_runtime_sec = round(float(resp["execution_time_ms"]) / 1000.0, 4)
            else:
                exec_row.wall_runtime_sec = round((finished_wall - started_wall).total_seconds(), 4)

            if job.ready_at:
                r_at = job.ready_at if job.ready_at.tzinfo else job.ready_at.replace(tzinfo=timezone.utc)
                exec_row.queue_wait_sec = round(max(0.0, (started_wall - r_at).total_seconds()), 4)

            job.image_digest = exec_row.image_digest

            st = str(resp.get("status", "failed")).lower()
            if st == "completed" and exec_row.exit_code == 0:
                exec_row.status = "SUCCEEDED"
                job.transition_to("SUCCEEDED")
                # Persist real RuntimeObservation ONLY from genuine successful execution
                db.session.add(
                    RuntimeObservation(
                        workload_type=job.workload_type,
                        image_digest=exec_row.image_digest,
                        worker_profile=worker.name,
                        cpu_limit=job.cpu_limit,
                        memory_limit_mb=job.memory_limit_mb,
                        actual_runtime_sec=exec_row.wall_runtime_sec,
                        estimated_runtime_sec=est["estimated_sec"],
                        estimate_source=est["source"],
                        cpu_peak_pct=exec_row.cpu_peak_pct,
                        ram_peak_mb=exec_row.ram_peak_mb,
                        telemetry_source=exec_row.telemetry_source,
                    )
                )
            elif st == "timed_out":
                exec_row.status = "TIMED_OUT"
                exec_row.error_message = str(resp.get("error") or "Execution timed out.")
                job.transition_to("TIMED_OUT", reason=exec_row.error_message)
            else:
                exec_row.status = "FAILED"
                exec_row.error_message = str(resp.get("error") or "Container failed.")
                job.transition_to("FAILED", reason=exec_row.error_message)

            db.session.commit()
            dependency_service.propagate_parent_state(job.id, job.status)
            db.session.commit()
        except (VMwareAuthError, VMwareUnreachableError, VMBackendError) as exc:
            exec_row.finished_at = datetime.now(timezone.utc)
            exec_row.status = "UNKNOWN" if isinstance(exc, VMwareUnreachableError) else "FAILED"
            exec_row.error_message = str(exc)
            job.transition_to(exec_row.status, reason=str(exc))
            db.session.commit()
            dependency_service.propagate_parent_state(job.id, job.status)
            db.session.commit()
        finally:
            _release_reservation_once(attempt_id)

        dispatched.append(exec_row.to_dict())

    return {
        "dispatched": dispatched,
        "skipped": skipped,
        "dp_plan": dp_plan,
        "algorithm": algorithm.upper(),
        "placement_strategy": placement_strategy,
    }


def cancel_real_job(job_id: int) -> dict[str, Any]:
    """Cancel a queued/blocked job or stop a running container on its worker."""
    job = db.session.get(ExecutionJob, job_id)
    if job is None:
        raise LookupError(f"Real job #{job_id} not found.")

    if job.status in ("BLOCKED", "READY", "QUEUED", "RETRY_WAIT"):
        job.transition_to("CANCELLED", reason="Cancelled by user.")
        dependency_service.propagate_parent_state(job.id, "CANCELLED")
        db.session.commit()
        return job.to_dict()

    if job.status in ("RUNNING", "DISPATCHING", "RESERVED"):
        active_res = WorkerReservation.query.filter_by(job_id=job.id, status="active").first()
        if active_res and job.worker and job.worker.agent_url:
            mgr = vmware_service.build_vm_manager()
            try:
                mgr.vmware._agent_request(
                    agent_url=job.worker.agent_url,
                    path=f"/jobs/{active_res.attempt_id}/cancel",
                    method="POST",
                )
            except VMBackendError:
                pass
            _release_reservation_once(active_res.attempt_id)
        job.transition_to("CANCELLED", reason="Cancelled by user.")
        dependency_service.propagate_parent_state(job.id, "CANCELLED")
        db.session.commit()
        return job.to_dict()

    raise ValueError(f"Cannot cancel job in terminal state '{job.status}'.")


def get_real_dashboard_summary() -> dict[str, Any]:
    """Strictly REAL-mode counts, queue health, and telemetry (never mixes simulated data)."""
    counts: dict[str, int] = {}
    for st in ("BLOCKED", "READY", "QUEUED", "RESERVED", "DISPATCHING", "RUNNING", "SUCCEEDED", "FAILED", "TIMED_OUT", "CANCELLED", "SKIPPED_DEPENDENCY_FAILED", "DEADLINE_EXPIRED"):
        counts[st] = ExecutionJob.query.filter_by(status=st).count()

    workers = VirtualMachine.query.filter_by(backend_type="vmware").all()
    online_workers = [w for w in workers if w.connection_status == "connected" and w.power_state == "powered_on"]
    recent_executions = [
        e.to_dict()
        for e in JobExecution.query.order_by(JobExecution.id.desc()).limit(15).all()
    ]
    return {
        "domain": "REAL",
        "real_execution_enabled": bool(current_app.config.get("NEXUS_REAL_EXECUTION_ENABLED", False)),
        "docker_enabled": bool(current_app.config.get("NEXUS_DOCKER_ENABLED", False)),
        "job_counts": counts,
        "total_jobs": ExecutionJob.query.count(),
        "total_workers": len(workers),
        "online_workers": len(online_workers),
        "active_reservations": WorkerReservation.query.filter_by(status="active").count(),
        "estimator_error": runtime_estimator.compute_prediction_error_stats(),
        "recent_executions": recent_executions,
        "energy_status": "Unavailable (no hardware power counter configured)",
    }
