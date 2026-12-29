"""Service layer integrating VMwareBackend with SQLite models and DAA algorithms."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from flask import current_app

from algorithms.greedy.allocator import TaskSpec
from algorithms.greedy.edf import order_tasks_edf
from algorithms.greedy.priority import order_tasks_priority
from algorithms.greedy.sjf import order_tasks_sjf
from app.models import Task, VirtualMachine, VMwareJob, db
from simulator.backends.base import (
    VMBackendError,
    VMUnauthorizedError,
    VMwareAuthError,
    VMwareUnavailableError,
    VMwareUnreachableError,
)
from simulator.backends.manager import VMManager
from simulator.backends.vmware_backend import (
    ALLOWED_WORKLOAD_TYPES,
    VMwareBackend,
    parse_vmx_metadata,
)

DISRUPTIVE_ACTIONS = frozenset({"power_off", "shutdown", "reboot", "suspend"})
SUPPORTED_ACTIONS = frozenset(
    {"power_on", "power_off", "shutdown", "reboot", "suspend", "resume"}
)


def build_vm_manager() -> VMManager:
    """Build a VMManager configured from Flask app config / environment variables."""
    cfg = current_app.config
    raw_paths = str(cfg.get("VMWARE_SEARCH_PATHS", "") or "")
    search_paths = [p.strip() for p in raw_paths.split(",") if p.strip()]
    vmware_backend = VMwareBackend(
        vmrun_path=str(cfg.get("VMWARE_VMRUN_PATH", "") or ""),
        host_type=str(cfg.get("VMWARE_HOST_TYPE", "ws") or "ws"),
        search_paths=search_paths,
        command_timeout_sec=int(cfg.get("VMWARE_COMMAND_TIMEOUT_SEC", 30)),
        agent_timeout_sec=int(cfg.get("VMWARE_AGENT_TIMEOUT_SEC", 15)),
        agent_token=str(cfg.get("VMWARE_AGENT_TOKEN", "") or ""),
    )
    return VMManager(vmware_backend=vmware_backend)


def get_vmware_environment_status() -> dict[str, Any]:
    """Return VMware backend availability and summary of registered VMware VMs."""
    mgr = build_vm_manager()
    env = mgr.vmware.environment_status()
    registered = VirtualMachine.query.filter_by(backend_type="vmware").all()
    env["registered_vm_count"] = len(registered)
    env["powered_on_count"] = sum(1 for v in registered if v.power_state == "powered_on")
    env["connected_agent_count"] = sum(
        1 for v in registered if v.connection_status == "connected"
    )
    env["allowed_workloads"] = sorted(ALLOWED_WORKLOAD_TYPES)
    return env


def discover_vmware_vms() -> list[dict[str, Any]]:
    """Discover VMware VMs on host without auto-registering or modifying them."""
    mgr = build_vm_manager()
    candidates = mgr.vmware.discover_vms()
    existing_ids = {
        (v.vmware_vm_id or "").lower()
        for v in VirtualMachine.query.filter_by(backend_type="vmware").all()
    }
    output: list[dict[str, Any]] = []
    for item in candidates:
        data = item.to_dict()
        data["already_registered"] = item.vmware_vm_id.lower() in existing_ids
        output.append(data)
    return output


def serialize_vmware_vm(vm: VirtualMachine) -> dict[str, Any]:
    """Serialize a registered VMware VM with clearly separated capacity & utilization."""
    metrics: dict[str, Any] | None = None
    if vm.last_metrics_json:
        try:
            metrics = json.loads(vm.last_metrics_json)
        except json.JSONDecodeError:
            metrics = None

    active_jobs = VMwareJob.query.filter(
        VMwareJob.vm_id == vm.vm_id,
        VMwareJob.status.in_(["dispatched", "running"]),
    ).count()

    data = vm.to_dict()
    data["configured_cpu"] = vm.total_cpu
    data["configured_ram_gb"] = vm.total_ram
    data["metrics"] = metrics
    data["active_jobs"] = active_jobs
    return data


def list_vmware_vms() -> list[dict[str, Any]]:
    """List explicitly registered VMware virtual machines."""
    vms = (
        VirtualMachine.query.filter_by(backend_type="vmware")
        .order_by(VirtualMachine.vm_id.asc())
        .all()
    )
    return [serialize_vmware_vm(v) for v in vms]


def register_vmware_vm(payload: dict[str, Any]) -> VirtualMachine:
    """Explicitly register and authorize an existing VMware VM."""
    vmware_vm_id = str(payload.get("vmware_vm_id", "")).strip()
    if not vmware_vm_id or not vmware_vm_id.lower().endswith(".vmx"):
        raise ValueError("vmware_vm_id must be a valid .vmx file path.")

    existing_by_id = VirtualMachine.query.filter_by(
        backend_type="vmware", vmware_vm_id=vmware_vm_id
    ).first()
    if existing_by_id is not None:
        raise ValueError(f"VMware VM '{vmware_vm_id}' is already registered.")

    meta = parse_vmx_metadata(vmware_vm_id)
    name = str(payload.get("name") or meta["display_name"] or "VMware-VM").strip()
    if VirtualMachine.query.filter_by(name=name).first():
        raise ValueError(f"A virtual machine named '{name}' already exists.")

    total_cpu = int(payload.get("total_cpu") or meta["numvcpus"] or 1)
    if total_cpu < 1:
        raise ValueError("total_cpu must be at least 1.")

    if payload.get("total_ram") not in (None, ""):
        total_ram = int(payload["total_ram"])
    elif meta["memsize_mb"]:
        total_ram = max(1, round(int(meta["memsize_mb"]) / 1024))
    else:
        total_ram = 1
    if total_ram < 1:
        raise ValueError("total_ram must be at least 1 GB.")

    agent_url = str(payload.get("agent_url") or "").strip() or None
    if agent_url and not agent_url.startswith(("http://", "https://")):
        raise ValueError("agent_url must start with http:// or https://.")

    guest_os = str(payload.get("guest_os") or meta["guest_os"] or "unknown").strip()
    scheduling_enabled = bool(payload.get("scheduling_enabled", True))
    cost_per_unit = float(payload.get("cost_per_unit", 1.0))
    processing_speed = float(payload.get("processing_speed", 1.0))
    if cost_per_unit < 0 or processing_speed <= 0:
        raise ValueError("cost_per_unit must be >= 0 and processing_speed > 0.")

    vm = VirtualMachine(
        name=name,
        total_cpu=total_cpu,
        available_cpu=0,  # Never claim configured CPU as live available capacity!
        total_ram=total_ram,
        available_ram=0,
        processing_speed=processing_speed,
        cost_per_unit=cost_per_unit,
        status="offline",
        backend_type="vmware",
        vmware_vm_id=vmware_vm_id,
        guest_os=guest_os,
        registration_status="registered",
        connection_status="disconnected",
        power_state="unknown",
        scheduling_enabled=scheduling_enabled,
        agent_url=agent_url,
    )
    db.session.add(vm)
    db.session.commit()

    # If a guest agent URL was provided, immediately fetch real power state & live metrics.
    if vm.agent_url:
        try:
            refresh_vmware_vm(vm.vm_id)
        except Exception:
            pass
    return vm


def update_vmware_vm(vm_id: int, payload: dict[str, Any]) -> VirtualMachine:
    """Update configuration fields of an already-registered VMware VM."""
    vm = _require_authorized_vmware_vm(vm_id)

    if "name" in payload and payload["name"] not in (None, ""):
        name = str(payload["name"]).strip()
        if not name:
            raise ValueError("name cannot be empty.")
        if name != vm.name and VirtualMachine.query.filter_by(name=name).first():
            raise ValueError(f"A virtual machine named '{name}' already exists.")
        vm.name = name

    if "vmware_vm_id" in payload and payload["vmware_vm_id"] not in (None, ""):
        vmx_id = str(payload["vmware_vm_id"]).strip()
        if not vmx_id.lower().endswith(".vmx"):
            raise ValueError("vmware_vm_id must be a valid .vmx file path.")
        if vmx_id != vm.vmware_vm_id:
            dup = VirtualMachine.query.filter_by(
                backend_type="vmware", vmware_vm_id=vmx_id
            ).first()
            if dup is not None:
                raise ValueError(f"VMware VM '{vmx_id}' is already registered.")
        vm.vmware_vm_id = vmx_id

    if "agent_url" in payload:
        raw_url = str(payload["agent_url"] or "").strip()
        if raw_url and not raw_url.startswith(("http://", "https://")):
            raise ValueError("agent_url must start with http:// or https://.")
        if raw_url != (vm.agent_url or ""):
            vm.agent_url = raw_url or None
            vm.connection_status = "disconnected"
            vm.status = "offline"
            vm.available_cpu = 0
            vm.available_ram = 0

    if "total_cpu" in payload and payload["total_cpu"] not in (None, ""):
        total_cpu = int(payload["total_cpu"])
        if total_cpu < 1:
            raise ValueError("total_cpu must be at least 1.")
        vm.total_cpu = total_cpu
        if vm.connection_status == "connected":
            vm.available_cpu = min(vm.available_cpu, total_cpu)

    if "total_ram" in payload and payload["total_ram"] not in (None, ""):
        total_ram = int(payload["total_ram"])
        if total_ram < 1:
            raise ValueError("total_ram must be at least 1 GB.")
        vm.total_ram = total_ram
        if vm.connection_status == "connected":
            vm.available_ram = min(vm.available_ram, total_ram)

    if "guest_os" in payload and payload["guest_os"] is not None:
        vm.guest_os = str(payload["guest_os"]).strip() or vm.guest_os

    if "scheduling_enabled" in payload:
        vm.scheduling_enabled = bool(payload["scheduling_enabled"])

    db.session.commit()
    return vm


def _require_authorized_vmware_vm(vm_id: int) -> VirtualMachine:
    """Ensure target VM exists, is VMware-backed, and is explicitly registered."""
    vm = db.session.get(VirtualMachine, vm_id)
    if vm is None:
        raise LookupError(f"VM {vm_id} not found.")
    if vm.backend_type != "vmware":
        raise VMUnauthorizedError(
            f"VM '{vm.name}' is a simulated VM, not a VMware-backed VM."
        )
    if vm.registration_status != "registered" or not vm.vmware_vm_id:
        raise VMUnauthorizedError(
            f"VM '{vm.name}' is not registered and authorized for VMware control."
        )
    return vm


def refresh_vmware_vm(vm_id: int) -> dict[str, Any]:
    """Query live power state via vmrun and guest metrics via guest agent."""
    vm = _require_authorized_vmware_vm(vm_id)
    mgr = build_vm_manager()
    error_message: str | None = None

    try:
        snapshot = mgr.vmware.get_metrics(
            vm_identifier=vm.vmware_vm_id or "",
            agent_url=vm.agent_url,
            configured_cpu=vm.total_cpu,
            configured_ram_mb=vm.total_ram * 1024,
        )
        vm.power_state = snapshot.power_state
        vm.connection_status = snapshot.connection_status
        if snapshot.connection_status == "connected":
            vm.last_heartbeat = datetime.now(timezone.utc)
            vm.status = "available"
            # Sync configured total CPU/RAM from the real guest OS so Avail never exceeds Total
            guest_cpu_count = snapshot.extra.get("cpu_count")
            if guest_cpu_count is not None and int(guest_cpu_count) > 0:
                vm.total_cpu = int(guest_cpu_count)
            if snapshot.guest_ram_total_mb is not None and snapshot.guest_ram_total_mb > 0:
                vm.total_ram = max(1, round(snapshot.guest_ram_total_mb / 1024.0))
            if snapshot.nexus_available_cpu is not None:
                # Round rather than truncate so 0.5% background jitter (e.g. 7.96) stays 8 cores
                vm.available_cpu = min(vm.total_cpu, max(0, round(snapshot.nexus_available_cpu)))
            if snapshot.nexus_available_ram_gb is not None:
                vm.available_ram = min(vm.total_ram, max(0, round(snapshot.nexus_available_ram_gb)))
        elif snapshot.power_state == "powered_off":
            vm.status = "offline"
            vm.available_cpu = 0
            vm.available_ram = 0
        else:
            vm.status = "offline"
        vm.last_metrics_json = json.dumps(snapshot.to_dict())
        db.session.commit()
    except (VMwareAuthError, VMwareUnreachableError, VMwareUnavailableError, VMBackendError) as exc:
        error_message = str(exc)
        vm.connection_status = (
            "auth_failed" if isinstance(exc, VMwareAuthError) else "unreachable"
        )
        vm.status = "offline"
        db.session.commit()

    data = serialize_vmware_vm(vm)
    if error_message:
        data["refresh_error"] = error_message
    return data


def control_vmware_lifecycle(vm_id: int, action: str, confirm: bool = False) -> dict[str, Any]:
    """Perform a lifecycle operation on an authorized VMware VM."""
    vm = _require_authorized_vmware_vm(vm_id)
    normalized = (action or "").strip().lower()
    if normalized not in SUPPORTED_ACTIONS:
        raise ValueError(
            f"Unsupported lifecycle action '{action}'. "
            f"Choose from: {sorted(SUPPORTED_ACTIONS)}."
        )
    if normalized in DISRUPTIVE_ACTIONS and not confirm:
        raise ValueError(
            f"Action '{normalized}' is disruptive and requires explicit confirmation (confirm=true)."
        )

    mgr = build_vm_manager()
    backend = mgr.vmware
    vmx = vm.vmware_vm_id or ""

    action_map = {
        "power_on": backend.power_on,
        "power_off": backend.power_off,
        "shutdown": backend.shutdown_guest,
        "reboot": backend.reboot,
        "suspend": backend.suspend,
        "resume": backend.resume,
    }
    outcome = action_map[normalized](vmx)
    vm.power_state = str(outcome.get("power_state", vm.power_state))
    if vm.power_state == "powered_off":
        vm.status = "offline"
        vm.connection_status = "powered_off"
        vm.available_cpu = 0
        vm.available_ram = 0
    elif vm.power_state == "suspended":
        vm.status = "offline"
        vm.connection_status = "disconnected"
    db.session.commit()

    return {"outcome": outcome, "vm": serialize_vmware_vm(vm)}


def set_vmware_scheduling_enabled(vm_id: int, enabled: bool) -> dict[str, Any]:
    """Enable or disable a registered VMware VM for scheduling placement."""
    vm = _require_authorized_vmware_vm(vm_id)
    vm.scheduling_enabled = bool(enabled)
    db.session.commit()
    return serialize_vmware_vm(vm)


def dispatch_vmware_job(
    task_id: int | None,
    workload_type: str,
    parameters: dict[str, Any] | None = None,
    algorithm: str = "edf",
    target_vm_id: int | None = None,
    cpu_required: int = 1,
    ram_required: int = 1,
) -> dict[str, Any]:
    """Select an eligible VMware VM using existing DAA policy and execute a safe workload.

    Maintains strict separation between algorithm selection, placement validation,
    actual execution, and failure/rejection tracking.
    """
    if workload_type not in ALLOWED_WORKLOAD_TYPES:
        raise ValueError(
            f"Unsupported workload_type '{workload_type}'. "
            f"Permitted: {sorted(ALLOWED_WORKLOAD_TYPES)}"
        )

    algo_key = (algorithm or "edf").strip().lower()
    if algo_key not in {"edf", "sjf", "priority"}:
        raise ValueError("Algorithm must be one of: 'edf', 'sjf', 'priority'.")

    task_obj: Task | None = None
    if task_id is not None:
        task_obj = db.session.get(Task, task_id)
        if task_obj is None:
            raise LookupError(f"Task {task_id} not found.")
        cpu_required = int(task_obj.cpu_required)
        ram_required = int(task_obj.ram_required)
        # Validate ordering via existing unmodified DAA algorithm function
        spec = TaskSpec.from_any(task_obj)
        order_fn = {"edf": order_tasks_edf, "sjf": order_tasks_sjf, "priority": order_tasks_priority}[algo_key]
        _ = order_fn([spec])

    if cpu_required < 1 or ram_required < 1:
        raise ValueError("cpu_required and ram_required must be at least 1.")

    # Candidate selection
    if target_vm_id is not None:
        candidates = [_require_authorized_vmware_vm(target_vm_id)]
    else:
        candidates = (
            VirtualMachine.query.filter_by(
                backend_type="vmware",
                registration_status="registered",
                scheduling_enabled=True,
            )
            .order_by(VirtualMachine.vm_id.asc())
            .all()
        )

    if not candidates:
        job = VMwareJob(
            task_id=task_obj.task_id if task_obj else None,
            vm_id=None,
            algorithm_used=algo_key.upper(),
            workload_type=workload_type,
            payload_json=json.dumps(parameters or {}),
            status="rejected",
            error_message="No registered, scheduling-enabled VMware VMs available.",
            completed_at=datetime.now(timezone.utc),
        )
        db.session.add(job)
        db.session.commit()
        return job.to_dict()

    # Validate availability, power state, agent URL, and live CPU/RAM capacity
    selected_vm: VirtualMachine | None = None
    rejection_reasons: list[str] = []
    for vm in candidates:
        if not vm.scheduling_enabled:
            rejection_reasons.append(f"{vm.name}: disabled for scheduling")
            continue
        if vm.power_state != "powered_on":
            rejection_reasons.append(f"{vm.name}: power state is {vm.power_state}")
            continue
        if not vm.agent_url:
            rejection_reasons.append(f"{vm.name}: guest agent URL not configured")
            continue
        if vm.connection_status != "connected":
            rejection_reasons.append(f"{vm.name}: guest agent status is {vm.connection_status}")
            continue
        live_avail_cpu = float(vm.available_cpu)
        live_avail_ram = float(vm.available_ram)
        if vm.last_metrics_json:
            try:
                cached_m = json.loads(vm.last_metrics_json)
                if cached_m.get("nexus_available_cpu") is not None:
                    live_avail_cpu = float(cached_m["nexus_available_cpu"])
                if cached_m.get("nexus_available_ram_gb") is not None:
                    live_avail_ram = float(cached_m["nexus_available_ram_gb"])
            except (json.JSONDecodeError, TypeError, ValueError):
                pass
        # Check against rounded live available capacity (never reject due to 0.1% idle jitter)
        if round(live_avail_cpu) < cpu_required or round(live_avail_ram, 2) < ram_required:
            rejection_reasons.append(
                f"{vm.name}: insufficient live resources "
                f"(avail {live_avail_cpu:.2f} CPU / {live_avail_ram:.2f} GB RAM, "
                f"need {cpu_required} CPU / {ram_required} GB RAM)"
            )
            continue
        selected_vm = vm
        break

    if selected_vm is None:
        job = VMwareJob(
            task_id=task_obj.task_id if task_obj else None,
            vm_id=None,
            algorithm_used=algo_key.upper(),
            workload_type=workload_type,
            payload_json=json.dumps(parameters or {}),
            status="rejected",
            error_message="; ".join(rejection_reasons) or "No compatible VMware VM found.",
            completed_at=datetime.now(timezone.utc),
        )
        db.session.add(job)
        db.session.commit()
        return job.to_dict()

    # Create job record in 'dispatched' state — NEVER mark completed before guest succeeds
    job = VMwareJob(
        task_id=task_obj.task_id if task_obj else None,
        vm_id=selected_vm.vm_id,
        algorithm_used=algo_key.upper(),
        workload_type=workload_type,
        payload_json=json.dumps(parameters or {}),
        status="dispatched",
    )
    db.session.add(job)
    db.session.commit()

    mgr = build_vm_manager()
    try:
        resp = mgr.vmware.dispatch_workload(
            agent_url=selected_vm.agent_url or "",
            workload_type=workload_type,
            parameters=parameters or {},
            timeout_sec=int(current_app.config.get("VMWARE_COMMAND_TIMEOUT_SEC", 30)),
        )
        job_status = str(resp.get("status", "failed")).lower()
        job.status = "completed" if job_status == "completed" and resp.get("exit_code", 1) == 0 else "failed"
        job.isolation_mode = str(resp.get("isolation_mode", "unknown"))
        job.exit_code = resp.get("exit_code")
        job.execution_time_ms = resp.get("execution_time_ms")
        job.logs = str(resp.get("logs", ""))
        job.result_json = json.dumps(resp.get("result")) if resp.get("result") is not None else None
        if job.status == "completed" and task_obj is not None:
            task_obj.status = "completed"
        elif job.status == "failed":
            job.error_message = str(resp.get("error") or "Guest execution returned failure.")
        job.completed_at = datetime.now(timezone.utc)
    except (VMwareAuthError, VMwareUnreachableError, VMBackendError) as exc:
        job.status = "failed"
        job.error_message = str(exc)
        job.completed_at = datetime.now(timezone.utc)
        if isinstance(exc, VMwareAuthError):
            selected_vm.connection_status = "auth_failed"
        elif isinstance(exc, VMwareUnreachableError):
            selected_vm.connection_status = "unreachable"

    db.session.commit()
    return job.to_dict()


def list_vmware_jobs(limit: int = 25) -> list[dict[str, Any]]:
    """Return recent VMware job execution records."""
    jobs = VMwareJob.query.order_by(VMwareJob.job_id.desc()).limit(limit).all()
    return [j.to_dict() for j in jobs]
