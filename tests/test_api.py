"""Integration tests for all NEXUS Cloud REST API and UI routes."""

import pytest
from app import create_app
from app.models import db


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


def test_all_ui_pages_render_http_200(client) -> None:
    for path in ["/", "/tasks", "/vms", "/scheduler", "/algorithms", "/benchmarks", "/reports"]:
        res = client.get(path)
        assert res.status_code == 200, f"Expected 200 for {path}"


def test_task_crud_and_invalid_input_handling(client) -> None:
    # Invalid negative CPU must fail with 400
    bad = client.post(
        "/api/tasks",
        json={"name": "Bad", "cpu_required": 0, "ram_required": 4, "execution_time": 2, "deadline": 5},
    )
    assert bad.status_code == 400

    # Valid creation
    created = client.post(
        "/api/tasks",
        json={"name": "API-Task", "cpu_required": 2, "ram_required": 4, "execution_time": 5, "deadline": 15, "priority": 4, "profit": 50},
    )
    assert created.status_code == 201
    task_id = created.get_json()["data"]["task_id"]

    # Retrieve & filter
    listed = client.get("/api/tasks?search=API-Task")
    assert listed.status_code == 200
    assert len(listed.get_json()["data"]) == 1

    # Update
    updated = client.put(f"/api/tasks/{task_id}", json={"priority": 8})
    assert updated.status_code == 200
    assert updated.get_json()["data"]["priority"] == 8

    # Delete
    deleted = client.delete(f"/api/tasks/{task_id}")
    assert deleted.status_code == 200


def test_vm_crud_and_scheduling_flow(client) -> None:
    # Seed VMs + generate tasks
    seed_vm = client.post("/api/vms/seed", json={"replace_existing": True})
    assert seed_vm.status_code == 201
    assert len(seed_vm.get_json()["data"]) == 3

    bad_vm = client.post("/api/vms", json={"name": "Invalid", "total_cpu": 0, "total_ram": 4})
    assert bad_vm.status_code == 400

    gen = client.post("/api/tasks/generate", json={"count": 10, "pattern": "mixed", "seed": 42, "replace_existing": True})
    assert gen.status_code == 201
    assert gen.get_json()["count"] == 10

    # Greedy EDF scheduling
    sched_edf = client.post("/api/schedule/greedy", json={"algorithm": "edf", "execution_model": "concurrent"})
    assert sched_edf.status_code == 200
    edf_data = sched_edf.get_json()["data"]
    assert edf_data["metrics"]["total_tasks"] == 10
    assert edf_data["run_id"] >= 1

    # DP Knapsack scheduling
    sched_dp = client.post("/api/schedule/dp", json={"execution_model": "concurrent"})
    assert sched_dp.status_code == 200
    dp_data = sched_dp.get_json()["data"]
    assert dp_data["knapsack_summary"] is not None

    # Results list & dashboard stats reflect persisted runs
    runs = client.get("/api/schedule/results")
    assert runs.status_code == 200
    assert len(runs.get_json()["data"]) == 2

    stats = client.get("/api/dashboard/stats").get_json()["data"]
    assert stats["total_tasks"] == 10
    assert stats["total_vms"] == 3
    assert stats["total_runs"] == 2
    assert stats["has_simulation_data"] is True


def test_benchmark_run_export_and_reports_endpoints(client) -> None:
    bench = client.post(
        "/api/benchmarks/run",
        json={"scenario": "expected_case", "workload_size": 12, "seed": 42, "algorithms": ["edf", "sjf", "dp"]},
    )
    assert bench.status_code == 200
    exp_id = bench.get_json()["data"]["experiment"]["experiment_id"]

    results = client.get("/api/benchmarks/results")
    assert results.status_code == 200
    assert len(results.get_json()["data"]) == 1

    csv_resp = client.get(f"/api/benchmarks/export?experiment_id={exp_id}")
    assert csv_resp.status_code == 200
    assert "algorithm_name" in csv_resp.get_data(as_text=True)

    md_report = client.get(f"/api/reports/experiment/{exp_id}?format=md")
    assert md_report.status_code == 200
    assert "NEXUS Cloud Experiment Report" in md_report.get_data(as_text=True)


def test_algorithms_dag_and_dp_trace_endpoints(client) -> None:
    dag_resp = client.post(
        "/api/algorithms/dag-analyze",
        json={
            "nodes": [{"id": "T1", "duration": 3}, {"id": "T2", "duration": 4}],
            "edges": [["T1", "T2"]],
        },
    )
    assert dag_resp.status_code == 200
    assert dag_resp.get_json()["data"]["critical_path"] == ["T1", "T2"]

    trace_resp = client.post(
        "/api/algorithms/dp-trace",
        json={
            "cpu_capacity": 4,
            "ram_capacity": 8,
            "tasks": [{"task_id": 1, "name": "X", "cpu_required": 2, "ram_required": 4, "execution_time": 2, "deadline": 5, "profit": 30}],
        },
    )
    assert trace_resp.status_code == 200
    assert trace_resp.get_json()["data"]["summary"]["total_profit"] == 30
