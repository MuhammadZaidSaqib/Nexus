"""High-level cloud simulator orchestrator."""

from __future__ import annotations

from typing import Any, Iterable
from simulator.execution_simulator import SimulationReport, run_execution_simulation
from simulator.task_generator import generate_tasks


class CloudSimulator:
    """Coordinates dataset creation and deterministic scheduling simulations."""

    def simulate(
        self,
        tasks: Iterable[Any],
        vms: Iterable[Any],
        algorithm: str = "edf",
        vm_strategy: str = "min_completion_time",
        execution_model: str = "sequential",
        cpu_capacity: int | None = None,
        ram_capacity: int | None = None,
    ) -> SimulationReport:
        """Execute a simulation over provided tasks and VMs."""
        return run_execution_simulation(
            tasks=tasks,
            vms=vms,
            algorithm=algorithm,
            vm_strategy=vm_strategy,
            execution_model=execution_model,
            cpu_capacity=cpu_capacity,
            ram_capacity=ram_capacity,
        )

    def simulate_generated_workload(
        self,
        vms: Iterable[Any],
        count: int = 10,
        pattern: str = "mixed",
        seed: int = 42,
        algorithm: str = "edf",
        vm_strategy: str = "min_completion_time",
        execution_model: str = "sequential",
    ) -> SimulationReport:
        """Generate a reproducible workload and immediately run a simulation."""
        raw_tasks = generate_tasks(count=count, pattern=pattern, seed=seed)
        tasks_with_ids = [
            {"task_id": idx, **task} for idx, task in enumerate(raw_tasks, start=1)
        ]
        return self.simulate(
            tasks=tasks_with_ids,
            vms=vms,
            algorithm=algorithm,
            vm_strategy=vm_strategy,
            execution_model=execution_model,
        )
