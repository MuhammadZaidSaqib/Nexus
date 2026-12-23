"""Task CRUD, generation, import, and query service."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from app.models import Task, db
from simulator.task_generator import (
    TaskValidationError,
    generate_tasks,
    parse_tasks_from_csv,
    parse_tasks_from_json,
    validate_task_payload,
)


def list_tasks(
    status: str | None = None,
    priority: int | None = None,
    search: str | None = None,
) -> list[Task]:
    """Retrieve tasks filtered by optional status, priority, and name query."""
    query = Task.query
    if status:
        query = query.filter(Task.status == status.strip().lower())
    if priority is not None:
        query = query.filter(Task.priority == priority)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(Task.name.ilike(term))
    return query.order_by(Task.task_id.asc()).all()


def get_task(task_id: int) -> Task | None:
    """Return a task by primary key."""
    return db.session.get(Task, task_id)


def create_task(payload: dict[str, Any]) -> Task:
    """Validate and persist a new Task record."""
    cleaned = validate_task_payload(payload, partial=False)
    task = Task(**cleaned)
    db.session.add(task)
    db.session.commit()
    return task


def update_task(task_id: int, payload: dict[str, Any]) -> Task | None:
    """Validate and update an existing Task record."""
    task = get_task(task_id)
    if task is None:
        return None

    cleaned = validate_task_payload(payload, partial=True)
    merged_deadline = cleaned.get("deadline", task.deadline)
    merged_arrival = cleaned.get("arrival_time", task.arrival_time)
    if merged_deadline < merged_arrival:
        raise TaskValidationError("deadline cannot be earlier than arrival_time.")

    for key, value in cleaned.items():
        setattr(task, key, value)

    db.session.commit()
    return task


def delete_task(task_id: int) -> bool:
    """Delete a task by ID. Returns True if deleted, False if not found."""
    task = get_task(task_id)
    if task is None:
        return False
    db.session.delete(task)
    db.session.commit()
    return True


def clear_all_tasks() -> int:
    """Delete all tasks and return the count removed."""
    deleted = Task.query.delete()
    db.session.commit()
    return int(deleted)


def generate_and_store_tasks(
    count: int = 10,
    pattern: str = "mixed",
    seed: int = 42,
    replace_existing: bool = False,
) -> list[Task]:
    """Generate reproducible tasks and persist them in SQLite."""
    generated = generate_tasks(count=count, pattern=pattern, seed=seed)
    if replace_existing:
        Task.query.delete()

    created_objects = [Task(**item) for item in generated]
    db.session.add_all(created_objects)
    db.session.commit()
    return created_objects


def import_tasks_dataset(
    raw_content: str,
    fmt: str = "json",
    replace_existing: bool = False,
) -> list[Task]:
    """Parse JSON or CSV task dataset and store validated records."""
    normalized_fmt = fmt.strip().lower()
    if normalized_fmt == "json":
        parsed = parse_tasks_from_json(raw_content)
    elif normalized_fmt == "csv":
        parsed = parse_tasks_from_csv(raw_content)
    else:
        raise TaskValidationError("Format must be 'json' or 'csv'.")

    if replace_existing:
        Task.query.delete()

    created_objects = [Task(**item) for item in parsed]
    db.session.add_all(created_objects)
    db.session.commit()
    return created_objects


def seed_sample_tasks(replace_existing: bool = False) -> list[Task]:
    """Load datasets/sample_tasks.json into the database."""
    sample_path = Path(__file__).resolve().parent.parent.parent / "datasets" / "sample_tasks.json"
    raw = sample_path.read_text(encoding="utf-8")
    return import_tasks_dataset(raw, fmt="json", replace_existing=replace_existing)
