# NEXUS Cloud

**Intelligent Cloud Resource Allocation & Scheduling Simulator (with Optional VMware Workstation Integration)**

> **Important:** NEXUS Cloud does **not** allocate or manage AWS, Azure, or Google Cloud infrastructure. By default it runs a local algorithmic **simulator**, with an **optional VMware Workstation backend** for monitoring and executing controlled Python workloads on local registered VMs (e.g., Kali Linux / Ubuntu).

---

## 1. Project Overview & Problem Statement

Modern cloud platforms receive heterogeneous computational tasks requiring varying CPU cores, RAM, execution times, deadlines, priorities, and profits. Poor scheduling causes resource wastage, overloaded VMs, missed deadlines, and higher operational cost. NEXUS Cloud implements, simulates, visualizes, and benchmarks Greedy, Dynamic Programming, and Graph-based scheduling algorithms in an interactive Flask + SQLite web platform — and can optionally connect to real local VMware Workstation virtual machines.

## 2. Features

- **Task & Dataset Management**: Full CRUD, JSON/CSV import, and reproducible seeded generator (`10, 50, 100, 500, 1000` tasks across 9 workload patterns).
- **VM Capacity Management**: Simulated VMs supporting both `sequential` and `concurrent` reservation timelines with strict CPU/RAM capacity enforcement.
- **Optional VMware Workstation Integration**:
  - `VMManager` backend abstraction (`SimulatedVMBackend` + `VMwareBackend` using `vmrun`).
  - Explicit VM discovery & registration (never auto-registers or modifies host VMs) plus in-place **Edit** support (`PUT /api/vmware/vms/<id>`).
  - Real lifecycle controls (`power_on`, `power_off`, `shutdown`, `reboot`, `suspend`, `resume`) with confirmation guards for disruptive actions.
  - Authenticated Python guest worker agent (`agent/nexus_guest_agent.py`) reporting **real live guest CPU %, RAM %, disk %, and free pool**, auto-syncing configured VM capacity, and executing **allow-listed Python workloads** (`prime_count`, `matrix_multiply`, `sort_benchmark`, `hash_compute`, `sleep_probe`) with optional Docker isolation.
- **Live Dashboard & Unified History**:
  - Separate **Simulated** vs **Real VMware** capacity summary on `/vms` with always-on **5-second live auto-refresh**.
  - Live auto-refreshing **VMware Resource Monitor** line chart (`Chart.js`) on `/` in the Gallery Vermilion theme.
  - Unified **Activity Log** (`/`) and **Saved Simulation & VMware Runs** (`/scheduler`) with clear **`SIMULATED`** / **`REAL VMWARE`** badges, real wall-clock `START`/`FINISH` timestamps, and **`View`** inspection.
  - **Real VMware Job Executions** section on `/reports`.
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
| Real VM Backend *(Optional)* | VMware Workstation (`vmrun`) + Python Guest Agent (`psutil`) |
| Frontend | HTML5, CSS3, JavaScript, Bootstrap 5, Chart.js 4 |
| Testing | pytest |

## 4. Architecture Diagram

```mermaid
flowchart TD
    U[User Browser] --> UI[Dashboard / Tasks / VMs / Scheduler / Algorithms / Benchmarks / Reports]
    UI --> API[Flask Routes & REST API]
    API --> SVC[Services Layer]
    SVC --> ALG[Algorithms: Greedy / DP / Graph]
    SVC --> MGR[VMManager Facade]
    MGR --> SIM[SimulatedVMBackend<br/>Deterministic Simulator]
    MGR --> VMW[VMwareBackend<br/>vmrun CLI + Guest Agent HTTP]
    VMW --> AGENT[Guest Worker Agent<br/>Kali / Ubuntu VM]
    SVC --> DB[(SQLite Database<br/>+ vmware_jobs)]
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

### Optional: Connect a Real VMware Guest VM

1. Set a shared secret token in `.env` (never commit `.env`):
   ```env
   VMWARE_AGENT_TOKEN=replace-with-random-guest-agent-token
   ```
2. Copy `agent/nexus_guest_agent.py` into your VMware guest (e.g., Kali Linux / Ubuntu) and run:
   ```bash
   pip install psutil
   export NEXUS_AGENT_TOKEN="replace-with-random-guest-agent-token"
   python3 nexus_guest_agent.py
   ```
3. Open `http://127.0.0.1:5000/vms#vmware-section` → **Discover Host VMs** → click **Use** → enter `http://<GUEST_IP>:7100` → click **Register VMware VM**.

See [VMWARE_INTEGRATION.md](docs/VMWARE_INTEGRATION.md) for full setup, security, and Docker isolation details.

## 7. API Overview

- **Dashboard**: `GET /api/dashboard/stats`, `GET /health`
- **Tasks**: `GET /api/tasks`, `POST /api/tasks`, `PUT /api/tasks/<id>`, `DELETE /api/tasks/<id>`, `POST /api/tasks/generate`, `POST /api/tasks/import`
- **Virtual Machines**: `GET /api/vms`, `POST /api/vms`, `PUT /api/vms/<id>`, `DELETE /api/vms/<id>`, `POST /api/vms/seed`, `POST /api/vms/reset`
- **VMware Integration (Optional)**: `GET /api/vmware/status`, `GET /api/vmware/discover`, `POST /api/vmware/register`, `GET /api/vmware/vms`, `GET /api/vmware/vms/<id>`, `PUT /api/vmware/vms/<id>`, `POST /api/vmware/vms/<id>/refresh`, `POST /api/vmware/vms/<id>/lifecycle`, `PATCH /api/vmware/vms/<id>/scheduling`, `POST /api/vmware/jobs/dispatch`, `GET /api/vmware/jobs`
- **Scheduling & Algorithms**: `POST /api/schedule/greedy`, `POST /api/schedule/dp`, `GET /api/schedule/results`, `GET /api/schedule/results/<id>`, `POST /api/algorithms/dp-trace`, `POST /api/algorithms/dag-analyze`
- **Benchmarks & Reports**: `POST /api/benchmarks/run`, `GET /api/benchmarks/results`, `GET /api/benchmarks/export`, `GET /api/reports/experiment/<id>`, `GET /api/reports/run/<id>`

## 8. Testing

```powershell
pytest -v
```

*(VMware unit/API tests in `tests/test_vmware.py` mock `vmrun` and guest-agent HTTP calls so they run deterministically without requiring a powered-on VMware guest.)*

## 9. Documentation

- [VMWARE_INTEGRATION.md](docs/VMWARE_INTEGRATION.md)
- [SRS.md](docs/SRS.md)
- [ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [ALGORITHMS.md](docs/ALGORITHMS.md)
- [COMPLEXITY_ANALYSIS.md](docs/COMPLEXITY_ANALYSIS.md)
- [USER_GUIDE.md](docs/USER_GUIDE.md)

## 10. Limitations & Future Improvements

- Supports local VMware Workstation (`vmrun`); ESXi / vSphere API backend is not yet implemented.
- `vmrun` does not expose host physical CPU/RAM utilization directly (shown as `N/A` / `null` rather than fabricated).
- No public cloud provisioning (AWS / Azure / GCP).
- Future extensions: preemptive scheduling, heterogeneous GPU resources, and WebSocket streaming.
