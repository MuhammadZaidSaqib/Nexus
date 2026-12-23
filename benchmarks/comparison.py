"""Algorithm comparison and Best/Expected/Worst case benchmark runner."""

from __future__ import annotations

from typing import Any, Iterable
from benchmarks.complexity import SCENARIO_DESCRIPTIONS, get_complexity_profile
from simulator.execution_simulator import run_execution_simulation
from simulator.task_generator import generate_tasks

DEFAULT_BENCHMARK_VMS: list[dict[str, Any]] = [
    {
        "vm_id": 1,
        "name": "VM-01",
        "total_cpu": 4,
        "total_ram": 8,
        "processing_speed": 1.0,
        "cost_per_unit": 2.0,
        "status": "available",
    },
    {
        "vm_id": 2,
        "name": "VM-02",
        "total_cpu": 8,
        "total_ram": 16,
        "processing_speed": 1.5,
        "cost_per_unit": 3.5,
        "status": "available",
    },
    {
        "vm_id": 3,
        "name": "VM-03",
        "total_cpu": 2,
        "total_ram": 4,
        "processing_speed": 0.8,
        "cost_per_unit": 1.0,
        "status": "available",
    },
]


def build_scenario_tasks(
    scenario: str = "expected_case",
    size: int = 20,
    seed: int = 42,
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Create a reproducible workload tailored for best, expected, or worst case."""
    key = scenario.strip().lower()
    if key == "best_case":
        raw = generate_tasks(count=size, pattern="uniform", seed=seed, name_prefix="Best")
        for item in raw:
            item["cpu_required"] = 2
            item["ram_required"] = 4
            item["deadline"] = item["arrival_time"] + item["execution_time"] + 30
    elif key == "worst_case":
        raw = generate_tasks(count=size, pattern="tight_deadlines", seed=seed, name_prefix="Worst")
        for idx, item in enumerate(raw):
            if idx % 4 == 0:
                # Inject heavy/incompatible resource contention tasks
                item["cpu_required"] = 10
                item["ram_required"] = 20
            else:
                item["cpu_required"] = max(2, item["cpu_required"])
                item["ram_required"] = max(4, item["ram_required"])
    elif key == "expected_case":
        raw = generate_tasks(count=size, pattern="mixed", seed=seed, name_prefix="Mixed")
    else:
        # Allow any direct workload pattern from task_generator
        raw = generate_tasks(count=size, pattern=key, seed=seed, name_prefix="Bench")

    tasks = [{"task_id": idx, **t} for idx, t in enumerate(raw, start=1)]
    meta = SCENARIO_DESCRIPTIONS.get(
        key,
        {
            "title": f"Custom Workload ({key})",
            "characteristics": f"Generated {size} tasks using '{key}' pattern with seed {seed}.",
            "prediction": "Performance depends on task resource fit and deadline slack.",
        },
    )
    return tasks, meta


def run_benchmark_comparison(
    algorithms: Iterable[str] = ("edf", "sjf", "priority", "dp"),
    scenario: str = "expected_case",
    size: int = 20,
    seed: int = 42,
    vms: Iterable[Any] | None = None,
    execution_model: str = "concurrent",
    vm_strategy: str = "min_completion_time",
    tasks_override: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compare selected algorithms on an identical dataset and VM pool."""
    vm_pool = list(vms) if vms is not None else list(DEFAULT_BENCHMARK_VMS)
    if tasks_override is not None:
        tasks = tasks_override
        scenario_meta = {
            "title": "Database / Custom Workload",
            "characteristics": f"{len(tasks)} persisted tasks evaluated identically across algorithms.",
            "prediction": "Comparison holds dataset and VM capacities constant.",
        }
    else:
        tasks, scenario_meta = build_scenario_tasks(scenario=scenario, size=size, seed=seed)

    results: list[dict[str, Any]] = []
    for algo in algorithms:
        algo_key = algo.strip().lower()
        try:
            report = run_execution_simulation(
                tasks=tasks,
                vms=vm_pool,
                algorithm=algo_key,
                vm_strategy=vm_strategy,
                execution_model=execution_model,
            )
            profile = get_complexity_profile(report.algorithm_name)
            entry = {
                "algorithm_key": algo_key,
                "algorithm_name": report.algorithm_name,
                "status": "completed",
                "metrics": report.metrics,
                "complexity": profile,
                "knapsack_summary": report.knapsack_summary,
                "comparison_note": (
                    "Subset optimization + VM assignment"
                    if algo_key in {"dp", "dp_knapsack"}
                    else "Direct multi-VM greedy scheduling"
                ),
            }
        except ValueError as exc:
            entry = {
                "algorithm_key": algo_key,
                "algorithm_name": algo_key.upper(),
                "status": "skipped",
                "error": str(exc),
                "metrics": None,
                "complexity": get_complexity_profile(algo_key.upper()),
            }
        results.append(entry)

    return {
        "scenario": scenario,
        "scenario_meta": scenario_meta,
        "workload_size": len(tasks),
        "seed": seed,
        "execution_model": execution_model,
        "vm_strategy": vm_strategy,
        "vm_count": len(vm_pool),
        "results": results,
    }
