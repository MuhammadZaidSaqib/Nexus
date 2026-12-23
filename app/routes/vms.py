"""Virtual Machine web page and REST API routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, render_template, request
from flask.typing import ResponseReturnValue
from app.services import vm_service
from simulator.vm_manager import VMValidationError

vms_bp = Blueprint("vms", __name__)


@vms_bp.get("/vms")
def vms_page() -> ResponseReturnValue:
    """Render the Virtual Machines management UI page."""
    return render_template("virtual_machines.html", active_page="vms")


@vms_bp.get("/api/vms")
def api_list_vms() -> ResponseReturnValue:
    """List all virtual machines with computed utilization metrics."""
    vms = [vm_service.vm_to_view_dict(vm) for vm in vm_service.list_vms()]
    return jsonify({"status": "success", "data": vms}), 200


@vms_bp.post("/api/vms")
def api_create_vm() -> ResponseReturnValue:
    """Create a new Virtual Machine."""
    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify({"status": "error", "message": "Request body must be valid JSON."}), 400
    try:
        vm = vm_service.create_vm(payload)
    except VMValidationError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400
    return jsonify({"status": "success", "data": vm_service.vm_to_view_dict(vm)}), 201


@vms_bp.put("/api/vms/<int:vm_id>")
def api_update_vm(vm_id: int) -> ResponseReturnValue:
    """Update an existing Virtual Machine."""
    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify({"status": "error", "message": "Request body must be valid JSON."}), 400
    try:
        vm = vm_service.update_vm(vm_id, payload)
    except VMValidationError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400
    if vm is None:
        return jsonify({"status": "error", "message": f"VM {vm_id} not found."}), 404
    return jsonify({"status": "success", "data": vm_service.vm_to_view_dict(vm)}), 200


@vms_bp.delete("/api/vms/<int:vm_id>")
def api_delete_vm(vm_id: int) -> ResponseReturnValue:
    """Delete a Virtual Machine by ID."""
    deleted = vm_service.delete_vm(vm_id)
    if not deleted:
        return jsonify({"status": "error", "message": f"VM {vm_id} not found."}), 404
    return jsonify({"status": "success", "message": f"VM {vm_id} deleted."}), 200


@vms_bp.post("/api/vms/seed")
def api_seed_vms() -> ResponseReturnValue:
    """Seed sample Virtual Machines from datasets/sample_vms.json."""
    payload = request.get_json(silent=True) or {}
    replace_existing = bool(payload.get("replace_existing", False))
    created = vm_service.seed_sample_vms(replace_existing=replace_existing)
    all_vms = [vm_service.vm_to_view_dict(vm) for vm in vm_service.list_vms()]
    return (
        jsonify({"status": "success", "seeded": len(created), "data": all_vms}),
        201,
    )


@vms_bp.post("/api/vms/reset")
def api_reset_vms() -> ResponseReturnValue:
    """Reset all VM available capacities back to full capacity."""
    vms = [vm_service.vm_to_view_dict(vm) for vm in vm_service.reset_vm_resources()]
    return jsonify({"status": "success", "data": vms}), 200
