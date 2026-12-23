"""Experiment metadata SQLAlchemy model."""

from datetime import datetime, timezone
from app.models import db


class Experiment(db.Model):
    """Stores reproducible experiment configuration metadata."""

    __tablename__ = "experiments"

    experiment_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(120), nullable=False)
    workload_pattern = db.Column(db.String(64), nullable=False, default="mixed")
    workload_size = db.Column(db.Integer, nullable=False, default=0)
    random_seed = db.Column(db.Integer, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    scheduling_runs = db.relationship(
        "SchedulingRun",
        back_populates="experiment",
    )

    def to_dict(self) -> dict[str, object]:
        """Serialize experiment metadata into a JSON-compatible dictionary."""
        return {
            "experiment_id": self.experiment_id,
            "name": self.name,
            "workload_pattern": self.workload_pattern,
            "workload_size": self.workload_size,
            "random_seed": self.random_seed,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
