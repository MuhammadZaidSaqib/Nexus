"""DAG-aware dependency validation, readiness transitions, and CPM for real jobs."""

from __future__ import annotations

from typing import Any

from algorithms.graph.critical_path import compute_critical_path
from algorithms.graph.dag import TaskDAG
from algorithms.graph.topological_sort import topological_sort
from app.models import ExecutionJob, JobDependency, db

FAILURE_TERMINAL_STATES = frozenset(
    {"FAILED", "TIMED_OUT", "CANCELLED", "SKIPPED_DEPENDENCY_FAILED", "REJECTED", "DEADLINE_EXPIRED"}
)


def _build_current_dag(extra_edges: list[tuple[int, int]] | None = None) -> TaskDAG:
    """Build a TaskDAG over all current real ExecutionJob rows and edges."""
    dag = TaskDAG()
    jobs = ExecutionJob.query.all()
    for j in jobs:
        dur = float(j.execution_time_estimate) if j.execution_time_estimate else 1.0
        dag.add_node(str(j.id), duration=dur, label=j.name)
    for edge in JobDependency.query.all():
        dag.add_dependency(str(edge.parent_job_id), str(edge.child_job_id))
    for parent_id, child_id in extra_edges or []:
        dag.add_dependency(str(parent_id), str(child_id))
    return dag


def validate_and_attach_dependencies(child_job: ExecutionJob, parent_ids: list[int]) -> None:
    """Validate existence, self-loops, and acyclicity before storing DAG edges."""
    if not parent_ids:
        return

    unique_parents = sorted({int(pid) for pid in parent_ids})
    for pid in unique_parents:
        if pid == child_job.id:
            raise ValueError(f"Job #{child_job.id} cannot depend on itself.")
        parent_job = db.session.get(ExecutionJob, pid)
        if parent_job is None:
            raise ValueError(f"Parent dependency job #{pid} does not exist.")

    proposed_edges = [(pid, child_job.id) for pid in unique_parents]
    dag = _build_current_dag(extra_edges=proposed_edges)
    topo = topological_sort(dag)
    if not topo.is_dag:
        raise ValueError(
            f"Dependency creates a cycle: {' -> '.join(topo.cycle_nodes)}"
        )

    for pid in unique_parents:
        exists = JobDependency.query.filter_by(
            parent_job_id=pid, child_job_id=child_job.id
        ).first()
        if exists is None:
            db.session.add(JobDependency(parent_job_id=pid, child_job_id=child_job.id))


def parents_satisfied(job_id: int) -> bool:
    """Return True only when every direct parent job has SUCCEEDED."""
    deps = JobDependency.query.filter_by(child_job_id=job_id).all()
    if not deps:
        return True
    for dep in deps:
        parent = db.session.get(ExecutionJob, dep.parent_job_id)
        if parent is None or parent.status != "SUCCEEDED":
            return False
    return True


def propagate_parent_state(parent_job_id: int, new_state: str) -> list[dict[str, Any]]:
    """Re-evaluate dependent child jobs after a parent reaches a terminal state."""
    changes: list[dict[str, Any]] = []
    edges = JobDependency.query.filter_by(parent_job_id=parent_job_id).all()
    for edge in edges:
        child = db.session.get(ExecutionJob, edge.child_job_id)
        if child is None or child.status != "BLOCKED":
            continue
        if new_state == "SUCCEEDED":
            if parents_satisfied(child.id):
                child.transition_to("READY")
                child.transition_to("QUEUED")
                changes.append({"job_id": child.id, "new_status": "QUEUED", "reason": "All parents succeeded."})
        elif new_state in FAILURE_TERMINAL_STATES:
            reason = f"Prerequisite job #{parent_job_id} ended in {new_state}."
            child.transition_to("SKIPPED_DEPENDENCY_FAILED", reason=reason)
            changes.append({"job_id": child.id, "new_status": "SKIPPED_DEPENDENCY_FAILED", "reason": reason})
            # Recursively skip downstream blocked dependents
            changes.extend(propagate_parent_state(child.id, "SKIPPED_DEPENDENCY_FAILED"))
    return changes


def get_workflow_dag_summary(workflow_id: str | None = None) -> dict[str, Any]:
    """Return nodes, dependency edges, topological order, and CPM predictions."""
    query = ExecutionJob.query
    if workflow_id:
        query = query.filter_by(workflow_id=workflow_id)
    jobs = query.order_by(ExecutionJob.id.asc()).all()
    job_ids = {j.id for j in jobs}

    dag = TaskDAG()
    for j in jobs:
        dur = float(j.execution_time_estimate) if j.execution_time_estimate else 1.0
        dag.add_node(str(j.id), duration=dur, label=j.name)

    edges_out: list[dict[str, Any]] = []
    for edge in JobDependency.query.all():
        if edge.parent_job_id in job_ids and edge.child_job_id in job_ids:
            dag.add_dependency(str(edge.parent_job_id), str(edge.child_job_id))
            edges_out.append({"parent_id": edge.parent_job_id, "child_id": edge.child_job_id})

    topo = topological_sort(dag)
    cpm = compute_critical_path(dag).to_dict() if topo.is_dag and jobs else None

    return {
        "workflow_id": workflow_id,
        "nodes": [
            {
                "id": j.id,
                "name": j.name,
                "status": j.status,
                "estimated_duration_sec": j.execution_time_estimate or 1.0,
            }
            for j in jobs
        ],
        "edges": edges_out,
        "is_dag": topo.is_dag,
        "cycle_nodes": topo.cycle_nodes,
        "critical_path": cpm,
        "prediction_note": "Critical path durations are scheduling predictions, not guarantees.",
    }
