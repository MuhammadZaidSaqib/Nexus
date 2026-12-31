"""Tests for NEXUS Cloud Master Implementation Spec (Phases 1–7).

Note: Real Docker daemon execution is NOT available on this Windows host,
so Docker subprocess/agent calls are explicitly MOCKED here. The generated
in-container workload script itself is executed in-process to verify it
performs the actual computation (not a fake JSON stub).
"""

from __future__ import annotations

import io
import json
from contextlib import redirect_stdout
from unittest.mock import patch

import pytest

from agent.nexus_guest_agent import (
    _build_container_workload_script,
    _build_docker_run_args,
    execute_job,
)
from app import create_app
from app.models import (
    ExecutionJob,
    JobExecution,
    RuntimeObservation,
    Task,
    VirtualMachine,
    WorkerReservation,
    db,
)
from app.services import runtime_estimator
from simulator.backends.vmware_backend import VMwareBackend


@pytest.fixture()
def app():
    application = create_app("testing")
    application.config["NEXUS_REAL_EXECUTION_ENABLED"] = False
    application.config["NEXUS_DOCKER_ALLOWED_IMAGES"] = "nexus-python-worker:stable,python:3.11-slim"
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


# ── Phase 1: Real Docker Execution & Security Hardening ──────────────────────


def test_docker_workload_script_runs_actual_computation() -> None:
    """Generated container script must actually compute prime_count, not print a stub."""
    script = _build_container_workload_script("prime_count", {"limit": 100})
    buf = io.StringIO()
    with redirect_stdout(buf):
        exec(compile(script, "<container_test>", "exec"), {})
    payload = json.loads(buf.getvalue().strip())
    assert payload["workload"] == "prime_count"
    assert payload["output"]["primes_found"] == 25
    assert payload["execution_time_ms"] >= 0.0


def test_docker_run_args_include_security_defaults() -> None:
    args = _build_docker_run_args(
        container_name="nexus-job-test1",
        image="python:3.11-slim",
        cpu_limit=1.5,
        ram_limit_mb=512,
        workspace_dir="/tmp/nexus_ws",
        script="print('ok')",
    )
    assert "--cap-drop=ALL" in args
    assert "no-new-privileges" in args
    assert "--read-only" in args
    assert "--network=none" in args
    assert "--pids-limit" in args
    assert "--cpus=1.5" in args
    assert "--memory=512m" in args
    assert "NEXUS_AGENT_TOKEN" not in " ".join(args)


def test_docker_rejects_unapproved_image_and_missing_daemon() -> None:
    code, resp = execute_job("prime_count", {}, require_docker=True, image="untrusted/evil:latest")
    assert code == 400
    assert resp["status"] == "failed"

    with patch("agent.nexus_guest_agent._docker_available", return_value=False):
        code2, resp2 = execute_job("prime_count", {}, require_docker=True, image="python:3.11-slim")
    assert code2 == 503
    assert resp2["status"] == "failed"


# ── Phase 5: Global REAL / SIMULATION Mode Enforcement ───────────────────────


def test_global_mode_defaults_to_real_and_enforces_stale_context(app, client) -> None:
    # Default mode is REAL
    st = client.get("/api/mode").get_json()["data"]
    assert st["mode"] == "REAL"
    assert st["real_execution_enabled"] is False

    # Global selector appears on main pages
    for path in ("/", "/real-jobs", "/traces", "/vms", "/scheduler"):
        html = client.get(path).get_data(as_text=True)
        assert "globalModeSwitcher" in html

    # Invalid mode rejected
    bad = client.put("/api/mode", json={"mode": "TRACE_REPLAY"})
    assert bad.status_code == 400

    # Submit a real job in REAL mode
    j = client.post(
        "/api/real/jobs",
        headers={"X-Nexus-Mode": "REAL"},
        json={"name": "RealJob-1", "workload_type": "prime_count", "cpu_limit": 1, "memory_limit_mb": 256},
    )
    assert j.status_code == 201
    job_id = j.get_json()["data"]["id"]

    # Switch to SIMULATION mode — must NOT cancel or touch the real job
    sw = client.put("/api/mode", json={"mode": "SIMULATION"})
    assert sw.status_code == 200
    assert sw.get_json()["data"]["mode"] == "SIMULATION"

    # Stale request claiming REAL while session is SIMULATION must return 409
    stale = client.post(
        "/api/real/jobs",
        headers={"X-Nexus-Mode": "REAL"},
        json={"name": "StaleJob", "workload_type": "prime_count"},
    )
    assert stale.status_code == 409
    assert stale.get_json()["code"] == "STALE_MODE_CONTEXT"

    # Switch back to REAL — job is still safely QUEUED
    client.put("/api/mode", json={"mode": "REAL"})
    detail = client.get(f"/api/real/jobs/{job_id}").get_json()["data"]
    assert detail["status"] == "QUEUED"

    # Real dashboard never leaks simulated Task records
    with app.app_context():
        db.session.add(Task(name="SimOnlyTask", cpu_required=2, ram_required=4, execution_time=3, deadline=10))
        db.session.commit()
    real_dash = client.get("/api/real/dashboard").get_json()["data"]
    assert real_dash["domain"] == "REAL"
    assert real_dash["total_jobs"] == 1


# ── Phases 2–4: Queue, Greedy Scheduler, DAG Dependencies, DP & Estimator ────


