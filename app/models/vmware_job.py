"""SQLAlchemy model for real VMware workload job execution records."""

from datetime import datetime, timezone
import json
from app.models import db


class VMwareJob(db.Model):
    """Tracks dispatched controlled workloads executed on VMware guest agents."""

    __tablename__ = "vmware_jobs"

    job_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    task_id = db.Column(
        db.Integer,
        db.ForeignKey("tasks.task_id", ondelete="SET NULL"),
        nullable=True,
    )
    vm_id = db.Column(
        db.Integer,
        db.ForeignKey("virtual_machines.vm_id", ondelete="SET NULL"),
        nullable=True,
    )
    algorithm_used = db.Column(db.String(64), nullable=False, default="edf")
    workload_type = db.Column(db.String(64), nullable=False)
    payload_json = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(32), nullable=False, default="pending")
    isolation_mode = db.Column(db.String(64), nullable=True)
    execution_time_ms = db.Column(db.Float, nullable=True)
    exit_code = db.Column(db.Integer, nullable=True)
    logs = db.Column(db.Text, nullable=True)
    result_json = db.Column(db.Text, nullable=True)
    error_message = db.Column(db.Text, nullable=True)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    completed_at = db.Column(db.DateTime, nullable=True)

    task = db.relationship("Task")
    virtual_machine = db.relationship("VirtualMachine", back_populates="vmware_jobs")

    def to_dict(self) -> dict[str, object]:
        """Serialize job execution record for API/dashboard responses."""
        parsed_result = None
        if self.result_json:
            try:
                parsed_result = json.loads(self.result_json)
            except json.JSONDecodeError:
                parsed_result = None
        return {
            "job_id": self.job_id,
            "task_id": self.task_id,
            "vm_id": self.vm_id,
            "vm_name": self.virtual_machine.name if self.virtual_machine else None,
            "algorithm_used": self.algorithm_used,
            "workload_type": self.workload_type,
            "status": self.status,
            "isolation_mode": self.isolation_mode,
            "execution_time_ms": self.execution_time_ms,
            "exit_code": self.exit_code,
            "logs": self.logs,
            "result": parsed_result,
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }
