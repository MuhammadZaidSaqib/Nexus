"""Flask application factory and CLI registration for NEXUS Cloud."""

import os
from typing import Optional
import click
from flask import Flask, jsonify, request
from flask.typing import ResponseReturnValue
from werkzeug.exceptions import HTTPException

from app.config import config_by_name
from app.models import db


def create_app(config_name: Optional[str] = None) -> Flask:
    """Create and configure the Flask application instance."""
    resolved_name = config_name or os.environ.get("FLASK_CONFIG", "default")
    config_class = config_by_name.get(resolved_name, config_by_name["default"])

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)

    os.makedirs(app.instance_path, exist_ok=True)
    db.init_app(app)

    from app.routes.benchmarks import benchmarks_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.reports import reports_bp
    from app.routes.scheduling import scheduling_bp
    from app.routes.tasks import tasks_bp
    from app.routes.vms import vms_bp
    from app.routes.vmware import vmware_bp

    app.register_blueprint(dashboard_bp)
    app.register_blueprint(tasks_bp)
    app.register_blueprint(vms_bp)
    app.register_blueprint(vmware_bp)
    app.register_blueprint(scheduling_bp)
    app.register_blueprint(benchmarks_bp)
    app.register_blueprint(reports_bp)

    with app.app_context():
        db.create_all()
        from app.models.migrations import ensure_schema_migrations

        ensure_schema_migrations()

    _register_cli_commands(app)
    _register_error_handlers(app)

    return app


def _register_cli_commands(app: Flask) -> None:
    """Register Flask CLI commands for database initialization and seeding."""

    @app.cli.command("init-db")
    def init_db_command() -> None:
        """Initialize SQLite database tables."""
        db.create_all()
        click.echo("Initialized the NEXUS Cloud SQLite database.")

    @app.cli.command("seed-db")
    def seed_db_command() -> None:
        """Seed sample VMs and sample tasks into SQLite."""
        from app.services import task_service, vm_service

        db.create_all()
        vms = vm_service.seed_sample_vms(replace_existing=False)
        tasks = task_service.seed_sample_tasks(replace_existing=False)
        click.echo(f"Seeded {len(vms)} VMs and {len(tasks)} sample tasks.")


def _register_error_handlers(app: Flask) -> None:
    """Register consistent error handlers for API and web routes."""

    @app.errorhandler(404)
    def handle_not_found(error: HTTPException) -> ResponseReturnValue:
        if request.path.startswith("/api/"):
            return (
                jsonify({"status": "error", "message": "Resource not found."}),
                404,
            )
        return jsonify({"status": "error", "message": error.description}), 404

    @app.errorhandler(500)
    def handle_internal_error(_error: Exception) -> ResponseReturnValue:
        return (
            jsonify({"status": "error", "message": "Internal server error."}),
            500,
        )
