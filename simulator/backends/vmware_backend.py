"""VMware Workstation (vmrun) backend adapter and guest agent HTTP client.

Design guarantees:
- Read-only .vmx parsing (never edits, moves, or deletes VM files/snapshots).
- Discovery never auto-registers or modifies host VMs.
- Real lifecycle commands strictly require a valid registered .vmx path.
- Never hardcodes or exposes VMware management / guest agent credentials.
- Clearly separates configured capacity, guest utilization, host metrics, and
  resources currently available for NEXUS workloads.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from simulator.backends.base import (
    DiscoveredVM,
    VMBackend,
    VMBackendError,
    VMMetricsSnapshot,
    VMwareAuthError,
    VMwareUnavailableError,
    VMwareUnreachableError,
)

# Controlled Python workloads permitted for guest execution.
ALLOWED_WORKLOAD_TYPES = frozenset(
    {
        "matrix_multiply",
        "prime_count",
        "sort_benchmark",
        "hash_compute",
        "sleep_probe",
    }
)

_DEFAULT_VMRUN_PATHS = (
    r"C:\Program Files (x86)\VMware\VMware Workstation\vmrun.exe",
    r"C:\Program Files\VMware\VMware Workstation\vmrun.exe",
    r"C:\Program Files (x86)\VMware\VMware VIX\vmrun.exe",
    r"C:\Program Files\VMware\VMware Player\vmrun.exe",
    "/usr/bin/vmrun",
    "/Applications/VMware Fusion.app/Contents/Library/vmrun",
)


def parse_vmx_metadata(vmx_path: str | Path) -> dict[str, Any]:
    """Safely read basic VM configuration attributes from a .vmx file."""
    path = Path(vmx_path)
    meta: dict[str, Any] = {
        "display_name": path.stem,
        "numvcpus": None,
        "memsize_mb": None,
        "guest_os": None,
    }
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return meta

    for line in content.splitlines():
        match = re.match(r'^\s*([a-zA-Z0-9_.:-]+)\s*=\s*"([^"]*)"\s*$', line)
        if not match:
            continue
        key, val = match.group(1).lower(), match.group(2).strip()
        if key == "displayname" and val:
            meta["display_name"] = val
        elif key == "numvcpus":
            try:
                meta["numvcpus"] = int(val)
            except ValueError:
                pass
        elif key == "memsize":
            try:
                meta["memsize_mb"] = int(val)
            except ValueError:
                pass
        elif key == "guestos" and val:
            meta["guest_os"] = val
    return meta


def locate_vmrun(configured_path: str = "") -> str | None:
    """Locate the vmrun executable from config, PATH, or default install paths."""
    if configured_path and Path(configured_path).is_file():
        return configured_path
    in_path = shutil.which("vmrun")
    if in_path:
        return in_path
    for candidate in _DEFAULT_VMRUN_PATHS:
        if Path(candidate).is_file():
            return candidate
    return None


class VMwareBackend(VMBackend):
    """VMware Workstation adapter driven by vmrun CLI + guest Python agent."""

    backend_type = "vmware"

    def __init__(
        self,
        vmrun_path: str = "",
        host_type: str = "ws",
        search_paths: list[str] | None = None,
        command_timeout_sec: int = 30,
        agent_timeout_sec: int = 15,
        agent_token: str = "",
    ) -> None:
        self._configured_vmrun = vmrun_path
        self.vmrun_path = locate_vmrun(vmrun_path)
        self.host_type = host_type or "ws"
        self.search_paths = search_paths or []
        self.command_timeout_sec = max(5, int(command_timeout_sec))
        self.agent_timeout_sec = max(3, int(agent_timeout_sec))
        self._agent_token = agent_token

    def _require_vmrun(self) -> str:
        if not self.vmrun_path:
            raise VMwareUnavailableError(
                "VMware vmrun CLI was not found. Install VMware Workstation or set VMWARE_VMRUN_PATH."
            )
        return self.vmrun_path

    def _run_vmrun(self, *args: str) -> str:
        """Execute a vmrun command with timeout and clean error mapping."""
        exe = self._require_vmrun()
        cmd = [exe, "-T", self.host_type, *args]
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.command_timeout_sec,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise VMBackendError(
                f"VMware command timed out after {self.command_timeout_sec}s: {args[0]}"
            ) from exc
        except FileNotFoundError as exc:
            raise VMwareUnavailableError("vmrun executable could not be invoked.") from exc
        except OSError as exc:
            raise VMBackendError(f"Failed to execute vmrun: {exc}") from exc

        if proc.returncode != 0:
            err_msg = (proc.stderr or proc.stdout or "").strip()
            lowered = err_msg.lower()
            if "authentication" in lowered or "login" in lowered or "password" in lowered:
                raise VMwareAuthError(f"VMware authentication failed: {err_msg}")
            raise VMBackendError(
                f"vmrun '{args[0]}' failed (exit {proc.returncode}): {err_msg or 'unknown error'}"
            )
        return proc.stdout or ""

    def _list_running_vmx_paths(self) -> list[str]:
        output = self._run_vmrun("list")
        paths: list[str] = []
        for line in output.splitlines():
            stripped = line.strip()
            if not stripped or stripped.lower().startswith("total running vms"):
                continue
            if stripped.lower().endswith(".vmx"):
                paths.append(stripped)
        return paths

    def environment_status(self) -> dict[str, Any]:
        """Return honest VMware host environment availability (no secrets)."""
        available = bool(self.vmrun_path)
        running_count: int | None = None
        error: str | None = None

        if available:
            try:
                running_count = len(self._list_running_vmx_paths())
            except VMBackendError as exc:
                error = str(exc)

        return {
            "backend_type": self.backend_type,
            "available": available,
            "host_type": self.host_type,
            "vmrun_found": available,
            "running_vm_count": running_count,
            "search_paths": list(self.search_paths),
            "agent_token_configured": bool(self._agent_token),
            "error": error,
        }

    def discover_vms(self) -> list[DiscoveredVM]:
        """Discover running VMs via vmrun and .vmx files under configured search paths.

        Does NOT register or alter any VM. Gracefully skips inaccessible folders.
        """
        discovered: dict[str, DiscoveredVM] = {}

        if not self.vmrun_path:
            raise VMwareUnavailableError(
                "VMware vmrun CLI is unavailable; cannot discover VMware VMs."
            )

        running_paths = self._list_running_vmx_paths()
        running_norm = {os.path.normcase(os.path.normpath(p)) for p in running_paths}

        for vmx in running_paths:
            norm = os.path.normcase(os.path.normpath(vmx))
            meta = parse_vmx_metadata(vmx)
            discovered[norm] = DiscoveredVM(
                vmware_vm_id=vmx,
                name=meta["display_name"],
                backend_type=self.backend_type,
                power_state="powered_on",
                guest_os=meta["guest_os"],
                configured_cpu=meta["numvcpus"],
                configured_ram_mb=meta["memsize_mb"],
                source="vmrun_running",
            )

        for raw_dir in self.search_paths:
            dir_path = Path(raw_dir)
            try:
                if not dir_path.exists():
                    continue
                for vmx_file in dir_path.rglob("*.vmx"):
                    vmx_str = str(vmx_file)
                    norm = os.path.normcase(os.path.normpath(vmx_str))
                    if norm in discovered:
                        continue
                    meta = parse_vmx_metadata(vmx_file)
                    state = "powered_on" if norm in running_norm else "powered_off"
                    discovered[norm] = DiscoveredVM(
                        vmware_vm_id=vmx_str,
                        name=meta["display_name"],
                        backend_type=self.backend_type,
                        power_state=state,
                        guest_os=meta["guest_os"],
                        configured_cpu=meta["numvcpus"],
                        configured_ram_mb=meta["memsize_mb"],
                        source="search_path",
                    )
            except (OSError, PermissionError):
                continue

        return list(discovered.values())

    def _validate_vmx_identifier(self, vm_identifier: str) -> str:
        cleaned = (vm_identifier or "").strip()
        if not cleaned or not cleaned.lower().endswith(".vmx"):
            raise VMBackendError(
                f"Invalid VMware VM identifier '{vm_identifier}'. Expected a .vmx file path."
            )
        return cleaned

    def get_vm_status(self, vm_identifier: str) -> str:
        vmx = self._validate_vmx_identifier(vm_identifier)
        target_norm = os.path.normcase(os.path.normpath(vmx))
        running = self._list_running_vmx_paths()
        running_norm = {os.path.normcase(os.path.normpath(p)) for p in running}
        return "powered_on" if target_norm in running_norm else "powered_off"

    def power_on(self, vm_identifier: str) -> dict[str, Any]:
        vmx = self._validate_vmx_identifier(vm_identifier)
        self._run_vmrun("start", vmx, "nogui")
        return {"action": "power_on", "vmware_vm_id": vmx, "power_state": "powered_on"}

    def power_off(self, vm_identifier: str) -> dict[str, Any]:
        vmx = self._validate_vmx_identifier(vm_identifier)
        self._run_vmrun("stop", vmx, "hard")
        return {"action": "power_off", "vmware_vm_id": vmx, "power_state": "powered_off"}

    def shutdown_guest(self, vm_identifier: str) -> dict[str, Any]:
        vmx = self._validate_vmx_identifier(vm_identifier)
        self._run_vmrun("stop", vmx, "soft")
        return {"action": "shutdown", "vmware_vm_id": vmx, "power_state": "powered_off"}

    def reboot(self, vm_identifier: str) -> dict[str, Any]:
        vmx = self._validate_vmx_identifier(vm_identifier)
        self._run_vmrun("reset", vmx, "soft")
        return {"action": "reboot", "vmware_vm_id": vmx, "power_state": "powered_on"}

    def suspend(self, vm_identifier: str) -> dict[str, Any]:
        vmx = self._validate_vmx_identifier(vm_identifier)
        self._run_vmrun("suspend", vmx)
        return {"action": "suspend", "vmware_vm_id": vmx, "power_state": "suspended"}

    def resume(self, vm_identifier: str) -> dict[str, Any]:
        vmx = self._validate_vmx_identifier(vm_identifier)
        self._run_vmrun("unpause", vmx)
        return {"action": "resume", "vmware_vm_id": vmx, "power_state": "powered_on"}

    def _agent_request(
        self,
        agent_url: str,
        path: str,
        method: str = "GET",
        payload: dict[str, Any] | None = None,
        timeout_sec: int | None = None,
    ) -> dict[str, Any]:
        """Make an authenticated HTTP request to the VM guest worker agent."""
        base = (agent_url or "").strip().rstrip("/")
        if not base.startswith(("http://", "https://")):
            raise VMwareUnreachableError(
                "Invalid guest agent URL. Must start with http:// or https://."
            )

        url = f"{base}{path}"
        headers = {"Accept": "application/json"}
        if self._agent_token:
            headers["Authorization"] = f"Bearer {self._agent_token}"

        data: bytes | None = None
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"

        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        # Bypass system HTTP proxy for direct local/host-only guest agent connections
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        timeout = timeout_sec if timeout_sec is not None else self.agent_timeout_sec

        try:
            with opener.open(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                raise VMwareAuthError(
                    f"Guest agent authentication failed (HTTP {exc.code}). Check VMWARE_AGENT_TOKEN."
                ) from exc
            body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
            raise VMBackendError(
                f"Guest agent HTTP {exc.code} on {path}: {body or exc.reason}"
            ) from exc
        except urllib.error.URLError as exc:
            raise VMwareUnreachableError(
                f"Guest agent unreachable at {base}: {exc.reason}"
            ) from exc
        except TimeoutError as exc:
            raise VMwareUnreachableError(
                f"Guest agent request timed out after {timeout}s."
            ) from exc
        except json.JSONDecodeError as exc:
            raise VMBackendError("Guest agent returned invalid JSON.") from exc

    def get_metrics(
        self,
        vm_identifier: str,
        agent_url: str | None = None,
        configured_cpu: int | None = None,
        configured_ram_mb: int | None = None,
    ) -> VMMetricsSnapshot:
        """Collect power state from vmrun and live CPU/RAM/disk metrics from guest agent."""
        power_state = "unknown"
        try:
            power_state = self.get_vm_status(vm_identifier)
        except VMBackendError:
            power_state = "unknown"

        snapshot = VMMetricsSnapshot(
            power_state=power_state,
            connection_status="powered_off" if power_state == "powered_off" else "disconnected",
            configured_cpu=configured_cpu,
            configured_ram_mb=configured_ram_mb,
            host_cpu_utilization_pct=None,  # Not exposed by vmrun CLI
            host_ram_available_mb=None,
            agent_status="not_configured" if not agent_url else "unavailable",
            metrics_source="vmrun_only",
        )

        if power_state != "powered_on" or not agent_url:
            return snapshot

        data = self._agent_request(agent_url, "/metrics", method="GET")
        guest_cpu = data.get("cpu_percent")
        ram_total = data.get("ram_total_mb")
        ram_avail = data.get("ram_available_mb")
        ram_used_pct = data.get("ram_used_percent")
        disk_used_pct = data.get("disk_used_percent")

        # Compute available capacity strictly from live guest utilization (never raw configured!)
        nexus_avail_cpu: float | None = None
        if configured_cpu is not None and guest_cpu is not None:
            nexus_avail_cpu = round(max(0.0, configured_cpu * (1.0 - float(guest_cpu) / 100.0)), 2)

        nexus_avail_ram_gb: float | None = None
        if ram_avail is not None:
            nexus_avail_ram_gb = round(max(0.0, float(ram_avail) / 1024.0), 2)

        snapshot.connection_status = "connected"
        snapshot.guest_cpu_utilization_pct = float(guest_cpu) if guest_cpu is not None else None
        snapshot.guest_ram_total_mb = float(ram_total) if ram_total is not None else None
        snapshot.guest_ram_available_mb = float(ram_avail) if ram_avail is not None else None
        snapshot.guest_ram_used_pct = float(ram_used_pct) if ram_used_pct is not None else None
        snapshot.guest_disk_used_pct = float(disk_used_pct) if disk_used_pct is not None else None
        snapshot.guest_network_status = str(data.get("network_status", "connected"))
        snapshot.nexus_available_cpu = nexus_avail_cpu
        snapshot.nexus_available_ram_gb = nexus_avail_ram_gb
        snapshot.agent_status = "online"
        snapshot.metrics_source = str(data.get("source", "guest_agent"))
        snapshot.extra = {
            "docker_available": bool(data.get("docker_available", False)),
            "hostname": data.get("hostname"),
            "os": data.get("os"),
            "cpu_count": data.get("cpu_count"),
        }
        return snapshot

    def dispatch_workload(
        self,
        agent_url: str,
        workload_type: str,
        parameters: dict[str, Any],
        timeout_sec: int = 30,
    ) -> dict[str, Any]:
        """Dispatch a controlled allow-listed Python workload to the guest agent."""
        if workload_type not in ALLOWED_WORKLOAD_TYPES:
            raise VMBackendError(
                f"Workload '{workload_type}' is not allowed. "
                f"Permitted workloads: {sorted(ALLOWED_WORKLOAD_TYPES)}"
            )
        return self._agent_request(
            agent_url=agent_url,
            path="/jobs/execute",
            method="POST",
            payload={"workload_type": workload_type, "parameters": parameters or {}},
            timeout_sec=timeout_sec,
        )
