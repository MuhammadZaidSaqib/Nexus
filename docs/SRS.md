# Software Requirements Specification (SRS) — NEXUS Cloud

## 1. Introduction

**NEXUS Cloud** is a local algorithmic cloud resource allocation and task scheduling simulator designed for Design and Analysis of Algorithms (COMP 222 CCP) and cloud systems education. It does **not** connect to or provision real AWS, Azure, or Google Cloud resources.

## 2. Functional Requirements

1. **Task Management (`FR-1`)**: Create, edit, delete, search, and filter tasks by status/priority; import CSV/JSON datasets; generate reproducible datasets across configurable sizes (`10, 50, 100, 500, 1000`) and 9 workload patterns using deterministic random seeds.
2. **Virtual Machine Management (`FR-2`)**: Add, edit, delete, and seed simulated VMs with `total_cpu`, `total_ram`, `processing_speed`, `cost_per_unit`, and `status`; distinguish `sequential` vs. `concurrent` resource reservations and enforce zero over-allocation.
3. **Greedy Scheduling (`FR-3`)**: Support Earliest Deadline First (EDF), Shortest Job First (SJF), and Highest Priority First with decoupled VM selection strategies (`min_completion_time`, `best_fit`, `min_cost`, `first_fit`).
4. **Dynamic Programming (`FR-4`)**: Implement Multi-Resource 0/1 Knapsack (`DP[i][c][r]`) maximizing profit under CPU and RAM constraints with backtracking reconstruction and `O(C * R)` space-optimized variant, paired with VM assignment.
5. **Graph Scheduling (`FR-5`)**: Represent task dependencies as an adjacency-list DAG, detect cycles in `O(V + E)`, perform Kahn's topological sort, and compute Critical Path Method (CPM) bounds.
6. **Simulation & Benchmarking (`FR-6`)**: Evaluate runs on a deterministic simulation clock; compute CPU/RAM utilization, makespan, throughput, cost, and deadline violations; compare best, expected, and worst-case scenarios; export CSV and Markdown/JSON reports.

## 3. Non-Functional Requirements

- **Security**: Backend input validation on every API route, SQLAlchemy parameterized queries, SQLite foreign keys enforced (`PRAGMA foreign_keys=ON`), environment-based `SECRET_KEY`, and `DEBUG=False` default.
- **Reproducibility**: Deterministic seeds and identical dataset comparisons across algorithms.
- **Modularity**: Strict separation between `algorithms/`, `simulator/`, `benchmarks/`, `app/services/`, `app/routes/`, and `app/templates/`.
