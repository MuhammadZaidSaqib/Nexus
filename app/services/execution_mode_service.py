"""Server-enforced global REAL / SIMULATION execution-mode context."""

from __future__ import annotations

from flask import current_app, request, session

VALID_EXECUTION_MODES = ("REAL", "SIMULATION")


def get_default_mode() -> str:
    """Return configured default view mode (defaults to REAL)."""
    raw = str(current_app.config.get("NEXUS_DEFAULT_EXECUTION_MODE", "REAL")).strip().upper()
    return raw if raw in VALID_EXECUTION_MODES else "REAL"


def get_active_mode() -> str:
    """Read authoritative execution mode from server-side session."""
    mode = str(session.get("execution_mode", "")).strip().upper()
    if mode in VALID_EXECUTION_MODES:
        return mode
    default_mode = get_default_mode()
    session["execution_mode"] = default_mode
    return default_mode


def set_active_mode(mode: str) -> str:
    """Validate and update the server-side UI view mode (zero execution side effects)."""
    normalized = (mode or "").strip().upper()
    if normalized not in VALID_EXECUTION_MODES:
        raise ValueError(
            f"Invalid execution mode '{mode}'. Allowed values: {list(VALID_EXECUTION_MODES)}."
        )
    session["execution_mode"] = normalized
    session.modified = True
    return normalized


def check_stale_mode_header() -> tuple[bool, str | None]:
    """Reject stale mutating requests if client X-Nexus-Mode != server session mode."""
    client_mode = (request.headers.get("X-Nexus-Mode") or "").strip().upper()
    if not client_mode:
        return True, None
    active = get_active_mode()
    if client_mode not in VALID_EXECUTION_MODES:
        return False, f"Invalid X-Nexus-Mode header '{client_mode}'."
    if client_mode != active:
        return (
            False,
            f"Stale page context: browser sent {client_mode} but active session mode is {active}. Refresh the page.",
        )
    return True, None


def get_mode_metadata() -> dict[str, object]:
    """Return active view mode plus separate real-execution feature gate state."""
    return {
        "mode": get_active_mode(),
        "valid_modes": list(VALID_EXECUTION_MODES),
        "real_execution_enabled": bool(
            current_app.config.get("NEXUS_REAL_EXECUTION_ENABLED", False)
        ),
        "docker_enabled": bool(current_app.config.get("NEXUS_DOCKER_ENABLED", False)),
        "scheduler_enabled": bool(
            current_app.config.get("NEXUS_REAL_SCHEDULER_ENABLED", False)
        ),
    }
