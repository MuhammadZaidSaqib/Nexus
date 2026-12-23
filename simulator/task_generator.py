"""Reproducible task dataset generation, validation, and CSV/JSON import."""

from __future__ import annotations

import csv
import io
import json
import random
from typing import Any

VALID_TASK_STATUSES = {"pending", "scheduled", "running", "completed", "rejected"}

WORKLOAD_PATTERNS = {
    "uniform",
    "random",
    "clustered_deadlines",
    "tight_deadlines",
    "relaxed_deadlines",
    "high_priority",
    "cpu_intensive",
    "ram_intensive",
    "mixed",
}

PRESET_WORKLOAD_SIZES = (10, 50, 100, 500, 1000)


class TaskValidationError(ValueError):
    """Raised when task attributes fail domain or resource validation."""


def _parse_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool):
        raise TaskValidationError(f"{field_name} must be an integer, not a boolean.")
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise TaskValidationError(f"{field_name} must be a valid integer.") from exc
    if isinstance(value, float) and not value.is_integer():
        raise TaskValidationError(f"{field_name} must be an integer.")
    return parsed


def validate_task_payload(payload: dict[str, Any], partial: bool = False) -> dict[str, Any]:
    """Validate and normalize a task dictionary.

    Raises TaskValidationError if any required field is missing or invalid.
    """
    if not isinstance(payload, dict):
        raise TaskValidationError("Task payload must be a JSON object.")

    required = ("name", "cpu_required", "ram_required", "execution_time", "deadline")
    if not partial:
        for field in required:
            if field not in payload or payload[field] is None or payload[field] == "":
                raise TaskValidationError(f"Missing required field: {field}.")

    cleaned: dict[str, Any] = {}

    if "name" in payload:
        name = str(payload["name"]).strip()
        if not name:
            raise TaskValidationError("Task name cannot be empty.")
        if len(name) > 120:
            raise TaskValidationError("Task name cannot exceed 120 characters.")
        cleaned["name"] = name

    if "cpu_required" in payload:
        cpu = _parse_int(payload["cpu_required"], "cpu_required")
        if cpu < 1:
            raise TaskValidationError("cpu_required must be at least 1 core.")
        cleaned["cpu_required"] = cpu

    if "ram_required" in payload:
        ram = _parse_int(payload["ram_required"], "ram_required")
        if ram < 1:
            raise TaskValidationError("ram_required must be at least 1 GB.")
        cleaned["ram_required"] = ram

    if "execution_time" in payload:
        exec_time = _parse_int(payload["execution_time"], "execution_time")
        if exec_time < 1:
            raise TaskValidationError("execution_time must be at least 1 time unit.")
        cleaned["execution_time"] = exec_time

    if "arrival_time" in payload:
        arrival = _parse_int(payload["arrival_time"], "arrival_time")
        if arrival < 0:
            raise TaskValidationError("arrival_time cannot be negative.")
        cleaned["arrival_time"] = arrival
    elif not partial:
        cleaned["arrival_time"] = 0

    if "deadline" in payload:
        deadline = _parse_int(payload["deadline"], "deadline")
        if deadline < 1:
            raise TaskValidationError("deadline must be at least 1.")
        cleaned["deadline"] = deadline

    if "deadline" in cleaned and "arrival_time" in cleaned:
        if cleaned["deadline"] < cleaned["arrival_time"]:
            raise TaskValidationError("deadline cannot be earlier than arrival_time.")

    if "priority" in payload:
        priority = _parse_int(payload["priority"], "priority")
        if priority < 1 or priority > 10:
            raise TaskValidationError("priority must be between 1 and 10.")
        cleaned["priority"] = priority
    elif not partial:
        cleaned["priority"] = 3

    if "profit" in payload:
        profit = _parse_int(payload["profit"], "profit")
        if profit < 0:
            raise TaskValidationError("profit cannot be negative.")
        cleaned["profit"] = profit
    elif not partial:
        cleaned["profit"] = 10

    if "status" in payload:
        status = str(payload["status"]).strip().lower()
        if status not in VALID_TASK_STATUSES:
            raise TaskValidationError(
                f"Invalid status '{status}'. Must be one of: {sorted(VALID_TASK_STATUSES)}."
            )
        cleaned["status"] = status
    elif not partial:
        cleaned["status"] = "pending"

    return cleaned


