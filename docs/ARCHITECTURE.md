# System Architecture — NEXUS Cloud

## Layered Architecture

```mermaid
flowchart TD
    UI[Light-Themed SaaS UI<br/>Bootstrap 5 + Chart.js] --> ROUTES[Flask Blueprints<br/>dashboard / tasks / vms / scheduling / benchmarks / reports]
    ROUTES --> SERVICES[Service Layer<br/>task_service / vm_service / scheduling_service / benchmark_service]
    SERVICES --> ALGS[Algorithm Engines<br/>Greedy EDF/SJF/Priority | DP Knapsack | DAG CPM]
    SERVICES --> SIM[Simulation & Evaluation<br/>CloudSimulator / ExecutionSimulator / ResourceMetrics]
    SERVICES --> DB[(SQLite via SQLAlchemy<br/>tasks, virtual_machines, scheduling_runs, scheduling_results, experiments)]
```

## Module Responsibilities

- **`algorithms/`**: Pure, Flask-independent algorithm implementations (`greedy/`, `dynamic_programming/`, `graph/`). Independently testable via `pytest`.
- **`simulator/`**: Task validation & seeded generation (`task_generator.py`), deterministic VM reservation timelines (`vm_manager.py`), clock-driven execution (`execution_simulator.py`), and orchestrator (`cloud_simulator.py`).
- **`benchmarks/`**: Standardized metric equations (`resource_metrics.py`), runtime timing (`runtime.py`), CLO 1–3 theoretical profiles (`complexity.py`), and multi-algorithm scenario runner (`comparison.py`).
- **`app/`**: Flask application factory, SQLAlchemy ORM models, service orchestration, REST API blueprints, and Bootstrap 5 + Chart.js dashboard views.
