"""Application configuration classes for NEXUS Cloud."""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
INSTANCE_DIR = BASE_DIR / "instance"

# Load environment variables from .env if present (never commit .env)
load_dotenv(BASE_DIR / ".env")


class Config:
    """Base configuration with secure defaults."""

    SECRET_KEY: str = os.environ.get("SECRET_KEY", "dev-only-insecure-change-in-env")
    DEBUG: bool = False
    TESTING: bool = False
    SQLALCHEMY_TRACK_MODIFICATIONS: bool = False
    SQLALCHEMY_DATABASE_URI: str = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{(INSTANCE_DIR / 'nexus_cloud.db').as_posix()}",
    )
    APP_NAME: str = "NEXUS Cloud"
    APP_SUBTITLE: str = "Intelligent Cloud Resource Allocation & Scheduling Simulator"
    APP_PHASE: str = "Phase 1 — Project Foundation"

    # Optional VMware integration (never hardcode credentials)
    VMWARE_ENABLED: bool = os.environ.get("VMWARE_ENABLED", "1") == "1"
    VMWARE_VMRUN_PATH: str = os.environ.get("VMWARE_VMRUN_PATH", "")
    VMWARE_SEARCH_PATHS: str = os.environ.get("VMWARE_SEARCH_PATHS", "")
    VMWARE_HOST_TYPE: str = os.environ.get("VMWARE_HOST_TYPE", "ws")
    VMWARE_COMMAND_TIMEOUT_SEC: int = int(os.environ.get("VMWARE_COMMAND_TIMEOUT_SEC", "30"))
    VMWARE_AGENT_TIMEOUT_SEC: int = int(os.environ.get("VMWARE_AGENT_TIMEOUT_SEC", "15"))
    VMWARE_AGENT_TOKEN: str = os.environ.get("VMWARE_AGENT_TOKEN", "")

    # Global REAL / SIMULATION execution mode (view context only; defaults to REAL)
    NEXUS_DEFAULT_EXECUTION_MODE: str = (
        os.environ.get("NEXUS_DEFAULT_EXECUTION_MODE", "REAL").strip().upper()
    )
    # Real execution feature gate — disabled by default until explicitly configured
    NEXUS_REAL_EXECUTION_ENABLED: bool = (
        os.environ.get("NEXUS_REAL_EXECUTION_ENABLED", "false").strip().lower() == "true"
    )
    NEXUS_DOCKER_ENABLED: bool = (
        os.environ.get("NEXUS_DOCKER_ENABLED", "false").strip().lower() == "true"
    )
    NEXUS_DOCKER_ALLOWED_IMAGES: str = os.environ.get(
        "NEXUS_DOCKER_ALLOWED_IMAGES", "nexus-python-worker:stable,python:3.11-slim"
    )
    NEXUS_DOCKER_DEFAULT_NETWORK: str = os.environ.get("NEXUS_DOCKER_DEFAULT_NETWORK", "none")
    NEXUS_DOCKER_MAX_CPU: float = float(os.environ.get("NEXUS_DOCKER_MAX_CPU", "4"))
    NEXUS_DOCKER_MAX_MEMORY_MB: int = int(os.environ.get("NEXUS_DOCKER_MAX_MEMORY_MB", "4096"))
    NEXUS_DOCKER_DEFAULT_TIMEOUT_SECONDS: int = int(
        os.environ.get("NEXUS_DOCKER_DEFAULT_TIMEOUT_SECONDS", "300")
    )
    NEXUS_DOCKER_LOG_LIMIT_MB: int = int(os.environ.get("NEXUS_DOCKER_LOG_LIMIT_MB", "10"))
    NEXUS_DOCKER_STATS_INTERVAL_SECONDS: float = float(
        os.environ.get("NEXUS_DOCKER_STATS_INTERVAL_SECONDS", "1")
    )

    # Real queue / scheduler settings
    NEXUS_REAL_SCHEDULER_ENABLED: bool = (
        os.environ.get("NEXUS_REAL_SCHEDULER_ENABLED", "false").strip().lower() == "true"
    )
    NEXUS_SCHEDULER_POLL_SECONDS: float = float(
        os.environ.get("NEXUS_SCHEDULER_POLL_SECONDS", "2")
    )
    NEXUS_SCHEDULER_MAX_DISPATCH_PER_TICK: int = int(
        os.environ.get("NEXUS_SCHEDULER_MAX_DISPATCH_PER_TICK", "10")
    )
    NEXUS_WORKER_MAX_CONCURRENT_JOBS: int = int(
        os.environ.get("NEXUS_WORKER_MAX_CONCURRENT_JOBS", "2")
    )
    NEXUS_WORKER_OFFLINE_AFTER_SECONDS: int = int(
        os.environ.get("NEXUS_WORKER_OFFLINE_AFTER_SECONDS", "45")
    )

    # Runtime estimator (transparent median / EMA — no ML)
    NEXUS_RUNTIME_ESTIMATOR: str = os.environ.get("NEXUS_RUNTIME_ESTIMATOR", "median").lower()
    NEXUS_RUNTIME_EMA_ALPHA: float = float(os.environ.get("NEXUS_RUNTIME_EMA_ALPHA", "0.3"))
    NEXUS_RUNTIME_MIN_SAMPLES: int = int(os.environ.get("NEXUS_RUNTIME_MIN_SAMPLES", "3"))

    # Simulation-only public cloud trace storage (large files remain outside Git)
    NEXUS_TRACE_DATA_DIR: str = os.environ.get(
        "NEXUS_TRACE_DATA_DIR", str((BASE_DIR / "local_traces").as_posix())
    )


class DevelopmentConfig(Config):
    """Local development configuration."""

    DEBUG: bool = os.environ.get("FLASK_DEBUG", "0") == "1"


class TestingConfig(Config):
    """Isolated in-memory database configuration for pytest."""

    TESTING: bool = True
    DEBUG: bool = False
    SQLALCHEMY_DATABASE_URI: str = "sqlite:///:memory:"


class ProductionConfig(Config):
    """Production configuration requiring explicit SECRET_KEY via environment."""

    DEBUG: bool = False
    TESTING: bool = False


config_by_name: dict[str, type[Config]] = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig,
}