def generate_tasks(
    count: int = 10,
    pattern: str = "mixed",
    seed: int = 42,
    name_prefix: str = "Task",
) -> list[dict[str, Any]]:
    """Generate a reproducible list of validated task dictionaries.

    Identical (count, pattern, seed, name_prefix) inputs always produce
    identical task sequences.
    """
    if count < 1 or count > 5000:
        raise TaskValidationError("count must be between 1 and 5000.")
    normalized_pattern = pattern.strip().lower()
    if normalized_pattern not in WORKLOAD_PATTERNS:
        raise TaskValidationError(
            f"Unsupported workload pattern '{pattern}'. "
            f"Choose from: {sorted(WORKLOAD_PATTERNS)}."
        )

    rng = random.Random(seed)
    tasks: list[dict[str, Any]] = []
    cluster_anchors = [12, 24, 36, 48]

    for idx in range(1, count + 1):
        arrival_time = rng.randint(0, max(2, count // 10))

        if normalized_pattern == "uniform":
            cpu_required = 2
            ram_required = 4
            execution_time = 5
            priority = 3
            deadline = arrival_time + execution_time + 8
        elif normalized_pattern == "cpu_intensive":
            cpu_required = rng.randint(4, 8)
            ram_required = rng.randint(1, 4)
            execution_time = rng.randint(4, 14)
            priority = rng.randint(1, 5)
            deadline = arrival_time + execution_time + rng.randint(3, 15)
        elif normalized_pattern == "ram_intensive":
            cpu_required = rng.randint(1, 3)
            ram_required = rng.randint(8, 16)
            execution_time = rng.randint(4, 14)
            priority = rng.randint(1, 5)
            deadline = arrival_time + execution_time + rng.randint(3, 15)
        elif normalized_pattern == "tight_deadlines":
            cpu_required = rng.randint(1, 4)
            ram_required = rng.randint(2, 8)
            execution_time = rng.randint(3, 10)
            priority = rng.randint(2, 5)
            # Tight slack forces contention and deadline tradeoffs
            deadline = arrival_time + execution_time + rng.randint(0, 3)
        elif normalized_pattern == "relaxed_deadlines":
            cpu_required = rng.randint(1, 4)
            ram_required = rng.randint(1, 8)
            execution_time = rng.randint(2, 10)
            priority = rng.randint(1, 5)
            deadline = arrival_time + execution_time + rng.randint(15, 45)
        elif normalized_pattern == "clustered_deadlines":
            cpu_required = rng.randint(1, 4)
            ram_required = rng.randint(2, 8)
            execution_time = rng.randint(2, 8)
            priority = rng.randint(1, 5)
            anchor = cluster_anchors[(idx - 1) % len(cluster_anchors)]
            deadline = max(arrival_time + execution_time, anchor + rng.randint(0, 3))
        elif normalized_pattern == "high_priority":
            cpu_required = rng.randint(1, 6)
            ram_required = rng.randint(2, 10)
            execution_time = rng.randint(2, 12)
            priority = rng.randint(4, 10)
            deadline = arrival_time + execution_time + rng.randint(4, 20)
        elif normalized_pattern == "random":
            cpu_required = rng.randint(1, 8)
            ram_required = rng.randint(1, 16)
            execution_time = rng.randint(1, 20)
            priority = rng.randint(1, 5)
            deadline = arrival_time + execution_time + rng.randint(1, 25)
        else:  # mixed
            cpu_required = rng.randint(1, 6)
            ram_required = rng.randint(1, 12)
            execution_time = rng.randint(2, 12)
            priority = rng.randint(1, 5)
            deadline = arrival_time + execution_time + rng.randint(2, 20)

        profit = (cpu_required * 10) + (ram_required * 4) + (priority * 8)

        task_dict = validate_task_payload(
            {
                "name": f"{name_prefix}-{idx:03d}",
                "cpu_required": cpu_required,
                "ram_required": ram_required,
                "execution_time": execution_time,
                "deadline": deadline,
                "priority": priority,
                "profit": profit,
                "arrival_time": arrival_time,
                "status": "pending",
            }
        )
        tasks.append(task_dict)

    return tasks


def parse_tasks_from_json(raw_text: str) -> list[dict[str, Any]]:
    """Parse and validate a JSON array (or {'tasks': [...]}) of task payloads."""
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise TaskValidationError(f"Invalid JSON dataset: {exc.msg}") from exc

    if isinstance(parsed, dict) and "tasks" in parsed:
        items = parsed["tasks"]
    elif isinstance(parsed, list):
        items = parsed
    else:
        raise TaskValidationError("JSON dataset must be a list of tasks or {'tasks': [...]}.")

    if not items:
        raise TaskValidationError("Imported JSON dataset contains no tasks.")

    return [validate_task_payload(item) for item in items]


def parse_tasks_from_csv(raw_text: str) -> list[dict[str, Any]]:
    """Parse and validate tasks from CSV text with header columns."""
    stream = io.StringIO(raw_text.strip())
    reader = csv.DictReader(stream)
    if not reader.fieldnames:
        raise TaskValidationError("CSV dataset is missing a header row.")

    tasks: list[dict[str, Any]] = []
    for row_num, row in enumerate(reader, start=2):
        if not any(row.values()):
            continue
        try:
            tasks.append(validate_task_payload(dict(row)))
        except TaskValidationError as exc:
            raise TaskValidationError(f"CSV row {row_num}: {exc}") from exc

    if not tasks:
        raise TaskValidationError("Imported CSV dataset contains no task rows.")

    return tasks
