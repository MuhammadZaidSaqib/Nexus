"""Common abstract interface for simulated and VMware VM backends."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


class VMBackendError(RuntimeError):
    """Base exception for VM backend errors."""


class VMwareUnavailableError(VMBackendError):
    """Raised when VMware CLI or host management tool is unavailable."""


class VMwareAuthError(VMBackendError):
    """Raised when guest agent or VMware authentication fails."""


class VMwareUnreachableError(VMBackendError):
    """Raised when a VM or guest worker agent cannot be reached."""


class VMUnauthorizedError(VMBackendError):
    """Raised when attempting to control an unregistered/unauthorized VM."""


@dataclass
class DiscoveredVM:
    """Metadata discovered from a backend prior to explicit user registration."""

    vmware_vm_id: str
    name: str
    backend_type: str
    power_state: str = "unknown"
    guest_os: str | None = None
    configured_cpu: int | None = None
    configured_ram_mb: int | None = None
    source: str = "unknown"

    def to_dict(self) -> dict[str, Any]:
        return {
            "vmware_vm_id": self.vmware_vm_id,
            "name": self.name,
            "backend_type": self.backend_type,
            "power_state": self.power_state,
            "guest_os": self.guest_os,
            "configured_cpu": self.configured_cpu,
            "configured_ram_mb": self.configured_ram_mb,
            "source": self.source,
        }


@dataclass
class VMMetricsSnapshot:
    """Separates configured, guest, host, and NEXUS-available resources."""

    power_state: str = "unknown"
    connection_status: str = "disconnected"
    configured_cpu: int | None = None
    configured_ram_mb: int | None = None
    guest_cpu_utilization_pct: float | None = None
    guest_ram_total_mb: float | None = None
    guest_ram_available_mb: float | None = None
    guest_ram_used_pct: float | None = None
    guest_disk_used_pct: float | None = None
    guest_network_status: str = "unknown"
    host_cpu_utilization_pct: float | None = None
    host_ram_available_mb: float | None = None
    nexus_available_cpu: float | None = None
    nexus_available_ram_gb: float | None = None
    agent_status: str = "unavailable"
    metrics_source: str = "none"
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "power_state": self.power_state,
            "connection_status": self.connection_status,
            "configured_cpu": self.configured_cpu,
            "configured_ram_mb": self.configured_ram_mb,
            "guest_cpu_utilization_pct": self.guest_cpu_utilization_pct,
            "guest_ram_total_mb": self.guest_ram_total_mb,
            "guest_ram_available_mb": self.guest_ram_available_mb,
            "guest_ram_used_pct": self.guest_ram_used_pct,
            "guest_disk_used_pct": self.guest_disk_used_pct,
            "guest_network_status": self.guest_network_status,
            "host_cpu_utilization_pct": self.host_cpu_utilization_pct,
            "host_ram_available_mb": self.host_ram_available_mb,
            "nexus_available_cpu": self.nexus_available_cpu,
            "nexus_available_ram_gb": self.nexus_available_ram_gb,
            "agent_status": self.agent_status,
            "metrics_source": self.metrics_source,
            "extra": self.extra,
        }


class VMBackend(ABC):
    """Abstract interface implemented by SimulatedVMBackend and VMwareBackend."""

    backend_type: str

    @abstractmethod
    def environment_status(self) -> dict[str, Any]:
        """Report backend availability and metadata without leaking secrets."""

    @abstractmethod
    def discover_vms(self) -> list[DiscoveredVM]:
        """Discover candidate virtual machines without registering them."""

    @abstractmethod
    def get_vm_status(self, vm_identifier: str) -> str:
        """Return power state ('powered_on', 'powered_off', 'suspended', 'unknown')."""

    @abstractmethod
    def power_on(self, vm_identifier: str) -> dict[str, Any]:
        """Power on an authorized VM."""

    @abstractmethod
    def power_off(self, vm_identifier: str) -> dict[str, Any]:
        """Force power off an authorized VM."""

    @abstractmethod
    def shutdown_guest(self, vm_identifier: str) -> dict[str, Any]:
        """Gracefully shut down guest OS on an authorized VM."""

    @abstractmethod
    def reboot(self, vm_identifier: str) -> dict[str, Any]:
        """Reboot an authorized VM."""

    @abstractmethod
    def suspend(self, vm_identifier: str) -> dict[str, Any]:
        """Suspend an authorized VM."""

    @abstractmethod
    def resume(self, vm_identifier: str) -> dict[str, Any]:
        """Resume a suspended authorized VM."""

    @abstractmethod
    def get_metrics(
        self,
        vm_identifier: str,
        agent_url: str | None = None,
        configured_cpu: int | None = None,
        configured_ram_mb: int | None = None,
    ) -> VMMetricsSnapshot:
        """Collect real metrics while clearly separating capacity vs utilization."""

    @abstractmethod
    def dispatch_workload(
        self,
        agent_url: str,
        workload_type: str,
        parameters: dict[str, Any],
        timeout_sec: int = 30,
    ) -> dict[str, Any]:
        """Execute a controlled allow-listed workload on the target VM backend."""