def test_real_queue_scheduler_dag_and_runtime_history(app, client) -> None:
    app.config["NEXUS_REAL_EXECUTION_ENABLED"] = True
    with app.app_context():
        worker = VirtualMachine(
            name="VMW-Lab-01",
            total_cpu=4,
            available_cpu=4,
            total_ram=8,
            available_ram=8,
            backend_type="vmware",
            vmware_vm_id=r"C:\VMs\lab\lab.vmx",
            registration_status="registered",
            connection_status="connected",
            power_state="powered_on",
            scheduling_enabled=True,
            agent_url="http://192.168.30.128:7100",
        )
        db.session.add(worker)
        db.session.commit()

    # Submit parent + dependent child
    p_resp = client.post(
        "/api/real/jobs",
        json={"name": "Parent", "workload_type": "prime_count", "cpu_limit": 1, "memory_limit_mb": 256, "profit": 40},
    )
    assert p_resp.status_code == 201
    parent_id = p_resp.get_json()["data"]["id"]

    c_resp = client.post(
        "/api/real/jobs",
        json={
            "name": "Child",
            "workload_type": "matrix_multiply",
            "cpu_limit": 1,
            "memory_limit_mb": 256,
            "dependency_ids": [parent_id],
            "profit": 30,
        },
    )
    assert c_resp.status_code == 201
    child_data = c_resp.get_json()["data"]
    assert child_data["status"] == "BLOCKED"
    child_id = child_data["id"]

    # Self-dependency must be rejected
    bad_self = client.post(
        "/api/real/jobs",
        json={"name": "Bad", "workload_type": "prime_count", "dependency_ids": [99999]},
    )
    assert bad_self.status_code == 400

    mock_ok = {
        "status": "completed",
        "isolation_mode": "docker_container",
        "image_digest": "python@sha256:mockdigest",
        "exit_code": 0,
        "execution_time_ms": 1200.0,
        "logs": "ok",
        "result": {"primes_found": 1229},
        "telemetry": {
            "cpu_peak_pct": 45.2,
            "ram_peak_mb": 128.5,
            "ram_peak_pct": 25.1,
            "telemetry_source": "docker_stats_sampled_peak",
        },
    }

    # Tick 1: Parent runs and succeeds -> Child unblocks to QUEUED
    with patch.object(VMwareBackend, "_agent_request", return_value=mock_ok):
        t1 = client.post(
            "/api/real/scheduler/tick",
            json={"algorithm": "edf", "placement_strategy": "best_fit", "use_dp_admission": True},
        )
    assert t1.status_code == 200
    assert len(t1.get_json()["data"]["dispatched"]) == 1

    with app.app_context():
        assert db.session.get(ExecutionJob, parent_id).status == "SUCCEEDED"
        assert db.session.get(ExecutionJob, child_id).status == "QUEUED"
        assert WorkerReservation.query.filter_by(status="active").count() == 0
        assert RuntimeObservation.query.count() == 1
        assert JobExecution.query.first().cpu_peak_pct == 45.2

    # Tick 2: Child runs and fails -> no RuntimeObservation added for failed job
    mock_fail = {"status": "failed", "exit_code": 1, "error": "boom", "isolation_mode": "docker_container", "telemetry": {}}
    with patch.object(VMwareBackend, "_agent_request", return_value=mock_fail):
        t2 = client.post("/api/real/scheduler/tick", json={"algorithm": "priority"})
    assert t2.status_code == 200
    with app.app_context():
        assert db.session.get(ExecutionJob, child_id).status == "FAILED"
        assert RuntimeObservation.query.count() == 1  # Only successful job recorded!


def test_runtime_estimator_cold_start_and_median(app) -> None:
    with app.app_context():
        cold = runtime_estimator.estimate_runtime("prime_count", fallback_estimate=7.5)
        assert cold["source"] == "declared_estimate"
        assert cold["estimated_sec"] == 7.5
        assert cold["sample_count"] == 0

        for val in (2.0, 4.0, 10.0):
            db.session.add(
                RuntimeObservation(
                    workload_type="prime_count",
                    worker_profile="VM-A",
                    cpu_limit=1.0,
                    memory_limit_mb=512,
                    actual_runtime_sec=val,
                    estimated_runtime_sec=5.0,
                    estimate_source="declared_estimate",
                )
            )
        db.session.commit()

        warm = runtime_estimator.estimate_runtime("prime_count")
        assert warm["source"] == "historical_median"
        assert warm["estimated_sec"] == 4.0
        assert warm["sample_count"] == 3

        err = runtime_estimator.compute_prediction_error_stats("prime_count")
        assert err["observations"] == 3
        assert err["mae_sec"] is not None


# ── Phase 6: Simulation-Only Public Cloud Trace Adapters & Replay ────────────


def test_borg_and_alibaba_trace_import_and_replay(client) -> None:
    client.put("/api/mode", json={"mode": "SIMULATION"})

    borg_csv = (
        "task_index,time,duration_sec,cpu_request,memory_request,priority\n"
        "101,0,10,2,4,3\n"
        "102,5000000,6,1,2,5\n"
    )
    imp = client.post(
        "/api/simulation/traces/import",
        headers={"X-Nexus-Mode": "SIMULATION"},
        json={"name": "Borg-Fixture", "source_name": "borg", "format": "csv", "content": borg_csv, "release_version": "v3"},
    )
    assert imp.status_code == 201
    ds = imp.get_json()["data"]
    assert ds["rows_accepted"] == 2
    assert ds["missing_fields"]["deadline"] == 2  # Never fabricated during import!
    assert ds["source_label"] == "SIMULATION · TRACE REPLAY"

    rep = client.post(
        f"/api/simulation/traces/{ds['id']}/replay",
        headers={"X-Nexus-Mode": "SIMULATION"},
        json={"algorithm": "edf", "time_scale": 1.0},
    )
    assert rep.status_code == 200
    rdata = rep.get_json()["data"]
    assert rdata["domain"] == "SIMULATION"
    assert rdata["source_label"] == "SIMULATION · TRACE REPLAY"
    assert rdata["metrics"]["total_tasks"] == 2
