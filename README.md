# NEXUS Cloud

**Intelligent Cloud Resource Allocation & Scheduling Simulator**

> **Important:** NEXUS Cloud is a local algorithmic **simulator**. It does not allocate or manage real AWS, Azure, or Google Cloud infrastructure.

---

## 1. Project Overview & Problem Statement

Modern cloud platforms receive heterogeneous computational tasks requiring varying CPU cores, RAM, execution times, deadlines, priorities, and profits. Poor scheduling causes resource wastage, overloaded VMs, missed deadlines, and higher operational cost. NEXUS Cloud implements, simulates, visualizes, and benchmarks Greedy, Dynamic Programming, and Graph-based scheduling algorithms in an interactive Flask + SQLite web platform.

## 2. Features

- **Task & Dataset Management**: Full CRUD, JSON/CSV import, and reproducible seeded generator (`10, 50, 100, 500, 1000` tasks across 9 workload patterns).
- **VM Capacity Management**: Simulated VMs supporting both `sequential` and `concurrent` reservation timelines with strict CPU/RAM capacity enforcement.
- **Greedy Engine**: Earliest Deadline First (`EDF`), Shortest Job First (`SJF`), Highest Priority First, decoupled from VM selection (`min_completion_time`, `best_fit`, `min_cost`, `first_fit`).
- **Dynamic Programming Engine**: Multi-Resource 0/1 Knapsack (`DP[i][c][r]`) with backtracking reconstruction, `O(C * R)` space-optimized variant, and two-stage VM assignment.
- **Graph Scheduling (DAG)**: Adjacency-list DAG, 3-color DFS cycle detection, Kahn's topological sort, and Critical Path Method (`O(V + E)`).
- **Benchmarking & Reporting**: Best/Expected/Worst case experiments, Chart.js comparison charts, and downloadable CSV, JSON, and Markdown reports.

## 3. Technology Stack

| Component | Technology |
| --- | --- |
| Language | Python 3.14 |
| Backend | Flask 3.0 |
| Database / ORM | SQLite + SQLAlchemy / Flask-SQLAlchemy |
| Frontend | HTML5, CSS3, JavaScript, Bootstrap 5, Chart.js 4 |
| Testing | pytest |

## 4. Architecture Diagram

```mermaid
flowchart TD
    U[User Browser] --> UI[Dashboard / Tasks / VMs / Scheduler / Benchmarks / Reports]
    UI --> API[Flask Routes & REST API]
    API --> SVC[Services Layer]
    SVC --> ALG[Algorithms: Greedy / DP / Graph]
    SVC --> SIM[Deterministic Simulator & Metrics]
    SVC --> DB[(SQLite Database)]
```

## 5. Complexity Summary

| Algorithm | Time Complexity | Space Complexity |
| --- | --- | --- |
| EDF / SJF / Priority | $O(n \log n + nm)$ | $O(n + m)$ |
| Multi-Resource 0/1 Knapsack (3D) | $O(n \times C \times R)$ | $O(n \times C \times R)$ |
| Multi-Resource 0/1 Knapsack (2D Opt) | $O(n \times C \times R)$ | $O(C \times R)$ |
| DAG Topological Sort & Critical Path | $O(V + E)$ | $O(V + E)$ |

## 6. Installation & Running

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
flask --app run.py init-db
flask --app run.py seed-db
python run.py
```

Open `http://127.0.0.1:5000`.

## 7. API Overview

- **Dashboard**: `GET /api/dashboard/stats`, `GET /health`
- **Tasks**: `GET /api/tasks`, `POST /api/tasks`, `PUT /api/tasks/<id>`, `DELETE /api/tasks/<id>`, `POST /api/tasks/generate`, `POST /api/tasks/import`
- **Virtual Machines**: `GET /api/vms`, `POST /api/vms`, `PUT /api/vms/<id>`, `DELETE /api/vms/<id>`, `POST /api/vms/seed`, `POST /api/vms/reset`
- **Scheduling & Algorithms**: `POST /api/schedule/greedy`, `POST /api/schedule/dp`, `GET /api/schedule/results`, `GET /api/schedule/results/<id>`, `POST /api/algorithms/dp-trace`, `POST /api/algorithms/dag-analyze`
- **Benchmarks & Reports**: `POST /api/benchmarks/run`, `GET /api/benchmarks/results`, `GET /api/benchmarks/export`, `GET /api/reports/experiment/<id>`, `GET /api/reports/run/<id>`

## 8. Testing

```powershell
pytest -v
```

## 9. Documentation

- [SRS.md](docs/SRS.md)
- [ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [ALGORITHMS.md](docs/ALGORITHMS.md)
- [COMPLEXITY_ANALYSIS.md](docs/COMPLEXITY_ANALYSIS.md)
- [USER_GUIDE.md](docs/USER_GUIDE.md)

## 10. Limitations & Future Improvements

- Simulated local execution only (no distributed cloud agents).
- Future extensions: preemptive scheduling, heterogeneous GPU resources, and real-time WebSocket streaming.


