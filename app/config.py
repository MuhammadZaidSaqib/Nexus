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
