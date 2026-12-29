"""Automated tests for optional VMware integration (MOCKED backend & agent).

All VMware CLI (`vmrun`) and Guest Agent HTTP interactions in this module are
explicitly MOCKED so tests run deterministically without requiring powered-on
VMware VMs. Real host detection is verified separately outside pytest.
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from agent.nexus_guest_agent import _run_allowlisted_workload
from app import create_app
from app.models import Task, VirtualMachine, db
from simulator.backends.base import (
    VMBackendError,
    VMwareAuthError,
    VMwareUnavailableError,
    VMwareUnreachableError,
)
from simulator.backends.manager import VMManager
from simulator.backends.simulated_backend import SimulatedVMBackend
from simulator.backends.vmware_backend import VMwareBackend, parse_vmx_metadata


@pytest.fixture()
def app():
    application = create_app("testing")
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def test_mocked_adapter_initialization_and_manager_routing() -> None:
    sim = SimulatedVMBackend()
    vmw = VMwareBackend(vmrun_path="/fake/nonexistent/vmrun", host_type="ws")
    mgr = VMManager(simulated_backend=sim, vmware_backend=vmw)

    assert mgr.get_backend("simulated").backend_type == "simulated"
    assert mgr.get_backend("vmware").backend_type == "vmware"
    with pytest.raises(VMBackendError):
        mgr.get_backend("unknown_backend")


def test_parse_vmx_metadata_reads_configuration_safely(tmp_path: Path) -> None:
    vmx = tmp_path / "ubuntu-worker.vmx"
    vmx.write_text(
        'displayName = "Ubuntu Worker 01"\n'
        'numvcpus = "4"\n'
        'memsize = "8192"\n'
        'guestOS = "ubuntu-64"\n',
        encoding="utf-8",
    )
    meta = parse_vmx_metadata(vmx)
    assert meta["display_name"] == "Ubuntu Worker 01"
    assert meta["numvcpus"] == 4
    assert meta["memsize_mb"] == 8192
    assert meta["guest_os"] == "ubuntu-64"


def test_mocked_vmware_discovery_does_not_auto_register(client) -> None:
    fake_output = "Total running VMs: 1\nC:\\VMs\\worker1\\worker1.vmx\n"
    with patch.object(VMwareBackend, "_run_vmrun", return_value=fake_output), patch.object(
        VMwareBackend, "vmrun_path", create=True
    ):
        with patch("simulator.backends.vmware_backend.locate_vmrun", return_value="C:\\fake\\vmrun.exe"):
            resp = client.get("/api/vmware/discover")
    assert resp.status_code == 200
    items = resp.get_json()["data"]
    assert len(items) == 1
    assert items[0]["vmware_vm_id"] == r"C:\VMs\worker1\worker1.vmx"
    assert items[0]["already_registered"] is False
    # Confirm discovery did NOT auto-register into SQLite
    assert client.get("/api/vmware/vms").get_json()["data"] == []


def test_vmware_unavailable_returns_503_gracefully(client) -> None:
    with patch("simulator.backends.vmware_backend.locate_vmrun", return_value=None):
        resp = client.get("/api/vmware/discover")
        assert resp.status_code == 503
        st = client.get("/api/vmware/status").get_json()["data"]
        assert st["available"] is False


def test_explicit_registration_and_unauthorized_simulated_vm_guard(client) -> None:
    # Create a simulated VM first
    sim_resp = client.post(
        "/api/vms",
        json={"name": "Sim-01", "total_cpu": 4, "total_ram": 8},
    )
    sim_id = sim_resp.get_json()["data"]["vm_id"]

    # Must refuse VMware lifecycle control on simulated VM
    blocked = client.post(f"/api/vmware/vms/{sim_id}/lifecycle", json={"action": "power_on"})
    assert blocked.status_code == 403

    # Register a VMware VM explicitly
    reg = client.post(
        "/api/vmware/register",
        json={
            "vmware_vm_id": r"C:\VMs\node1\node1.vmx",
            "name": "VMW-Node-01",
            "total_cpu": 4,
            "total_ram": 8,
            "agent_url": "http://192.168.100.10:7100",
        },
    )
    assert reg.status_code == 201
    vm_data = reg.get_json()["data"]
    assert vm_data["backend_type"] == "vmware"
    # Configured CPU must NOT be reported as live available CPU prior to heartbeat
    assert vm_data["configured_cpu"] == 4
    assert vm_data["available_cpu"] == 0
    assert vm_data["available_ram"] == 0

    # Updating VMware VM should work without deleting & re-registering
    vm_id = vm_data["vm_id"]
    upd = client.put(
        f"/api/vmware/vms/{vm_id}",
        json={
            "name": "VMW-Node-01-Updated",
            "agent_url": "http://192.168.100.55:7100",
            "total_cpu": 6,
            "total_ram": 12,
        },
    )
    assert upd.status_code == 200
    upd_data = upd.get_json()["data"]
    assert upd_data["name"] == "VMW-Node-01-Updated"
    assert upd_data["agent_url"] == "http://192.168.100.55:7100"
    assert upd_data["configured_cpu"] == 6
    assert upd_data["configured_ram_gb"] == 12
    # Must remain disconnected until next heartbeat refresh
    assert upd_data["connection_status"] == "disconnected"
    assert upd_data["available_cpu"] == 0


def test_mocked_lifecycle_confirmation_and_execution(client) -> None:
    reg = client.post(
        "/api/vmware/register",
        json={
            "vmware_vm_id": r"C:\VMs\node2\node2.vmx",
            "name": "VMW-Node-02",
            "total_cpu": 2,
            "total_ram": 4,
        },
    )
    vm_id = reg.get_json()["data"]["vm_id"]

    # Disruptive shutdown without confirm=true must be rejected
    no_confirm = client.post(
        f"/api/vmware/vms/{vm_id}/lifecycle",
        json={"action": "shutdown", "confirm": False},
    )
    assert no_confirm.status_code == 400

    with patch("simulator.backends.vmware_backend.locate_vmrun", return_value="C:\\fake\\vmrun.exe"), patch.object(
        VMwareBackend, "_run_vmrun", return_value=""
    ):
        ok_start = client.post(
            f"/api/vmware/vms/{vm_id}/lifecycle",
            json={"action": "power_on"},
        )
        assert ok_start.status_code == 200
        assert ok_start.get_json()["data"]["vm"]["power_state"] == "powered_on"

        ok_stop = client.post(
            f"/api/vmware/vms/{vm_id}/lifecycle",
            json={"action": "shutdown", "confirm": True},
        )
        assert ok_stop.status_code == 200
        assert ok_stop.get_json()["data"]["vm"]["power_state"] == "powered_off"


def test_mocked_metrics_separation_and_auth_failure(client) -> None:
    reg = client.post(
        "/api/vmware/register",
        json={
            "vmware_vm_id": r"C:\VMs\node3\node3.vmx",
            "name": "VMW-Node-03",
            "total_cpu": 4,
            "total_ram": 8,
            "agent_url": "http://192.168.100.13:7100",
        },
    )
    vm_id = reg.get_json()["data"]["vm_id"]

    fake_metrics = {
        "cpu_percent": 25.0,
        "ram_total_mb": 8192.0,
        "ram_available_mb": 4096.0,
        "ram_used_percent": 50.0,
        "disk_used_percent": 32.0,
        "network_status": "connected",
        "source": "psutil",
    }

    with patch("simulator.backends.vmware_backend.locate_vmrun", return_value="C:\\fake\\vmrun.exe"), patch.object(
        VMwareBackend, "get_vm_status", return_value="powered_on"
    ), patch.object(VMwareBackend, "_agent_request", return_value=fake_metrics):
        refreshed = client.post(f"/api/vmware/vms/{vm_id}/refresh")
        assert refreshed.status_code == 200
        d = refreshed.get_json()["data"]
        assert d["connection_status"] == "connected"
        assert d["metrics"]["configured_cpu"] == 4
        assert d["metrics"]["guest_cpu_utilization_pct"] == 25.0
        assert d["metrics"]["nexus_available_cpu"] == 3.0
        assert d["metrics"]["nexus_available_ram_gb"] == 4.0
        assert d["metrics"]["host_cpu_utilization_pct"] is None

    # Authentication failure must be handled cleanly without crashing Flask
    with patch("simulator.backends.vmware_backend.locate_vmrun", return_value="C:\\fake\\vmrun.exe"), patch.object(
        VMwareBackend, "get_vm_status", return_value="powered_on"
    ), patch.object(
        VMwareBackend,
        "_agent_request",
        side_effect=VMwareAuthError("Guest agent authentication failed (HTTP 401)."),
    ):
        failed = client.post(f"/api/vmware/vms/{vm_id}/refresh")
        assert failed.status_code == 200
        d = failed.get_json()["data"]
        assert d["connection_status"] == "auth_failed"
        assert "refresh_error" in d


def test_mocked_job_dispatch_placement_and_disconnection(app, client) -> None:
    with app.app_context():
        task = Task(
            name="Prime-Check",
            cpu_required=2,
            ram_required=2,
            execution_time=3,
            deadline=15,
            priority=4,
            profit=40,
            arrival_time=0,
        )
        db.session.add(task)
        vm = VirtualMachine(
            name="VMW-Worker",
            total_cpu=4,
            available_cpu=3,
            total_ram=8,
            available_ram=4,
            backend_type="vmware",
            vmware_vm_id=r"C:\VMs\worker\worker.vmx",
            registration_status="registered",
            connection_status="connected",
            power_state="powered_on",
            scheduling_enabled=True,
            agent_url="http://192.168.100.20:7100",
        )
        db.session.add(vm)
        db.session.commit()
        task_id = task.task_id
        vm_id = vm.vm_id

    # Resource shortage must reject rather than over-allocate
    shortage = client.post(
        "/api/vmware/jobs/dispatch",
        json={"workload_type": "prime_count", "cpu_required": 8, "ram_required": 2},
    )
    assert shortage.status_code == 202
    assert shortage.get_json()["data"]["status"] == "rejected"
    assert "insufficient live resources" in shortage.get_json()["data"]["error_message"]

    # Mock successful guest execution
    with patch.object(
        VMwareBackend,
        "dispatch_workload",
        return_value={
            "status": "completed",
            "isolation_mode": "allowlisted_subprocess",
            "exit_code": 0,
            "execution_time_ms": 12.5,
            "logs": "Executed ok",
            "result": {"primes_found": 1229},
        },
    ):
        ok_job = client.post(
            "/api/vmware/jobs/dispatch",
            json={
                "task_id": task_id,
                "vm_id": vm_id,
                "workload_type": "prime_count",
                "algorithm": "edf",
                "parameters": {"limit": 10000},
            },
        )
        assert ok_job.status_code == 200
        jdata = ok_job.get_json()["data"]
        assert jdata["status"] == "completed"
        assert jdata["result"]["primes_found"] == 1229

    # Worker disconnection must record 'failed', NEVER 'completed'
    with patch.object(
        VMwareBackend,
        "dispatch_workload",
        side_effect=VMwareUnreachableError("Guest agent unreachable"),
    ):
        fail_job = client.post(
            "/api/vmware/jobs/dispatch",
            json={"workload_type": "prime_count", "cpu_required": 1, "ram_required": 1},
        )
        assert fail_job.status_code == 202
        assert fail_job.get_json()["data"]["status"] == "failed"


def test_guest_agent_allowlisted_workload_executes_locally() -> None:
    res = _run_allowlisted_workload("prime_count", {"limit": 100})
    assert res["output"]["primes_found"] == 25
    assert res["execution_time_ms"] >= 0.0

    with pytest.raises(ValueError):
        _run_allowlisted_workload("arbitrary_shell_command", {})


def test_existing_simulator_compatibility_preserved(client) -> None:
    assert client.post("/api/vms/seed", json={"replace_existing": True}).status_code == 201
    assert client.post("/api/tasks/generate", json={"count": 8, "seed": 7, "replace_existing": True}).status_code == 201
    sched = client.post("/api/schedule/greedy", json={"algorithm": "edf"})
    assert sched.status_code == 200
    assert sched.get_json()["data"]["metrics"]["total_tasks"] == 8
