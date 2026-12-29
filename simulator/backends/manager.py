"""Unified VMManager routing operations to SimulatedVMBackend or VMwareBackend."""

from __future__ import annotations

from typing import Any
from simulator.backends.base import VMBackend, VMBackendError
from simulator.backends.simulated_backend import SimulatedVMBackend
from simulator.backends.vmware_backend import VMwareBackend


class VMManager:
    """Facade providing a single interface across simulated and VMware backends."""

    def __init__(
        self,
        simulated_backend: SimulatedVMBackend | None = None,
        vmware_backend: VMwareBackend | None = None,
    ) -> None:
        self.simulated = simulated_backend or SimulatedVMBackend()
        self.vmware = vmware_backend or VMwareBackend()

    def get_backend(self, backend_type: str = "simulated") -> VMBackend:
        key = (backend_type or "simulated").strip().lower()
        if key == "simulated":
            return self.simulated
        if key == "vmware":
            return self.vmware
        raise VMBackendError(f"Unsupported backend_type: '{backend_type}'.")

    def status_summary(self) -> dict[str, Any]:
        return {
            "simulated": self.simulated.environment_status(),
            "vmware": self.vmware.environment_status(),
        }
