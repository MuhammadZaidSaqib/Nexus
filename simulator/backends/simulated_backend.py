"""Simulated VM backend wrapper preserving existing NEXUS simulator behavior."""

from __future__ import annotations

from typing import Any
from simulator.backends.base import (
    DiscoveredVM,
    VMBackend,
    VMBackendError,
    VMMetricsSnapshot,
)


class SimulatedVMBackend(VMBackend):
    """Adapter exposing simulated VMs through the common VMBackend interface."""

    backend_type = "simulated"

    def environment_status(self) -> dict[str, Any]:
        return {
            "backend_type": self.backend_type,
            "available": True,
            "mode": "local_simulator",
            "message": "Simulated VM backend is always available.",
        }

    def discover_vms(self) -> list[DiscoveredVM]:
        return []

    def get_vm_status(self, vm_identifier: str) -> str:
        return "powered_on"

    def power_on(self, vm_identifier: str) -> dict[str, Any]:
        return {"action": "power_on", "vm_id": vm_identifier, "power_state": "powered_on", "simulated": True}

    def power_off(self, vm_identifier: str) -> dict[str, Any]:
        return {"action": "power_off", "vm_id": vm_identifier, "power_state": "powered_off", "simulated": True}

    def shutdown_guest(self, vm_identifier: str) -> dict[str, Any]:
        return {"action": "shutdown", "vm_id": vm_identifier, "power_state": "powered_off", "simulated": True}

    def reboot(self, vm_identifier: str) -> dict[str, Any]:
        return {"action": "reboot", "vm_id": vm_identifier, "power_state": "powered_on", "simulated": True}

    def suspend(self, vm_identifier: str) -> dict[str, Any]:
        return {"action": "suspend", "vm_id": vm_identifier, "power_state": "suspended", "simulated": True}

    def resume(self, vm_identifier: str) -> dict[str, Any]:
        return {"action": "resume", "vm_id": vm_identifier, "power_state": "powered_on", "simulated": True}

    def get_metrics(
        self,
        vm_identifier: str,
        agent_url: str | None = None,
        configured_cpu: int | None = None,
        configured_ram_mb: int | None = None,
    ) -> VMMetricsSnapshot:
        return VMMetricsSnapshot(
            power_state="powered_on",
            connection_status="simulated",
            configured_cpu=configured_cpu,
            configured_ram_mb=configured_ram_mb,
            agent_status="simulated",
            metrics_source="simulator",
        )

    def dispatch_workload(
        self,
        agent_url: str,
        workload_type: str,
        parameters: dict[str, Any],
        timeout_sec: int = 30,
    ) -> dict[str, Any]:
        raise VMBackendError(
            "Simulated VMs use the deterministic simulation engine, not live workload dispatch."
        )
