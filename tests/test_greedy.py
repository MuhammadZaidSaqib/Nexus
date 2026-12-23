"""Unit tests for Greedy scheduling algorithms (EDF, SJF, Priority, VM Allocator)."""

from algorithms.greedy.edf import order_tasks_edf, schedule_edf
from algorithms.greedy.priority import order_tasks_priority, schedule_priority
from algorithms.greedy.sjf import order_tasks_sjf, schedule_sjf


SAMPLE_VMS = [
    {"vm_id": 1, "name": "VM-Small", "total_cpu": 2, "total_ram": 4, "processing_speed": 1.0, "cost_per_unit": 1.0, "status": "available"},
    {"vm_id": 2, "name": "VM-Large", "total_cpu": 4, "total_ram": 8, "processing_speed": 2.0, "cost_per_unit": 3.0, "status": "available"},
]


def test_edf_orders_earliest_deadlines_first() -> None:
    tasks = [
        {"task_id": 1, "name": "Late", "cpu_required": 1, "ram_required": 1, "execution_time": 2, "deadline": 20, "priority": 5},
        {"task_id": 2, "name": "Earliest", "cpu_required": 1, "ram_required": 1, "execution_time": 2, "deadline": 5, "priority": 1},
        {"task_id": 3, "name": "Mid", "cpu_required": 1, "ram_required": 1, "execution_time": 2, "deadline": 12, "priority": 3},
    ]
    ordered = order_tasks_edf(tasks)
    assert [t.task_id for t in ordered] == [2, 3, 1]


def test_sjf_orders_shortest_execution_first() -> None:
    tasks = [
        {"task_id": 1, "name": "Long", "cpu_required": 1, "ram_required": 1, "execution_time": 10, "deadline": 20},
        {"task_id": 2, "name": "Short", "cpu_required": 1, "ram_required": 1, "execution_time": 2, "deadline": 20},
        {"task_id": 3, "name": "Med", "cpu_required": 1, "ram_required": 1, "execution_time": 5, "deadline": 20},
    ]
    ordered = order_tasks_sjf(tasks)
    assert [t.task_id for t in ordered] == [2, 3, 1]


def test_priority_orders_highest_priority_with_deterministic_tie_break() -> None:
    tasks = [
        {"task_id": 1, "name": "Low", "cpu_required": 1, "ram_required": 1, "execution_time": 3, "deadline": 10, "priority": 1},
        {"task_id": 2, "name": "HighLaterDeadline", "cpu_required": 1, "ram_required": 1, "execution_time": 3, "deadline": 15, "priority": 5},
        {"task_id": 3, "name": "HighEarlierDeadline", "cpu_required": 1, "ram_required": 1, "execution_time": 3, "deadline": 8, "priority": 5},
    ]
    ordered = order_tasks_priority(tasks)
    assert [t.task_id for t in ordered] == [3, 2, 1]


def test_incompatible_tasks_are_rejected() -> None:
    tasks = [
        {"task_id": 1, "name": "OversizedCPU", "cpu_required": 16, "ram_required": 4, "execution_time": 2, "deadline": 10},
        {"task_id": 2, "name": "OversizedRAM", "cpu_required": 2, "ram_required": 64, "execution_time": 2, "deadline": 10},
        {"task_id": 3, "name": "Valid", "cpu_required": 2, "ram_required": 4, "execution_time": 2, "deadline": 10},
    ]
    result = schedule_edf(tasks, SAMPLE_VMS)
    by_id = {d.task_id: d for d in result.decisions}
    assert by_id[1].completion_status == "rejected"
    assert by_id[2].completion_status == "rejected"
    assert by_id[3].completion_status == "completed"


def test_concurrent_execution_never_exceeds_vm_cpu_or_ram_capacity() -> None:
    single_vm = [
        {"vm_id": 1, "name": "VM-Cap", "total_cpu": 4, "total_ram": 8, "processing_speed": 1.0, "cost_per_unit": 1.0, "status": "available"}
    ]
    tasks = [
        {"task_id": i, "name": f"T-{i}", "cpu_required": 3, "ram_required": 5, "execution_time": 4, "deadline": 30, "arrival_time": 0}
        for i in range(1, 5)
    ]
    result = schedule_sjf(tasks, single_vm, execution_model="concurrent")
    vm = result.vms[0]
    # Check at every reservation start point that summed CPU <= 4 and RAM <= 8
    for r in vm.reservations:
        t = r.start_time
        active_cpu = sum(x.cpu for x in vm.reservations if x.start_time <= t < x.finish_time)
        active_ram = sum(x.ram for x in vm.reservations if x.start_time <= t < x.finish_time)
        assert active_cpu <= vm.total_cpu
        assert active_ram <= vm.total_ram
    # Sequential/mutually incompatible concurrent pairs must not overlap
    assert len(vm.reservations) == 4


def test_deadline_violations_detected_accurately() -> None:
    single_vm = [
        {"vm_id": 1, "name": "VM-1", "total_cpu": 4, "total_ram": 8, "processing_speed": 1.0, "cost_per_unit": 1.0, "status": "available"}
    ]
    tasks = [
        {"task_id": 1, "name": "T1", "cpu_required": 2, "ram_required": 2, "execution_time": 5, "deadline": 5, "priority": 5},
        {"task_id": 2, "name": "T2", "cpu_required": 2, "ram_required": 2, "execution_time": 5, "deadline": 6, "priority": 1},
    ]
    # Sequential execution: T1 runs [0, 5] (meets 5), T2 runs [5, 10] (misses 6)
    result = schedule_priority(tasks, single_vm, execution_model="sequential")
    by_id = {d.task_id: d for d in result.decisions}
    assert by_id[1].deadline_met is True
    assert by_id[2].deadline_met is False
