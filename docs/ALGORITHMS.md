# Algorithms Documentation — NEXUS Cloud

## 1. Earliest Deadline First (EDF)

- **Purpose**: Prioritize urgent tasks with the smallest completion deadline.
- **Input / Output**: List of `TaskSpec` tasks and `SimulatedVM` nodes -> `GreedyScheduleResult` with per-task VM assignment, start/finish times, deadline status, and cost.
- **Pseudocode**:
  1. Sort tasks by `(deadline, arrival_time, execution_time, task_id)`.
  2. For each task, scan all online VMs and select the compatible VM minimizing the chosen objective (`min_completion_time`, `best_fit`, `min_cost`, or `first_fit`).
  3. If no VM fits `(cpu_required, ram_required)`, mark task `rejected`; otherwise reserve interval `[start, finish]`.
- **Complexity**: Best/Expected/Worst Time `O(n log n + nm)`, Space `O(n + m)`.
- **Example**: Task A (`deadline=8`, `exec=3`) runs before Task B (`deadline=15`, `exec=2`) even though B is shorter, protecting A's tighter deadline.

## 2. Shortest Job First (SJF)

- **Purpose**: Minimize average waiting time by scheduling shorter jobs first.
- **Pseudocode**: Sort tasks by `(execution_time, arrival_time, deadline, task_id)` and invoke `allocate_ordered_tasks`.
- **Complexity**: Best/Expected/Worst Time `O(n log n + nm)`, Space `O(n + m)`.
- **Trade-off**: Long tasks may suffer starvation or deadline misses under continuous short-job arrivals.

## 3. Highest Priority First

- **Purpose**: Serve critical/high-priority workloads ahead of lower-priority tasks using deterministic tie-breaking `(-priority, deadline, arrival_time, execution_time, task_id)`.
- **Complexity**: Best/Expected/Worst Time `O(n log n + nm)`, Space `O(n + m)`.

## 4. Multi-Resource 0/1 Knapsack (Dynamic Programming)

- **Purpose**: Select the maximum-profit subset of tasks without exceeding aggregate CPU capacity $C$ and RAM capacity $R$.
- **Recurrence**:
  - `DP[0][c][r] = 0`
  - If `cpu[i] > c` or `ram[i] > r`: `DP[i][c][r] = DP[i-1][c][r]`
  - Else: `DP[i][c][r] = max(DP[i-1][c][r], profit[i] + DP[i-1][c - cpu[i]][r - ram[i]])`
- **Reconstruction**: Backtrack from `DP[n][C][R]` to `i = 1` checking `DP[i][c][r] != DP[i-1][c][r]`.
- **Design Constraint**: Aggregate knapsack optimizes cluster-wide subset value; selected tasks are then forwarded to `allocate_ordered_tasks` for multi-VM placement.
- **Complexity**: Standard Time `O(n * C * R)`, Space `O(n * C * R)` (or `O(C * R)` with reverse-loop bitmask reconstruction).

## 5. DAG Topological Sort & Critical Path (Optional Extension)

- **Purpose**: Order dependent tasks and identify the minimum makespan path.
- **Algorithms**: Kahn's BFS topological sort, 3-color DFS cycle detection, forward/backward CPM passes (`ES`, `EF`, `LS`, `LF`, `slack`).
- **Complexity**: Best/Expected/Worst Time `O(V + E)`, Space `O(V + E)`.
