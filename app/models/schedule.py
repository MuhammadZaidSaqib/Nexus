"""Scheduling Run and Scheduling Result SQLAlchemy models."""

from datetime import datetime, timezone
from app.models import db


class SchedulingRun(db.Model):
    """Stores aggregate metadata and metrics for a single scheduling simulation run."""

    __tablename__ = "scheduling_runs"

    run_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    algorithm_name = db.Column(db.String(64), nullable=False)
    execution_model = db.Column(db.String(32), nullable=False, default="sequential")
    total_tasks = db.Column(db.Integer, nullable=False, default=0)
    scheduled_tasks = db.Column(db.Integer, nullable=False, default=0)
    rejected_tasks = db.Column(db.Integer, nullable=False, default=0)
    deadline_violations = db.Column(db.Integer, nullable=False, default=0)
    cpu_utilization = db.Column(db.Float, nullable=False, default=0.0)
    ram_utilization = db.Column(db.Float, nullable=False, default=0.0)
    total_cost = db.Column(db.Float, nullable=False, default=0.0)
    makespan = db.Column(db.Float, nullable=False, default=0.0)
    algorithm_runtime_ms = db.Column(db.Float, nullable=False, default=0.0)
    is_sample = db.Column(db.Boolean, nullable=False, default=False)
    experiment_id = db.Column(
        db.Integer,
        db.ForeignKey("experiments.experiment_id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    experiment = db.relationship("Experiment", back_populates="scheduling_runs")
    results = db.relationship(
        "SchedulingResult",
        back_populates="run",
        cascade="all, delete-orphan",
    )

    def to_dict(self) -> dict[str, object]:
        """Serialize run summary metrics into a JSON-compatible dictionary."""
        return {
            "run_id": self.run_id,
            "algorithm_name": self.algorithm_name,
            "execution_model": self.execution_model,
            "total_tasks": self.total_tasks,
            "scheduled_tasks": self.scheduled_tasks,
            "rejected_tasks": self.rejected_tasks,
            "deadline_violations": self.deadline_violations,
            "cpu_utilization": self.cpu_utilization,
            "ram_utilization": self.ram_utilization,
            "total_cost": self.total_cost,
            "makespan": self.makespan,
            "algorithm_runtime_ms": self.algorithm_runtime_ms,
            "is_sample": self.is_sample,
            "experiment_id": self.experiment_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class SchedulingResult(db.Model):
    """Stores per-task allocation outcomes produced by a scheduling run."""

    __tablename__ = "scheduling_results"

    result_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    run_id = db.Column(
        db.Integer,
        db.ForeignKey("scheduling_runs.run_id", ondelete="CASCADE"),
        nullable=False,
    )
    algorithm_name = db.Column(db.String(64), nullable=False)
    task_id = db.Column(
        db.Integer,
        db.ForeignKey("tasks.task_id", ondelete="CASCADE"),
        nullable=False,
    )
    allocated_vm_id = db.Column(
        db.Integer,
        db.ForeignKey("virtual_machines.vm_id", ondelete="SET NULL"),
        nullable=True,
    )
    start_time = db.Column(db.Float, nullable=True)
    finish_time = db.Column(db.Float, nullable=True)
    completion_status = db.Column(db.String(32), nullable=False)
    deadline_met = db.Column(db.Boolean, nullable=True)
    cpu_utilization = db.Column(db.Float, nullable=False, default=0.0)
    ram_utilization = db.Column(db.Float, nullable=False, default=0.0)
    execution_cost = db.Column(db.Float, nullable=False, default=0.0)

    run = db.relationship("SchedulingRun", back_populates="results")
    task = db.relationship("Task", back_populates="scheduling_results")
    virtual_machine = db.relationship(
        "VirtualMachine",
        back_populates="scheduling_results",
    )

    def to_dict(self) -> dict[str, object]:
        """Serialize individual allocation decision into a JSON-compatible dictionary."""
        return {
            "result_id": self.result_id,
            "run_id": self.run_id,
            "algorithm_name": self.algorithm_name,
            "task_id": self.task_id,
            "allocated_vm_id": self.allocated_vm_id,
            "start_time": self.start_time,
            "finish_time": self.finish_time,
            "completion_status": self.completion_status,
            "deadline_met": self.deadline_met,
            "cpu_utilization": self.cpu_utilization,
            "ram_utilization": self.ram_utilization,
            "execution_cost": self.execution_cost,
        }
