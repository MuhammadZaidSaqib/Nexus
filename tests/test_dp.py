"""Unit tests for Multi-Resource 0/1 Knapsack Dynamic Programming engine."""

from algorithms.dynamic_programming.multi_resource_knapsack import (
    dp_select_and_schedule,
    solve_multi_resource_knapsack,
    solve_multi_resource_knapsack_optimized,
)


def test_dp_empty_task_list() -> None:
    res = solve_multi_resource_knapsack([], cpu_capacity=4, ram_capacity=8)
    assert res.selected_task_ids == []
    assert res.total_profit == 0
    assert res.total_cpu == 0
    assert res.total_ram == 0
    assert res.remaining_cpu == 4
    assert res.remaining_ram == 8


def test_dp_single_task_fits_and_exceeds() -> None:
    task = [{"task_id": 10, "name": "Single", "cpu_required": 3, "ram_required": 6, "execution_time": 2, "deadline": 5, "profit": 55}]
    fit = solve_multi_resource_knapsack(task, cpu_capacity=4, ram_capacity=8)
    assert fit.selected_task_ids == [10]
    assert fit.total_profit == 55

    no_fit = solve_multi_resource_knapsack(task, cpu_capacity=2, ram_capacity=8)
    assert no_fit.selected_task_ids == []
    assert no_fit.total_profit == 0


def test_dp_all_tasks_fit() -> None:
    tasks = [
        {"task_id": 1, "cpu_required": 1, "ram_required": 2, "execution_time": 2, "deadline": 10, "profit": 20},
        {"task_id": 2, "cpu_required": 2, "ram_required": 3, "execution_time": 3, "deadline": 10, "profit": 35},
    ]
    res = solve_multi_resource_knapsack(tasks, cpu_capacity=5, ram_capacity=10)
    assert res.selected_task_ids == [1, 2]
    assert res.total_profit == 55
    assert res.total_cpu == 3
    assert res.total_ram == 5


def test_dp_no_task_fits() -> None:
    tasks = [
        {"task_id": 1, "cpu_required": 5, "ram_required": 2, "execution_time": 2, "deadline": 10, "profit": 40},
        {"task_id": 2, "cpu_required": 2, "ram_required": 12, "execution_time": 3, "deadline": 10, "profit": 60},
    ]
    res = solve_multi_resource_knapsack(tasks, cpu_capacity=4, ram_capacity=8)
    assert res.selected_task_ids == []
    assert res.total_profit == 0


def test_dp_cpu_binding_and_ram_binding() -> None:
    tasks = [
        {"task_id": 1, "cpu_required": 4, "ram_required": 1, "execution_time": 2, "deadline": 10, "profit": 50},
        {"task_id": 2, "cpu_required": 2, "ram_required": 1, "execution_time": 2, "deadline": 10, "profit": 35},
        {"task_id": 3, "cpu_required": 2, "ram_required": 1, "execution_time": 2, "deadline": 10, "profit": 35},
    ]
    # CPU=4 is binding: {2, 3} gives profit 70 > {1} profit 50
    cpu_bound = solve_multi_resource_knapsack(tasks, cpu_capacity=4, ram_capacity=10)
    assert cpu_bound.selected_task_ids == [2, 3]
    assert cpu_bound.total_profit == 70
    assert cpu_bound.total_cpu <= 4

    ram_tasks = [
        {"task_id": 1, "cpu_required": 1, "ram_required": 8, "execution_time": 2, "deadline": 10, "profit": 60},
        {"task_id": 2, "cpu_required": 1, "ram_required": 4, "execution_time": 2, "deadline": 10, "profit": 45},
        {"task_id": 3, "cpu_required": 1, "ram_required": 4, "execution_time": 2, "deadline": 10, "profit": 45},
    ]
    # RAM=8 is binding: {2, 3} gives profit 90 > {1} profit 60
    ram_bound = solve_multi_resource_knapsack(ram_tasks, cpu_capacity=10, ram_capacity=8)
    assert ram_bound.selected_task_ids == [2, 3]
    assert ram_bound.total_profit == 90
    assert ram_bound.total_ram <= 8


def test_dp_optimized_matches_standard_3d_backtracking() -> None:
    tasks = [
        {"task_id": 1, "cpu_required": 2, "ram_required": 4, "execution_time": 3, "deadline": 10, "profit": 40},
        {"task_id": 2, "cpu_required": 3, "ram_required": 5, "execution_time": 4, "deadline": 12, "profit": 65},
        {"task_id": 3, "cpu_required": 4, "ram_required": 4, "execution_time": 5, "deadline": 15, "profit": 70},
        {"task_id": 4, "cpu_required": 1, "ram_required": 3, "execution_time": 2, "deadline": 8, "profit": 25},
    ]
    std = solve_multi_resource_knapsack(tasks, cpu_capacity=6, ram_capacity=10)
    opt = solve_multi_resource_knapsack_optimized(tasks, cpu_capacity=6, ram_capacity=10)
    assert std.total_profit == opt.total_profit
    assert std.selected_task_ids == opt.selected_task_ids
    assert opt.total_cpu <= 6
    assert opt.total_ram <= 10


def test_dp_select_and_schedule_workflow() -> None:
    tasks = [
        {"task_id": 1, "name": "A", "cpu_required": 2, "ram_required": 4, "execution_time": 3, "deadline": 10, "profit": 40},
        {"task_id": 2, "name": "B", "cpu_required": 4, "ram_required": 6, "execution_time": 4, "deadline": 12, "profit": 80},
        {"task_id": 3, "name": "C", "cpu_required": 4, "ram_required": 8, "execution_time": 4, "deadline": 15, "profit": 50},
    ]
    vms = [
        {"vm_id": 1, "name": "VM-1", "total_cpu": 6, "total_ram": 10, "processing_speed": 1.0, "cost_per_unit": 2.0, "status": "available"}
    ]
    ks, sched = dp_select_and_schedule(tasks, vms)
    assert ks.selected_task_ids == [1, 2]
    assert ks.total_profit == 120
    by_id = {d.task_id: d for d in sched.decisions}
    assert by_id[1].completion_status == "completed"
    assert by_id[2].completion_status == "completed"
    assert by_id[3].completion_status == "rejected"
