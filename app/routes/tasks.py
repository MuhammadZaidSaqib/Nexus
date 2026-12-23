"""Task management web page and REST API routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template, request
from flask.typing import ResponseReturnValue
from app.services import task_service
from simulator.task_generator import PRESET_WORKLOAD_SIZES, WORKLOAD_PATTERNS, TaskValidationError

tasks_bp = Blueprint("tasks", __name__)


@tasks_bp.get("/tasks")
def tasks_page() -> ResponseReturnValue:
    """Render the Tasks management UI page."""
    return render_template(
        "tasks.html",
        active_page="tasks",
        patterns=sorted(WORKLOAD_PATTERNS),
        preset_sizes=PRESET_WORKLOAD_SIZES,
    )


@tasks_bp.get("/api/tasks")
def api_list_tasks() -> ResponseReturnValue:
    """Return tasks filtered by optional status, priority, and search."""
    status = request.args.get("status")
    search = request.args.get("search")
    priority_raw = request.args.get("priority")
    priority: int | None = None
    if priority_raw not in (None, ""):
        try:
            priority = int(priority_raw)
        except ValueError:
            return jsonify({"status": "error", "message": "priority filter must be an integer."}), 400

    tasks = task_service.list_tasks(status=status, priority=priority, search=search)
    return jsonify({"status": "success", "data": [t.to_dict() for t in tasks]}), 200


@tasks_bp.post("/api/tasks")
def api_create_task() -> ResponseReturnValue:
    """Create a new task from JSON payload."""
    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify({"status": "error", "message": "Request body must be valid JSON."}), 400
    try:
        task = task_service.create_task(payload)
    except TaskValidationError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400
    return jsonify({"status": "success", "data": task.to_dict()}), 201


@tasks_bp.put("/api/tasks/<int:task_id>")
def api_update_task(task_id: int) -> ResponseReturnValue:
    """Update an existing task by ID."""
    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify({"status": "error", "message": "Request body must be valid JSON."}), 400
    try:
        task = task_service.update_task(task_id, payload)
    except TaskValidationError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400
    if task is None:
        return jsonify({"status": "error", "message": f"Task {task_id} not found."}), 404
    return jsonify({"status": "success", "data": task.to_dict()}), 200


@tasks_bp.delete("/api/tasks/<int:task_id>")
def api_delete_task(task_id: int) -> ResponseReturnValue:
    """Delete a task by ID."""
    deleted = task_service.delete_task(task_id)
    if not deleted:
        return jsonify({"status": "error", "message": f"Task {task_id} not found."}), 404
    return jsonify({"status": "success", "message": f"Task {task_id} deleted."}), 200


@tasks_bp.delete("/api/tasks")
def api_clear_tasks() -> ResponseReturnValue:
    """Clear all tasks from the database."""
    count = task_service.clear_all_tasks()
    return jsonify({"status": "success", "deleted": count}), 200


@tasks_bp.post("/api/tasks/generate")
def api_generate_tasks() -> ResponseReturnValue:
    """Generate reproducible random tasks for a chosen size, pattern, and seed."""
    payload = request.get_json(silent=True) or {}
    try:
        count = int(payload.get("count", 10))
        seed = int(payload.get("seed", 42))
    except (TypeError, ValueError):
        return jsonify({"status": "error", "message": "count and seed must be integers."}), 400

    pattern = str(payload.get("pattern", "mixed"))
    replace_existing = bool(payload.get("replace_existing", False))

    try:
        created = task_service.generate_and_store_tasks(
            count=count,
            pattern=pattern,
            seed=seed,
            replace_existing=replace_existing,
        )
    except TaskValidationError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400

    return (
        jsonify(
            {
                "status": "success",
                "count": len(created),
                "data": [t.to_dict() for t in created],
            }
        ),
        201,
    )


@tasks_bp.post("/api/tasks/import")
def api_import_tasks() -> ResponseReturnValue:
    """Import tasks from uploaded file or JSON/CSV text payload."""
    replace_existing = False
    fmt = "json"
    raw_content = ""

    if "file" in request.files:
        uploaded = request.files["file"]
        filename = (uploaded.filename or "").lower()
        fmt = "csv" if filename.endswith(".csv") else "json"
        raw_content = uploaded.read().decode("utf-8", errors="replace")
        replace_existing = request.form.get("replace_existing", "false").lower() == "true"
    else:
        payload = request.get_json(silent=True)
        if payload is None:
            return jsonify({"status": "error", "message": "Provide a file upload or JSON payload."}), 400
        if "sample" in payload and payload["sample"]:
            replace_existing = bool(payload.get("replace_existing", False))
            created = task_service.seed_sample_tasks(replace_existing=replace_existing)
            return (
                jsonify({"status": "success", "count": len(created), "data": [t.to_dict() for t in created]}),
                201,
            )
        fmt = str(payload.get("format", "json"))
        raw_content = str(payload.get("content", ""))
        replace_existing = bool(payload.get("replace_existing", False))

    try:
        created = task_service.import_tasks_dataset(
            raw_content=raw_content,
            fmt=fmt,
            replace_existing=replace_existing,
        )
    except TaskValidationError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400

    return (
        jsonify(
            {
                "status": "success",
                "count": len(created),
                "data": [t.to_dict() for t in created],
            }
        ),
        201,
    )
