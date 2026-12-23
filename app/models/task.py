"""Task SQLAlchemy model."""

from datetime import datetime, timezone
from app.models import db


class Task(db.Model):
    """Represents a simulated computational task to be scheduled on a VM."""

    __tablename__ = "tasks"

    task_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(120), nullable=False)
    cpu_required = db.Column(db.Integer, nullable=False)
    ram_required = db.Column(db.Integer, nullable=False)
    execution_time = db.Column(db.Integer, nullable=False)
    deadline = db.Column(db.Integer, nullable=False)
    priority = db.Column(db.Integer, nullable=False, default=1)
    profit = db.Column(db.Integer, nullable=False, default=0)
    arrival_time = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(32), nullable=False, default="pending")
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    scheduling_results = db.relationship(
        "SchedulingResult",
        back_populates="task",
        cascade="all, delete-orphan",
    )

    def to_dict(self) -> dict[str, object]:
        """Serialize task fields into a JSON-compatible dictionary."""
        return {
            "task_id": self.task_id,
            "name": self.name,
            "cpu_required": self.cpu_required,
            "ram_required": self.ram_required,
            "execution_time": self.execution_time,
            "deadline": self.deadline,
            "priority": self.priority,
            "profit": self.profit,
            "arrival_time": self.arrival_time,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
