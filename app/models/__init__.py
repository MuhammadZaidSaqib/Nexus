"""SQLAlchemy database initialization and model exports."""

from typing import Any
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event
from sqlalchemy.engine import Engine

db = SQLAlchemy()


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection: Any, _connection_record: Any) -> None:
    """Ensure SQLite enforces foreign key constraints on every connection."""
    module_name = type(dbapi_connection).__module__
    if "sqlite" in module_name:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


from app.models.experiment import Experiment  # noqa: E402
from app.models.real_execution import (  # noqa: E402
    ExecutionJob,
    JobDependency,
    JobExecution,
    RuntimeObservation,
    SchedulerDecision,
    TraceDataset,
    WorkerReservation,
)
from app.models.schedule import SchedulingResult, SchedulingRun  # noqa: E402
from app.models.task import Task  # noqa: E402
from app.models.virtual_machine import VirtualMachine  # noqa: E402
from app.models.vmware_job import VMwareJob  # noqa: E402

__all__ = [
    "db",
    "Task",
    "VirtualMachine",
    "SchedulingRun",
    "SchedulingResult",
    "Experiment",
    "VMwareJob",
    "ExecutionJob",
    "JobDependency",
    "JobExecution",
    "RuntimeObservation",
    "SchedulerDecision",
    "TraceDataset",
    "WorkerReservation",
]
