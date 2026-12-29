"""Virtual Machine CRUD, utilization tracking, and sample seeding service."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from app.models import VirtualMachine, db
from simulator.vm_manager import VMValidationError, validate_vm_payload


def list_vms() -> list[VirtualMachine]:
    """Return all configured Virtual Machines ordered by vm_id."""
    return VirtualMachine.query.order_by(VirtualMachine.vm_id.asc()).all()


def get_vm(vm_id: int) -> VirtualMachine | None:
    """Return a Virtual Machine by ID."""
    return db.session.get(VirtualMachine, vm_id)


def create_vm(payload: dict[str, Any]) -> VirtualMachine:
    """Validate and create a new Virtual Machine."""
    cleaned = validate_vm_payload(payload, partial=False)
    if VirtualMachine.query.filter_by(name=cleaned["name"]).first():
        raise VMValidationError(f"A virtual machine named '{cleaned['name']}' already exists.")
    vm = VirtualMachine(**cleaned)
    db.session.add(vm)
    db.session.commit()
    return vm


def update_vm(vm_id: int, payload: dict[str, Any]) -> VirtualMachine | None:
    """Validate and update an existing Virtual Machine."""
    vm = get_vm(vm_id)
    if vm is None:
        return None

    cleaned = validate_vm_payload(payload, partial=True)

    if "name" in cleaned and cleaned["name"] != vm.name:
        existing = VirtualMachine.query.filter_by(name=cleaned["name"]).first()
        if existing:
            raise VMValidationError(f"A virtual machine named '{cleaned['name']}' already exists.")

    new_total_cpu = cleaned.get("total_cpu", vm.total_cpu)
    new_avail_cpu = cleaned.get(
        "available_cpu",
        min(vm.available_cpu, new_total_cpu) if "total_cpu" in cleaned else vm.available_cpu,
    )
    if new_avail_cpu > new_total_cpu:
        raise VMValidationError("available_cpu cannot exceed total_cpu.")

    new_total_ram = cleaned.get("total_ram", vm.total_ram)
    new_avail_ram = cleaned.get(
        "available_ram",
        min(vm.available_ram, new_total_ram) if "total_ram" in cleaned else vm.available_ram,
    )
    if new_avail_ram > new_total_ram:
        raise VMValidationError("available_ram cannot exceed total_ram.")

    for key, value in cleaned.items():
        setattr(vm, key, value)
    if "total_cpu" in cleaned and "available_cpu" not in cleaned:
        vm.available_cpu = new_avail_cpu
    if "total_ram" in cleaned and "available_ram" not in cleaned:
        vm.available_ram = new_avail_ram

    db.session.commit()
    return vm


def delete_vm(vm_id: int) -> bool:
    """Delete a Virtual Machine by ID."""
    vm = get_vm(vm_id)
    if vm is None:
        return False
    db.session.delete(vm)
    db.session.commit()
    return True


def reset_vm_resources() -> list[VirtualMachine]:
    """Reset available CPU/RAM of all VMs back to total capacity."""
    vms = list_vms()
    for vm in vms:
        vm.available_cpu = vm.total_cpu
        vm.available_ram = vm.total_ram
        if vm.status == "busy":
            vm.status = "available"
    db.session.commit()
    return vms


def seed_sample_vms(replace_existing: bool = False) -> list[VirtualMachine]:
    """Seed VMs from datasets/sample_vms.json without duplicating names."""
    sample_path = Path(__file__).resolve().parent.parent.parent / "datasets" / "sample_vms.json"
    items = json.loads(sample_path.read_text(encoding="utf-8"))

    if replace_existing:
        VirtualMachine.query.delete()
        db.session.commit()

    created: list[VirtualMachine] = []
    for item in items:
        cleaned = validate_vm_payload(item, partial=False)
        existing = VirtualMachine.query.filter_by(name=cleaned["name"]).first()
        if existing is None:
            vm = VirtualMachine(**cleaned)
            db.session.add(vm)
            created.append(vm)
    db.session.commit()
    return created


def vm_to_view_dict(vm: VirtualMachine) -> dict[str, Any]:
    """Serialize VM with derived utilization metrics for UI/API."""
    data = vm.to_dict()
    if vm.backend_type == "vmware":
        if vm.connection_status != "connected":
            # Never display fabricated 100% usage when a VMware guest agent is disconnected.
            data["cpu_utilization"] = None
            data["ram_utilization"] = None
            return data
        if vm.last_metrics_json:
            try:
                metrics = json.loads(vm.last_metrics_json)
                if metrics.get("guest_cpu_utilization_pct") is not None:
                    data["cpu_utilization"] = round(float(metrics["guest_cpu_utilization_pct"]), 2)
                if metrics.get("guest_ram_used_pct") is not None:
                    data["ram_utilization"] = round(float(metrics["guest_ram_used_pct"]), 2)
                if "cpu_utilization" in data and "ram_utilization" in data:
                    return data
            except (json.JSONDecodeError, TypeError, ValueError):
                pass
    used_cpu = max(0, vm.total_cpu - vm.available_cpu)
    used_ram = max(0, vm.total_ram - vm.available_ram)
    data["cpu_utilization"] = round((used_cpu / vm.total_cpu) * 100, 2) if vm.total_cpu > 0 else 0.0
    data["ram_utilization"] = round((used_ram / vm.total_ram) * 100, 2) if vm.total_ram > 0 else 0.0
    return data
