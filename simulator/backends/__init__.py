"""Backend abstraction layer supporting Simulated and VMware VMs."""

from simulator.backends.base import (
    DiscoveredVM,
    VMBackend,
    VMBackendError,
    VMMetricsSnapshot,
    VMUnauthorizedError,
    VMwareAuthError,
    VMwareUnavailableError,
    VMwareUnreachableError,
)
from simulator.backends.manager import VMManager
from simulator.backends.simulated_backend import SimulatedVMBackend
from simulator.backends.vmware_backend import (
    ALLOWED_WORKLOAD_TYPES,
    VMwareBackend,
    locate_vmrun,
    parse_vmx_metadata,
)

__all__ = [
    "VMBackend",
    "VMBackendError",
    "VMwareUnavailableError",
    "VMwareAuthError",
    "VMwareUnreachableError",
    "VMUnauthorizedError",
    "DiscoveredVM",
    "VMMetricsSnapshot",
    "SimulatedVMBackend",
    "VMwareBackend",
    "VMManager",
    "ALLOWED_WORKLOAD_TYPES",
    "locate_vmrun",
    "parse_vmx_metadata",
]
