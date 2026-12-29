"""Safe idempotent SQLite schema migration helper for NEXUS Cloud."""

from __future__ import annotations

from sqlalchemy import inspect, text
from app.models import db

# Columns added to virtual_machines for optional VMware backend integration.
_VM_EXTENSION_COLUMNS: dict[str, str] = {
    "backend_type": "VARCHAR(32) NOT NULL DEFAULT 'simulated'",
    "vmware_vm_id": "VARCHAR(512)",
    "guest_os": "VARCHAR(120)",
    "registration_status": "VARCHAR(32) NOT NULL DEFAULT 'registered'",
    "connection_status": "VARCHAR(32) NOT NULL DEFAULT 'simulated'",
    "power_state": "VARCHAR(32) NOT NULL DEFAULT 'powered_on'",
    "scheduling_enabled": "BOOLEAN NOT NULL DEFAULT 1",
    "agent_url": "VARCHAR(256)",
    "last_heartbeat": "DATETIME",
    "last_metrics_json": "TEXT",
}


def ensure_schema_migrations() -> list[str]:
    """Ensure newly added columns exist on existing SQLite databases.

    Preserves all existing rows and tables. Returns a list of column names
    added during this call.
    """
    inspector = inspect(db.engine)
    added: list[str] = []

    if "virtual_machines" in inspector.get_table_names():
        existing_cols = {col["name"] for col in inspector.get_columns("virtual_machines")}
        for col_name, col_ddl in _VM_EXTENSION_COLUMNS.items():
            if col_name not in existing_cols:
                db.session.execute(
                    text(f"ALTER TABLE virtual_machines ADD COLUMN {col_name} {col_ddl}")
                )
                added.append(f"virtual_machines.{col_name}")
        if added:
            db.session.commit()

    return added
