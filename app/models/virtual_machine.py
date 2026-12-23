"""Virtual Machine SQLAlchemy model."""

from datetime import datetime, timezone
from app.models import db


class VirtualMachine(db.Model):
    """Represents a simulated Virtual Machine with CPU, RAM, speed, and cost rate."""

    __tablename__ = "virtual_machines"

    vm_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(120), nullable=False, unique=True)
    total_cpu = db.Column(db.Integer, nullable=False)
    available_cpu = db.Column(db.Integer, nullable=False)
    total_ram = db.Column(db.Integer, nullable=False)
    available_ram = db.Column(db.Integer, nullable=False)
    processing_speed = db.Column(db.Float, nullable=False, default=1.0)
    cost_per_unit = db.Column(db.Float, nullable=False, default=1.0)
    status = db.Column(db.String(32), nullable=False, default="available")
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    scheduling_results = db.relationship(
        "SchedulingResult",
        back_populates="virtual_machine",
    )

    def to_dict(self) -> dict[str, object]:
        """Serialize virtual machine fields into a JSON-compatible dictionary."""
        return {
            "vm_id": self.vm_id,
            "name": self.name,
            "total_cpu": self.total_cpu,
            "available_cpu": self.available_cpu,
            "total_ram": self.total_ram,
            "available_ram": self.available_ram,
            "processing_speed": self.processing_speed,
            "cost_per_unit": self.cost_per_unit,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
