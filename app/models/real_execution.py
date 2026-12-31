"""Real-execution domain SQLAlchemy models (strictly separated from simulation Task)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from app.models import db

# Centralized job lifecycle state machine (Section 4.3)
JOB_STATES = (
    "SUBMITTED",
    "VALIDATION_FAILED",
    "BLOCKED",
    "READY",
    "QUEUED",
    "RESERVED",
    "DISPATCHING",
    "RUNNING",
    "SUCCEEDED",
    "FAILED",
    "TIMED_OUT",
    "CANCELLED",
    "RETRY_WAIT",
    "REJECTED",
    "SKIPPED_DEPENDENCY_FAILED",
    "DEADLINE_EXPIRED",
    "UNKNOWN",
)

TERMINAL_JOB_STATES = frozenset(
    {
        "VALIDATION_FAILED",
        "SUCCEEDED",
        "FAILED",
        "TIMED_OUT",
        "CANCELLED",
        "REJECTED",
        "SKIPPED_DEPENDENCY_FAILED",
        "DEADLINE_EXPIRED",
    }
)

ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "SUBMITTED": frozenset({"VALIDATION_FAILED", "BLOCKED", "READY", "QUEUED", "REJECTED"}),
    "BLOCKED": frozenset({"READY", "QUEUED", "SKIPPED_DEPENDENCY_FAILED", "CANCELLED"}),
    "READY": frozenset({"QUEUED", "RESERVED", "DEADLINE_EXPIRED", "CANCELLED"}),
    "QUEUED": frozenset({"RESERVED", "DEADLINE_EXPIRED", "CANCELLED", "REJECTED"}),
    "RESERVED": frozenset({"DISPATCHING", "QUEUED", "CANCELLED", "FAILED"}),
    "DISPATCHING": frozenset({"RUNNING", "SUCCEEDED", "FAILED", "TIMED_OUT", "CANCELLED", "UNKNOWN", "QUEUED"}),
    "RUNNING": frozenset({"SUCCEEDED", "FAILED", "TIMED_OUT", "CANCELLED", "UNKNOWN"}),
    "RETRY_WAIT": frozenset({"QUEUED", "READY", "CANCELLED"}),
    "UNKNOWN": frozenset({"SUCCEEDED", "FAILED", "TIMED_OUT", "CANCELLED"}),
}


class ExecutionJob(db.Model):
    """Represents a real executable containerized job in REAL MODE."""

    __tablename__ = "execution_jobs"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(140), nullable=False)
    workload_type = db.Column(db.String(64), nullable=False)
    image = db.Column(db.String(200), nullable=False, default="python:3.11-slim")
    image_digest = db.Column(db.String(256), nullable=True)
    parameters_json = db.Column(db.Text, nullable=False, default="{}")
    cpu_limit = db.Column(db.Float, nullable=False, default=1.0)
    memory_limit_mb = db.Column(db.Integer, nullable=False, default=512)
    execution_time_estimate = db.Column(db.Float, nullable=True)
    deadline_at = db.Column(db.DateTime, nullable=True)
    deadline_policy = db.Column(db.String(16), nullable=False, default="soft")
    priority = db.Column(db.Integer, nullable=False, default=3)
    profit = db.Column(db.Float, nullable=False, default=10.0)
    network_policy = db.Column(db.String(32), nullable=False, default="none")
    retry_limit = db.Column(db.Integer, nullable=False, default=0)
    retry_count = db.Column(db.Integer, nullable=False, default=0)
    require_docker = db.Column(db.Boolean, nullable=False, default=True)
    workflow_id = db.Column(db.String(64), nullable=True, index=True)
    status = db.Column(db.String(32), nullable=False, default="SUBMITTED", index=True)
    assigned_worker_id = db.Column(
        db.Integer,
        db.ForeignKey("virtual_machines.vm_id", ondelete="SET NULL"),
        nullable=True,
    )
    error_reason = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    ready_at = db.Column(db.DateTime, nullable=True)
    reserved_at = db.Column(db.DateTime, nullable=True)
    started_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)

    worker = db.relationship("VirtualMachine", foreign_keys=[assigned_worker_id])
    executions = db.relationship("JobExecution", back_populates="job", cascade="all, delete-orphan")

    def transition_to(self, new_state: str, reason: str | None = None) -> None:
        """Validate and apply a state machine transition."""
        if new_state == self.status:
            return
        allowed = ALLOWED_TRANSITIONS.get(self.status, frozenset())
        if new_state not in allowed:
            raise ValueError(f"Invalid job state transition: {self.status} -> {new_state}")
        now = datetime.now(timezone.utc)
        self.status = new_state
        self.updated_at = now
        if new_state in ("READY", "QUEUED") and self.ready_at is None:
            self.ready_at = now
        elif new_state == "RESERVED":
            self.reserved_at = now
        elif new_state == "RUNNING":
            self.started_at = now
        elif new_state in TERMINAL_JOB_STATES:
            self.completed_at = now
        if reason:
            self.error_reason = reason

    def to_dict(self) -> dict[str, object]:
        try:
            params = json.loads(self.parameters_json or "{}")
        except json.JSONDecodeError:
            params = {}
        return {
            "id": self.id,
            "domain": "REAL",
            "name": self.name,
            "workload_type": self.workload_type,
            "image": self.image,
            "image_digest": self.image_digest,
            "parameters": params,
            "cpu_limit": self.cpu_limit,
            "memory_limit_mb": self.memory_limit_mb,
            "execution_time_estimate": self.execution_time_estimate,
            "deadline_at": self.deadline_at.isoformat() if self.deadline_at else None,
            "deadline_policy": self.deadline_policy,
            "priority": self.priority,
            "profit": self.profit,
            "network_policy": self.network_policy,
            "retry_limit": self.retry_limit,
            "retry_count": self.retry_count,
            "require_docker": bool(self.require_docker),
            "workflow_id": self.workflow_id,
            "status": self.status,
            "assigned_worker_id": self.assigned_worker_id,
            "assigned_worker_name": self.worker.name if self.worker else None,
            "error_reason": self.error_reason,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "ready_at": self.ready_at.isoformat() if self.ready_at else None,
            "reserved_at": self.reserved_at.isoformat() if self.reserved_at else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


class JobDependency(db.Model):
    """Directed DAG dependency edge: parent_job_id must SUCCEED before child_job_id."""

    __tablename__ = "job_dependencies"
    __table_args__ = (
        db.UniqueConstraint("parent_job_id", "child_job_id", name="uq_job_dep_edge"),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    parent_job_id = db.Column(
        db.Integer, db.ForeignKey("execution_jobs.id", ondelete="CASCADE"), nullable=False
    )
    child_job_id = db.Column(
        db.Integer, db.ForeignKey("execution_jobs.id", ondelete="CASCADE"), nullable=False
    )


class WorkerReservation(db.Model):
    """Atomic CPU/RAM reservation held while a real job executes on a worker."""

    __tablename__ = "worker_reservations"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    worker_id = db.Column(
        db.Integer, db.ForeignKey("virtual_machines.vm_id", ondelete="CASCADE"), nullable=False
    )
    job_id = db.Column(
        db.Integer, db.ForeignKey("execution_jobs.id", ondelete="CASCADE"), nullable=False
    )
    attempt_id = db.Column(db.String(64), nullable=False, unique=True)
    cpu_reserved = db.Column(db.Float, nullable=False)
    ram_reserved_mb = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(16), nullable=False, default="active")
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    released_at = db.Column(db.DateTime, nullable=True)


class JobExecution(db.Model):
    """Per-attempt execution audit record with real measurements and provenance."""

    __tablename__ = "job_executions"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    attempt_id = db.Column(db.String(64), nullable=False, unique=True)
    job_id = db.Column(
        db.Integer, db.ForeignKey("execution_jobs.id", ondelete="CASCADE"), nullable=False
    )
    worker_id = db.Column(
        db.Integer, db.ForeignKey("virtual_machines.vm_id", ondelete="SET NULL"), nullable=True
    )
    attempt_number = db.Column(db.Integer, nullable=False, default=1)
    execution_mode = db.Column(db.String(32), nullable=False, default="docker_container")
    image_digest = db.Column(db.String(256), nullable=True)
    algorithm_used = db.Column(db.String(64), nullable=True)
    placement_strategy = db.Column(db.String(64), nullable=True)
    decision_reason = db.Column(db.Text, nullable=True)
    estimate_used_sec = db.Column(db.Float, nullable=True)
    estimate_source = db.Column(db.String(64), nullable=True)
    status = db.Column(db.String(32), nullable=False, default="DISPATCHING")
    exit_code = db.Column(db.Integer, nullable=True)
    queue_wait_sec = db.Column(db.Float, nullable=True)
    wall_runtime_sec = db.Column(db.Float, nullable=True)
    cpu_peak_pct = db.Column(db.Float, nullable=True)
    ram_peak_mb = db.Column(db.Float, nullable=True)
    ram_peak_pct = db.Column(db.Float, nullable=True)
    telemetry_source = db.Column(db.String(64), nullable=False, default="unavailable")
    logs = db.Column(db.Text, nullable=True)
    result_json = db.Column(db.Text, nullable=True)
    artifacts_json = db.Column(db.Text, nullable=True)
    error_message = db.Column(db.Text, nullable=True)
    submitted_at = db.Column(db.DateTime, nullable=True)
    ready_at = db.Column(db.DateTime, nullable=True)
    reserved_at = db.Column(db.DateTime, nullable=True)
    started_at = db.Column(db.DateTime, nullable=True)
    finished_at = db.Column(db.DateTime, nullable=True)

    job = db.relationship("ExecutionJob", back_populates="executions")
    worker = db.relationship("VirtualMachine")

    def to_dict(self) -> dict[str, object]:
        result_obj = None
        artifacts = []
        if self.result_json:
            try:
                result_obj = json.loads(self.result_json)
            except json.JSONDecodeError:
                pass
        if self.artifacts_json:
            try:
                artifacts = json.loads(self.artifacts_json)
            except json.JSONDecodeError:
                pass
        return {
            "id": self.id,
            "attempt_id": self.attempt_id,
            "job_id": self.job_id,
            "worker_id": self.worker_id,
            "worker_name": self.worker.name if self.worker else None,
            "attempt_number": self.attempt_number,
            "execution_mode": self.execution_mode,
            "image_digest": self.image_digest,
            "algorithm_used": self.algorithm_used,
            "placement_strategy": self.placement_strategy,
            "decision_reason": self.decision_reason,
            "estimate_used_sec": self.estimate_used_sec,
            "estimate_source": self.estimate_source,
            "status": self.status,
            "exit_code": self.exit_code,
            "queue_wait_sec": self.queue_wait_sec,
            "wall_runtime_sec": self.wall_runtime_sec,
            "cpu_peak_pct": self.cpu_peak_pct,
            "ram_peak_mb": self.ram_peak_mb,
            "ram_peak_pct": self.ram_peak_pct,
            "telemetry_source": self.telemetry_source,
            "logs": self.logs,
            "result": result_obj,
            "artifacts": artifacts,
            "error_message": self.error_message,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
        }


class RuntimeObservation(db.Model):
    """Historical real successful execution sample used by the median/EMA estimator."""

    __tablename__ = "runtime_observations"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    workload_type = db.Column(db.String(64), nullable=False, index=True)
    image_digest = db.Column(db.String(256), nullable=True)
    worker_profile = db.Column(db.String(120), nullable=False, default="default")
    cpu_limit = db.Column(db.Float, nullable=False)
    memory_limit_mb = db.Column(db.Integer, nullable=False)
    actual_runtime_sec = db.Column(db.Float, nullable=False)
    estimated_runtime_sec = db.Column(db.Float, nullable=True)
    estimate_source = db.Column(db.String(64), nullable=True)
    cpu_peak_pct = db.Column(db.Float, nullable=True)
    ram_peak_mb = db.Column(db.Float, nullable=True)
    telemetry_source = db.Column(db.String(64), nullable=False, default="unavailable")
    observed_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))


class SchedulerDecision(db.Model):
    """Audit log of real scheduler ordering and worker placement decisions."""

    __tablename__ = "scheduler_decisions"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    job_id = db.Column(
        db.Integer, db.ForeignKey("execution_jobs.id", ondelete="CASCADE"), nullable=False
    )
    algorithm = db.Column(db.String(64), nullable=False)
    placement_strategy = db.Column(db.String(64), nullable=False)
    order_rank = db.Column(db.Integer, nullable=False, default=0)
    selected_worker_id = db.Column(
        db.Integer, db.ForeignKey("virtual_machines.vm_id", ondelete="SET NULL"), nullable=True
    )
    candidates_json = db.Column(db.Text, nullable=False, default="[]")
    estimate_used_sec = db.Column(db.Float, nullable=True)
    estimate_source = db.Column(db.String(64), nullable=True)
    decision_timestamp = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, object]:
        try:
            candidates = json.loads(self.candidates_json or "[]")
        except json.JSONDecodeError:
            candidates = []
        return {
            "id": self.id,
            "job_id": self.job_id,
            "algorithm": self.algorithm,
            "placement_strategy": self.placement_strategy,
            "order_rank": self.order_rank,
            "selected_worker_id": self.selected_worker_id,
            "candidates": candidates,
            "estimate_used_sec": self.estimate_used_sec,
            "estimate_source": self.estimate_source,
            "decision_timestamp": self.decision_timestamp.isoformat() if self.decision_timestamp else None,
        }


class TraceDataset(db.Model):
    """SIMULATION-ONLY metadata and normalized subset of imported public cloud traces."""

    __tablename__ = "trace_datasets"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(140), nullable=False)
    source_name = db.Column(db.String(64), nullable=False)  # borg | alibaba | azure
    release_version = db.Column(db.String(64), nullable=True)
    rows_read = db.Column(db.Integer, nullable=False, default=0)
    rows_accepted = db.Column(db.Integer, nullable=False, default=0)
    rows_skipped = db.Column(db.Integer, nullable=False, default=0)
    missing_fields_json = db.Column(db.Text, nullable=False, default="{}")
    mapping_assumptions = db.Column(db.Text, nullable=True)
    records_json = db.Column(db.Text, nullable=False, default="[]")
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))

    def to_dict(self, include_records: bool = False) -> dict[str, object]:
        try:
            missing = json.loads(self.missing_fields_json or "{}")
        except json.JSONDecodeError:
            missing = {}
        data: dict[str, object] = {
            "id": self.id,
            "domain": "SIMULATION",
            "source_label": "SIMULATION · TRACE REPLAY",
            "name": self.name,
            "source_name": self.source_name,
            "release_version": self.release_version,
            "rows_read": self.rows_read,
            "rows_accepted": self.rows_accepted,
            "rows_skipped": self.rows_skipped,
            "missing_fields": missing,
            "mapping_assumptions": self.mapping_assumptions,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_records:
            try:
                data["records"] = json.loads(self.records_json or "[]")
            except json.JSONDecodeError:
                data["records"] = []
        return data
