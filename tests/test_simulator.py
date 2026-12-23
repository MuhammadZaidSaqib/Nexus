"""Unit tests for TaskGenerator, VMManager, and CloudSimulator."""

import pytest
from simulator.cloud_simulator import CloudSimulator
from simulator.task_generator import (
    TaskValidationError,
    generate_tasks,
    parse_tasks_from_csv,
    parse_tasks_from_json,
    validate_task_payload,
)
from simulator.vm_manager import VMValidationError, validate_vm_payload


def test_task_generator_is_reproducible_with_same_seed() -> None:
    run_a = generate_tasks(count=50, pattern="mixed", seed=1234)
    run_b = generate_tasks(count=50, pattern="mixed", seed=1234)
    run_c = generate_tasks(count=50, pattern="mixed", seed=9999)
    assert run_a == run_b
    assert run_a != run_c


def test_task_validation_rejects_negative_or_invalid_fields() -> None:
    with pytest.raises(TaskValidationError):
        validate_task_payload(
            {"name": "Bad", "cpu_required": -1, "ram_required": 2, "execution_time": 3, "deadline": 5}
        )
    with pytest.raises(TaskValidationError):
        validate_task_payload(
            {"name": "BadDeadline", "cpu_required": 1, "ram_required": 2, "execution_time": 3, "arrival_time": 10, "deadline": 5}
        )


def test_csv_and_json_import_parsers() -> None:
    csv_text = (
        "name,cpu_required,ram_required,execution_time,deadline,priority,profit,arrival_time\n"
        "CSV-1,2,4,5,12,4,50,0\n"
        "CSV-2,1,2,3,8,2,30,1\n"
    )
    parsed_csv = parse_tasks_from_csv(csv_text)
    assert len(parsed_csv) == 2
    assert parsed_csv[0]["name"] == "CSV-1"

    json_text = '[{"name": "J-1", "cpu_required": 2, "ram_required": 4, "execution_time": 4, "deadline": 10}]'
    parsed_json = parse_tasks_from_json(json_text)
    assert len(parsed_json) == 1
    assert parsed_json[0]["name"] == "J-1"


def test_vm_validation_rejects_invalid_capacity() -> None:
    with pytest.raises(VMValidationError):
        validate_vm_payload({"name": "VM-X", "total_cpu": 4, "available_cpu": 6, "total_ram": 8})
    with pytest.raises(VMValidationError):
        validate_vm_payload({"name": "VM-Y", "total_cpu": 4, "total_ram": 8, "processing_speed": 0})


def test_cloud_simulator_end_to_end() -> None:
    vms = [
        {"vm_id": 1, "name": "VM-01", "total_cpu": 4, "total_ram": 8, "processing_speed": 1.0, "cost_per_unit": 2.0, "status": "available"},
        {"vm_id": 2, "name": "VM-02", "total_cpu": 8, "total_ram": 16, "processing_speed": 1.5, "cost_per_unit": 3.5, "status": "available"},
    ]
    sim = CloudSimulator()
    report = sim.simulate_generated_workload(vms=vms, count=10, pattern="uniform", seed=7, algorithm="edf", execution_model="concurrent")
    assert report.metrics["total_tasks"] == 10
    assert report.metrics["scheduled_tasks"] == 10
    assert report.metrics["cpu_utilization"] > 0
    assert report.metrics["total_cost"] > 0
