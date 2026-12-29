"""Dashboard statistics service querying persisted SQLite state."""

from __future__ import annotations

from typing import Any
from sqlalchemy import func, text
from app.models import SchedulingResult, SchedulingRun, Task, VirtualMachine, VMwareJob, db


def get_dashboard_stats() -> dict[str, Any]:
    """Compute real-time dashboard metrics and chart series from SQLite."""
    total_tasks: int = Task.query.count()
    completed_tasks: int = Task.query.filter_by(status="completed").count()
    pending_tasks: int = Task.query.filter_by(status="pending").count()
    scheduled_tasks: int = Task.query.filter_by(status="scheduled").count()
    running_tasks: int = Task.query.filter_by(status="running").count()
    rejected_tasks: int = Task.query.filter_by(status="rejected").count()

    vms = VirtualMachine.query.order_by(VirtualMachine.vm_id.asc()).all()
    total_vms: int = len(vms)
    available_vms: int = sum(1 for vm in vms if vm.status == "available")

    total_cpu: int = sum(vm.total_cpu for vm in vms)
    used_cpu: int = sum(max(0, vm.total_cpu - vm.available_cpu) for vm in vms)
    vm_cpu_util: float = round((used_cpu / total_cpu) * 100, 2) if total_cpu > 0 else 0.0

    total_ram: int = sum(vm.total_ram for vm in vms)
    used_ram: int = sum(max(0, vm.total_ram - vm.available_ram) for vm in vms)
    vm_ram_util: float = round((used_ram / total_ram) * 100, 2) if total_ram > 0 else 0.0

    total_runs: int = SchedulingRun.query.count()
    vmware_total_jobs: int = VMwareJob.query.count()
    vmware_completed_jobs: int = VMwareJob.query.filter_by(status="completed").count()
    vmware_failed_jobs: int = VMwareJob.query.filter(
        VMwareJob.status.in_(["failed", "rejected"])
    ).count()
    latest_run = SchedulingRun.query.order_by(SchedulingRun.run_id.desc()).first()

    # Prefer latest simulation run's time-weighted utilization when available and VM instant util is 0
    cpu_utilization = (
        latest_run.cpu_utilization
        if (latest_run is not None and vm_cpu_util == 0.0)
        else vm_cpu_util
    )
    ram_utilization = (
        latest_run.ram_utilization
        if (latest_run is not None and vm_ram_util == 0.0)
        else vm_ram_util
    )

    if latest_run is not None:
        deadline_violations = latest_run.deadline_violations
    else:
        deadline_violations = SchedulingResult.query.filter_by(deadline_met=False).count()

    total_cost_raw = db.session.query(
        func.coalesce(func.sum(SchedulingRun.total_cost), 0.0)
    ).scalar()
    total_simulated_cost: float = round(float(total_cost_raw or 0.0), 2)

    recent_runs = (
        SchedulingRun.query.order_by(SchedulingRun.run_id.desc())
        .limit(8)
        .all()
    )

    # Aggregate average metrics per algorithm for dashboard comparison charts
    algo_rows = (
        db.session.query(
            SchedulingRun.algorithm_name,
            func.avg(SchedulingRun.cpu_utilization),
            func.avg(SchedulingRun.ram_utilization),
            func.avg(SchedulingRun.algorithm_runtime_ms),
            func.avg(SchedulingRun.total_cost),
            func.avg(SchedulingRun.deadline_violations),
        )
        .group_by(SchedulingRun.algorithm_name)
        .order_by(SchedulingRun.algorithm_name.asc())
        .all()
    )
    algorithm_comparison = [
        {
            "algorithm_name": row[0],
            "avg_cpu_utilization": round(float(row[1] or 0.0), 2),
            "avg_ram_utilization": round(float(row[2] or 0.0), 2),
            "avg_runtime_ms": round(float(row[3] or 0.0), 4),
            "avg_cost": round(float(row[4] or 0.0), 2),
            "avg_violations": round(float(row[5] or 0.0), 2),
        }
        for row in algo_rows
    ]

    return {
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "pending_tasks": pending_tasks,
        "scheduled_tasks": scheduled_tasks,
        "running_tasks": running_tasks,
        "rejected_tasks": rejected_tasks,
        "total_vms": total_vms,
        "available_vms": available_vms,
        "total_cpu_capacity": total_cpu,
        "used_cpu_capacity": used_cpu,
        "cpu_utilization": cpu_utilization,
        "total_ram_capacity": total_ram,
        "used_ram_capacity": used_ram,
        "ram_utilization": ram_utilization,
        "deadline_violations": deadline_violations,
        "total_simulated_cost": total_simulated_cost,
        "total_runs": total_runs + vmware_total_jobs,
        "simulated_runs": total_runs,
        "vmware_total_jobs": vmware_total_jobs,
        "vmware_completed_jobs": vmware_completed_jobs,
        "vmware_failed_jobs": vmware_failed_jobs,
        "latest_run": latest_run.to_dict() if latest_run else None,
        "recent_runs": [r.to_dict() for r in recent_runs],
        "algorithm_comparison": algorithm_comparison,
        "has_simulation_data": total_runs > 0,
        "simulation_disclaimer": (
            "Simulated cloud environment only — no external cloud providers are provisioned."
        ),
    }


def check_database_health() -> bool:
    """Verify database connectivity by executing a lightweight SELECT 1 query."""
    db.session.execute(text("SELECT 1"))
    return True
