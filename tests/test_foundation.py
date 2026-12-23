"""Phase 1 Foundation unit and integration tests for NEXUS Cloud."""

import pytest
from sqlalchemy import inspect, text

from app import create_app
from app.models import db


@pytest.fixture()
def app():
    """Create a Flask app configured with an isolated in-memory SQLite DB."""
    application = create_app("testing")
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    """Return a Flask test client."""
    return app.test_client()


def test_app_created_in_testing_mode(app) -> None:
    """Verify application factory configures testing mode and disables debug."""
    assert app.config["TESTING"] is True
    assert app.config["DEBUG"] is False


def test_database_tables_initialized(app) -> None:
    """Verify all five core Section 14 SQLite tables are created."""
    with app.app_context():
        inspector = inspect(db.engine)
        table_names = set(inspector.get_table_names())

    expected_tables = {
        "tasks",
        "virtual_machines",
        "scheduling_runs",
        "scheduling_results",
        "experiments",
    }
    assert expected_tables.issubset(table_names)


def test_sqlite_foreign_keys_enabled(app) -> None:
    """Verify SQLite PRAGMA foreign_keys is enabled on connection."""
    with app.app_context():
        result = db.session.execute(text("PRAGMA foreign_keys")).scalar()
        assert result == 1


def test_dashboard_page_loads(client) -> None:
    """Verify GET / returns HTTP 200 and renders the light-themed dashboard."""
    response = client.get("/")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "NEXUS Cloud" in html
    assert "Overview Dashboard" in html
    assert "Total Tasks" in html
    assert "Recent Simulation" in html


def test_dashboard_stats_api_returns_zero_on_empty_db(client) -> None:
    """Verify GET /api/dashboard/stats returns live zeroed metrics on empty DB."""
    response = client.get("/api/dashboard/stats")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["status"] == "success"
    data = payload["data"]
    assert data["total_tasks"] == 0
    assert data["completed_tasks"] == 0
    assert data["pending_tasks"] == 0
    assert data["available_vms"] == 0
    assert data["total_vms"] == 0
    assert data["cpu_utilization"] == 0.0
    assert data["ram_utilization"] == 0.0
    assert data["deadline_violations"] == 0
    assert data["total_simulated_cost"] == 0.0
    assert data["has_simulation_data"] is False


def test_health_endpoint(client) -> None:
    """Verify GET /health confirms database connectivity."""
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["status"] == "ok"
    assert payload["database"] == "connected"
    assert payload["phase"] == "phase_1_foundation"


def test_api_404_returns_json(client) -> None:
    """Verify unknown /api/* routes return JSON 404."""
    response = client.get("/api/nonexistent")
    assert response.status_code == 404
    payload = response.get_json()
    assert payload["status"] == "error"


def test_init_db_cli_command(app) -> None:
    """Verify flask init-db CLI command runs cleanly."""
    runner = app.test_cli_runner()
    result = runner.invoke(args=["init-db"])
    assert result.exit_code == 0
    assert "Initialized the NEXUS Cloud SQLite database." in result.output
