"""Unit tests for Performance Benchmarking and Complexity Profiles."""

from benchmarks.comparison import run_benchmark_comparison
from benchmarks.complexity import get_complexity_profile


def test_benchmark_comparison_runs_all_algorithms_on_identical_dataset() -> None:
    out = run_benchmark_comparison(
        algorithms=["edf", "sjf", "priority", "dp"],
        scenario="expected_case",
        size=15,
        seed=42,
        execution_model="concurrent",
    )
    assert out["workload_size"] == 15
    assert len(out["results"]) == 4
    for entry in out["results"]:
        assert entry["status"] == "completed"
        assert entry["metrics"]["total_tasks"] == 15
        assert entry["metrics"]["algorithm_runtime_ms"] >= 0.0


def test_best_vs_worst_case_behavior_differences() -> None:
    best = run_benchmark_comparison(
        algorithms=["edf"],
        scenario="best_case",
        size=12,
        seed=42,
        execution_model="concurrent",
    )
    worst = run_benchmark_comparison(
        algorithms=["edf"],
        scenario="worst_case",
        size=12,
        seed=42,
        execution_model="concurrent",
    )
    best_m = best["results"][0]["metrics"]
    worst_m = worst["results"][0]["metrics"]
    assert best_m["rejected_tasks"] == 0
    assert worst_m["rejected_tasks"] > 0
    assert worst_m["deadline_violations"] >= best_m["deadline_violations"]


def test_complexity_profile_lookup() -> None:
    edf_prof = get_complexity_profile("EDF")
    dp_prof = get_complexity_profile("DP_Knapsack")
    assert "n log n" in edf_prof["expected_case_time"]
    assert "C * R" in dp_prof["expected_case_time"]
