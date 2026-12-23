"""Dashboard web and REST API routes for NEXUS Cloud."""

from flask import Blueprint, jsonify, render_template
from flask.typing import ResponseReturnValue
from app.services.dashboard_service import check_database_health, get_dashboard_stats

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.get("/")
def index() -> ResponseReturnValue:
    """Render the light-themed main overview dashboard."""
    stats = get_dashboard_stats()
    return render_template("dashboard.html", stats=stats, active_page="dashboard")


@dashboard_bp.get("/api/dashboard/stats")
def api_dashboard_stats() -> ResponseReturnValue:
    """Return live dashboard summary statistics from SQLite as JSON."""
    stats = get_dashboard_stats()
    return jsonify({"status": "success", "data": stats}), 200


@dashboard_bp.get("/health")
def health_check() -> ResponseReturnValue:
    """Health check endpoint verifying Flask app and SQLite connectivity."""
    try:
        db_ok = check_database_health()
    except Exception:
        return (
            jsonify(
                {
                    "status": "error",
                    "database": "unavailable",
                    "message": "Database connectivity check failed.",
                }
            ),
            500,
        )

    return (
        jsonify(
            {
                "status": "ok",
                "database": "connected" if db_ok else "unavailable",
                "phase": "phase_1_foundation",
            }
        ),
        200,
    )
