"""Virtual Machine validation and deterministic resource reservation tracking."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

VALID_VM_STATUSES = {"available", "busy", "offline"}


class VMValidationError(ValueError):
    """Raised when VM specifications or resource reservations are invalid."""


def _parse_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool):
        raise VMValidationError(f"{field_name} must be an integer, not a boolean.")
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise VMValidationError(f"{field_name} must be a valid integer.") from exc
    if isinstance(value, float) and not value.is_integer():
        raise VMValidationError(f"{field_name} must be an integer.")
    return parsed


def _parse_float(value: Any, field_name: str) -> float:
    if isinstance(value, bool):
        raise VMValidationError(f"{field_name} must be a number, not a boolean.")
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise VMValidationError(f"{field_name} must be a valid number.") from exc


def validate_vm_payload(payload: dict[str, Any], partial: bool = False) -> dict[str, Any]:
    """Validate and normalize Virtual Machine specification fields."""
    if not isinstance(payload, dict):
        raise VMValidationError("VM payload must be a JSON object.")

    if not partial:
        for field_name in ("name", "total_cpu", "total_ram"):
            if field_name not in payload or payload[field_name] is None or payload[field_name] == "":
                raise VMValidationError(f"Missing required field: {field_name}.")

    cleaned: dict[str, Any] = {}

    if "name" in payload:
        name = str(payload["name"]).strip()
        if not name:
            raise VMValidationError("VM name cannot be empty.")
        if len(name) > 120:
            raise VMValidationError("VM name cannot exceed 120 characters.")
        cleaned["name"] = name

    if "total_cpu" in payload:
        total_cpu = _parse_int(payload["total_cpu"], "total_cpu")
        if total_cpu < 1:
            raise VMValidationError("total_cpu must be at least 1 core.")
        cleaned["total_cpu"] = total_cpu

    if "available_cpu" in payload:
        avail_cpu = _parse_int(payload["available_cpu"], "available_cpu")
        if avail_cpu < 0:
            raise VMValidationError("available_cpu cannot be negative.")
        cleaned["available_cpu"] = avail_cpu
    elif "total_cpu" in cleaned and not partial:
        cleaned["available_cpu"] = cleaned["total_cpu"]

    if "total_cpu" in cleaned and "available_cpu" in cleaned:
        if cleaned["available_cpu"] > cleaned["total_cpu"]:
            raise VMValidationError("available_cpu cannot exceed total_cpu.")

    if "total_ram" in payload:
        total_ram = _parse_int(payload["total_ram"], "total_ram")
        if total_ram < 1:
            raise VMValidationError("total_ram must be at least 1 GB.")
        cleaned["total_ram"] = total_ram

    if "available_ram" in payload:
        avail_ram = _parse_int(payload["available_ram"], "available_ram")
        if avail_ram < 0:
            raise VMValidationError("available_ram cannot be negative.")
        cleaned["available_ram"] = avail_ram
    elif "total_ram" in cleaned and not partial:
        cleaned["available_ram"] = cleaned["total_ram"]

    if "total_ram" in cleaned and "available_ram" in cleaned:
        if cleaned["available_ram"] > cleaned["total_ram"]:
            raise VMValidationError("available_ram cannot exceed total_ram.")

    if "processing_speed" in payload:
        speed = _parse_float(payload["processing_speed"], "processing_speed")
        if speed <= 0:
            raise VMValidationError("processing_speed must be greater than 0.")
        cleaned["processing_speed"] = round(speed, 4)
    elif not partial:
        cleaned["processing_speed"] = 1.0

    if "cost_per_unit" in payload:
        cost = _parse_float(payload["cost_per_unit"], "cost_per_unit")
        if cost < 0:
            raise VMValidationError("cost_per_unit cannot be negative.")
        cleaned["cost_per_unit"] = round(cost, 4)
    elif not partial:
        cleaned["cost_per_unit"] = 1.0

    if "status" in payload:
        status = str(payload["status"]).strip().lower()
        if status not in VALID_VM_STATUSES:
            raise VMValidationError(
                f"Invalid status '{status}'. Must be one of: {sorted(VALID_VM_STATUSES)}."
            )
        cleaned["status"] = status
    elif not partial:
        cleaned["status"] = "available"

    return cleaned


@dataclass
class ResourceReservation:
    """Represents a reserved execution interval on a simulated VM."""

    task_id: int
    start_time: float
    finish_time: float
    cpu: int
    ram: int


@dataclass
class SimulatedVM:
    """In-memory VM capacity and timeline tracker for deterministic simulation.

    Supports both:
    - sequential execution: one task executes at a time; resources release at finish_time.
    - concurrent execution: multiple tasks overlap while summed CPU/RAM <= total capacity.
    """

    vm_id: int
    name: str
    total_cpu: int
    total_ram: int
    processing_speed: float = 1.0
    cost_per_unit: float = 1.0
    status: str = "available"
    available_cpu: int | None = None
    available_ram: int | None = None
    next_free_time: float = 0.0
    reservations: list[ResourceReservation] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.available_cpu is None:
            self.available_cpu = self.total_cpu
        if self.available_ram is None:
            self.available_ram = self.total_ram

    def can_fit_capacity(self, cpu_required: int, ram_required: int) -> bool:
        """Check whether VM total capacity can ever host the task."""
        if self.status == "offline":
            return False
        return cpu_required <= self.total_cpu and ram_required <= self.total_ram

    def estimate_duration(self, execution_time: int) -> float:
        """Calculate simulated execution duration adjusted by VM speed."""
        return round(execution_time / self.processing_speed, 4)

    def find_earliest_start(
        self,
        cpu_required: int,
        ram_required: int,
        arrival_time: int,
        duration: float,
        execution_model: str = "sequential",
    ) -> float | None:
        """Compute the earliest valid start time for the given execution model."""
        if not self.can_fit_capacity(cpu_required, ram_required):
            return None

        if execution_model == "sequential":
            return max(float(arrival_time), self.next_free_time)

        if execution_model != "concurrent":
            raise VMValidationError(f"Unsupported execution_model: {execution_model}")

        # Candidate start times: arrival_time and every reservation finish time >= arrival_time
        candidates = sorted(
            {float(arrival_time)}
            | {r.finish_time for r in self.reservations if r.finish_time >= arrival_time}
        )

        for candidate in candidates:
            end_time = candidate + duration
            # Check resource usage across the entire [candidate, end_time) interval
            if self._interval_fits(candidate, end_time, cpu_required, ram_required):
                return candidate
        return None

    def _interval_fits(
        self, start: float, end: float, cpu_required: int, ram_required: int
    ) -> bool:
        """Verify CPU and RAM never exceed VM capacity at any point in [start, end)."""
        overlapping = [
            r for r in self.reservations if r.start_time < end and r.finish_time > start
        ]
        if not overlapping:
            return cpu_required <= self.total_cpu and ram_required <= self.total_ram

        # Check usage at every active interval boundary inside [start, end)
        check_points = {start} | {
            r.start_time for r in overlapping if start <= r.start_time < end
        }
        for t in check_points:
            used_cpu = sum(r.cpu for r in overlapping if r.start_time <= t < r.finish_time)
            used_ram = sum(r.ram for r in overlapping if r.start_time <= t < r.finish_time)
            if used_cpu + cpu_required > self.total_cpu:
                return False
            if used_ram + ram_required > self.total_ram:
                return False
        return True

    def reserve(
        self,
        task_id: int,
        cpu_required: int,
        ram_required: int,
        start_time: float,
        finish_time: float,
        execution_model: str = "sequential",
    ) -> None:
        """Reserve resources on this VM across [start_time, finish_time]."""
        if not self.can_fit_capacity(cpu_required, ram_required):
            raise VMValidationError(
                f"Task {task_id} exceeds capacity of VM {self.name}."
            )
        if execution_model == "sequential":
            self.next_free_time = max(self.next_free_time, finish_time)
        elif not self._interval_fits(start_time, finish_time, cpu_required, ram_required):
            raise VMValidationError(
                f"Concurrent reservation conflict on VM {self.name} for task {task_id}."
            )

        self.reservations.append(
            ResourceReservation(
                task_id=task_id,
                start_time=start_time,
                finish_time=finish_time,
                cpu=cpu_required,
                ram=ram_required,
            )
        )

    def utilization_at(self, time_point: float) -> tuple[float, float]:
        """Return instantaneous (cpu_pct, ram_pct) at a given simulation clock tick."""
        used_cpu = sum(
            r.cpu for r in self.reservations if r.start_time <= time_point < r.finish_time
        )
        used_ram = sum(
            r.ram for r in self.reservations if r.start_time <= time_point < r.finish_time
        )
        cpu_pct = (used_cpu / self.total_cpu) * 100 if self.total_cpu > 0 else 0.0
        ram_pct = (used_ram / self.total_ram) * 100 if self.total_ram > 0 else 0.0
        return round(cpu_pct, 2), round(ram_pct, 2)
