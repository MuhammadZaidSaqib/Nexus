"""REST API blueprint for optional VMware VM discovery, lifecycle, metrics, and jobs."""

from __future__ import annotations

from flask import Blueprint, jsonify, request
from flask.typing import ResponseReturnValue

from app.services import vmware_service
from simulator.backends.base import (
    VMBackendError,
    VMUnauthorizedError,
    VMwareAuthError,
    VMwareUnavailableError,
    VMwareUnreachableError,
)

vmware_bp = Blueprint("vmware", __name__)


@vmware_bp.get("/api/vmware/status")
def api_vmware_status() -> ResponseReturnValue:
    """Return VMware environment availability without exposing credentials."""
    return jsonify({"status": "success", "data": vmware_service.get_vmware_environment_status()}), 200


@vmware_bp.get("/api/vmware/discover")
def api_vmware_discover() -> ResponseReturnValue:
    """Discover candidate VMware VMs without auto-registering them."""
    try:
        vms = vmware_service.discover_vmware_vms()
    except VMwareUnavailableError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 503
    except VMBackendError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 502
    return jsonify({"status": "success", "data": vms}), 200


@vmware_bp.get("/api/vmware/vms")
def api_list_vmware_vms() -> ResponseReturnValue:
    """List explicitly registered VMware VMs."""
    return jsonify({"status": "success", "data": vmware_service.list_vmware_vms()}), 200


@vmware_bp.post("/api/vmware/register")
def api_register_vmware_vm() -> ResponseReturnValue:
    """Explicitly register and authorize a VMware VM."""
    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify({"status": "error", "message": "Request body must be valid JSON."}), 400
    try:
        vm = vmware_service.register_vmware_vm(payload)
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400
    return jsonify({"status": "success", "data": vmware_service.serialize_vmware_vm(vm)}), 201


@vmware_bp.get("/api/vmware/vms/<int:vm_id>")
def api_get_vmware_vm(vm_id: int) -> ResponseReturnValue:
    """Retrieve a registered VMware VM detail and its recent jobs."""
    try:
        vm = vmware_service._require_authorized_vmware_vm(vm_id)
    except LookupError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 404
    except VMUnauthorizedError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 403

    data = vmware_service.serialize_vmware_vm(vm)
    data["recent_jobs"] = [
        j.to_dict() for j in sorted(vm.vmware_jobs, key=lambda x: x.job_id, reverse=True)[:10]
    ]
    return jsonify({"status": "success", "data": data}), 200


@vmware_bp.put("/api/vmware/vms/<int:vm_id>")
def api_update_vmware_vm(vm_id: int) -> ResponseReturnValue:
    """Update a registered VMware VM (e.g. Guest Agent URL, name, CPU/RAM)."""
    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify({"status": "error", "message": "Request body must be valid JSON."}), 400
    try:
        vm = vmware_service.update_vmware_vm(vm_id, payload)
    except LookupError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 404
    except VMUnauthorizedError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400
    return jsonify({"status": "success", "data": vmware_service.serialize_vmware_vm(vm)}), 200


@vmware_bp.post("/api/vmware/vms/<int:vm_id>/refresh")
def api_refresh_vmware_vm(vm_id: int) -> ResponseReturnValue:
    """Refresh power state and live guest metrics for a registered VMware VM."""
    try:
        data = vmware_service.refresh_vmware_vm(vm_id)
    except LookupError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 404
    except VMUnauthorizedError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 403
    return jsonify({"status": "success", "data": data}), 200


@vmware_bp.post("/api/vmware/vms/<int:vm_id>/lifecycle")
def api_vmware_lifecycle(vm_id: int) -> ResponseReturnValue:
    """Execute an authorized lifecycle action on a registered VMware VM."""
    payload = request.get_json(silent=True) or {}
    action = str(payload.get("action", "")).strip()
    confirm = bool(payload.get("confirm", False))

    try:
        result = vmware_service.control_vmware_lifecycle(vm_id, action=action, confirm=confirm)
    except LookupError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 404
    except VMUnauthorizedError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400
    except VMwareUnavailableError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 503
    except VMwareAuthError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 401
    except (VMwareUnreachableError, VMBackendError) as exc:
        return jsonify({"status": "error", "message": str(exc)}), 502

    return jsonify({"status": "success", "data": result}), 200


@vmware_bp.patch("/api/vmware/vms/<int:vm_id>/scheduling")
def api_vmware_scheduling(vm_id: int) -> ResponseReturnValue:
    """Enable or disable a registered VMware VM for scheduling placement."""
    payload = request.get_json(silent=True) or {}
    if "scheduling_enabled" not in payload:
        return jsonify({"status": "error", "message": "Missing scheduling_enabled boolean."}), 400
    try:
        data = vmware_service.set_vmware_scheduling_enabled(
            vm_id, enabled=bool(payload["scheduling_enabled"])
        )
    except LookupError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 404
    except VMUnauthorizedError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 403
    return jsonify({"status": "success", "data": data}), 200


@vmware_bp.post("/api/vmware/jobs/dispatch")
def api_dispatch_vmware_job() -> ResponseReturnValue:
    """Dispatch a controlled allow-listed Python workload to a VMware VM."""
    payload = request.get_json(silent=True) or {}
    workload_type = str(payload.get("workload_type", "")).strip()
    parameters = payload.get("parameters") or {}
    algorithm = str(payload.get("algorithm", "edf")).strip()
    task_id = payload.get("task_id")
    target_vm_id = payload.get("vm_id")
    cpu_required = int(payload.get("cpu_required", 1))
    ram_required = int(payload.get("ram_required", 1))

    try:
        result = vmware_service.dispatch_vmware_job(
            task_id=int(task_id) if task_id not in (None, "") else None,
            workload_type=workload_type,
            parameters=parameters if isinstance(parameters, dict) else {},
            algorithm=algorithm,
            target_vm_id=int(target_vm_id) if target_vm_id not in (None, "") else None,
            cpu_required=cpu_required,
            ram_required=ram_required,
        )
    except LookupError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 404
    except VMUnauthorizedError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 403
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400

    http_code = 200 if result.get("status") == "completed" else 202
    return jsonify({"status": "success", "data": result}), http_code


@vmware_bp.get("/api/vmware/jobs")
def api_list_vmware_jobs() -> ResponseReturnValue:
    """List recent real VMware job executions."""
    return jsonify({"status": "success", "data": vmware_service.list_vmware_jobs()}), 200
