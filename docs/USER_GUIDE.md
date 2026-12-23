# User Guide — NEXUS Cloud

## 1. Quick Start

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
flask --app run.py init-db
flask --app run.py seed-db
python run.py
```

Open `http://127.0.0.1:5000` in your browser.

## 2. Walkthrough

1. **Dashboard (`/`)**: View real-time KPI cards, CPU/RAM utilization charts, task status doughnut chart, algorithm comparison charts, and recent simulation runs.
2. **Tasks Manager (`/tasks`)**: Create or edit tasks manually, generate reproducible workloads (`10–1000` tasks across 9 patterns), load the sample dataset, or upload `.json`/`.csv` files.
3. **Virtual Machines (`/vms`)**: Configure simulated VMs, seed `VM-01..03`, inspect utilization, or reset available capacity.
4. **Scheduler (`/scheduler`)**: Run Greedy (`EDF`, `SJF`, `Priority`) or `DP Knapsack`, select VM placement rule (`min_completion_time`, `best_fit`, `min_cost`, `first_fit`) and execution model (`sequential` vs `concurrent`), and inspect per-task start/finish/deadline decisions.
5. **Algorithms & DAG (`/algorithms`)**: Analyze dependency DAGs (cycle detection, topological order, critical path) and step through DP state traces.
6. **Benchmarks (`/benchmarks`) & Reports (`/reports`)**: Run reproducible Best/Expected/Worst case experiments and download CSV, JSON, or Markdown reports.
