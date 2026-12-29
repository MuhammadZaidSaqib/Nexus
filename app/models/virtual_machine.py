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

    # Optional backend extension fields (safe defaults preserve all simulated VMs)
    backend_type = db.Column(db.String(32), nullable=False, default="simulated")
    vmware_vm_id = db.Column(db.String(512), nullable=True)
    guest_os = db.Column(db.String(120), nullable=True)
    registration_status = db.Column(db.String(32), nullable=False, default="registered")
    connection_status = db.Column(db.String(32), nullable=False, default="simulated")
    power_state = db.Column(db.String(32), nullable=False, default="powered_on")
    scheduling_enabled = db.Column(db.Boolean, nullable=False, default=True)
    agent_url = db.Column(db.String(256), nullable=True)
    last_heartbeat = db.Column(db.DateTime, nullable=True)
    last_metrics_json = db.Column(db.Text, nullable=True)

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    scheduling_results = db.relationship(
        "SchedulingResult",
        back_populates="virtual_machine",
    )
    vmware_jobs = db.relationship(
        "VMwareJob",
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
            "backend_type": self.backend_type or "simulated",
            "vmware_vm_id": self.vmware_vm_id,
            "guest_os": self.guest_os,
            "registration_status": self.registration_status or "registered",
            "connection_status": self.connection_status or "simulated",
            "power_state": self.power_state or "powered_on",
            "scheduling_enabled": bool(
                True if self.scheduling_enabled is None else self.scheduling_enabled
            ),
            "agent_url": self.agent_url,
            "last_heartbeat": (
                self.last_heartbeat.isoformat() if self.last_heartbeat else None
            ),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
