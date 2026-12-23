# Complexity Analysis & Academic Report (COMP 222 CCP — CLO 1–3)

## 1. Theoretical Summary

| Algorithm | Best Case | Expected Case | Worst Case | Space |
| --- | --- | --- | --- | --- |
| EDF | $O(n \log n + nm)$ | $O(n \log n + nm)$ | $O(n \log n + nm)$ | $O(n + m)$ |
| SJF | $O(n \log n + nm)$ | $O(n \log n + nm)$ | $O(n \log n + nm)$ | $O(n + m)$ |
| Priority | $O(n \log n + nm)$ | $O(n \log n + nm)$ | $O(n \log n + nm)$ | $O(n + m)$ |
| DP 0/1 Knapsack (3D) | $O(n \cdot C \cdot R)$ | $O(n \cdot C \cdot R)$ | $O(n \cdot C \cdot R)$ | $O(n \cdot C \cdot R)$ |
| DP 0/1 Knapsack (2D Opt) | $O(n \cdot C \cdot R)$ | $O(n \cdot C \cdot R)$ | $O(n \cdot C \cdot R)$ | $O(C \cdot R)$ |
| DAG Topo Sort & CPM | $O(V + E)$ | $O(V + E)$ | $O(V + E)$ | $O(V + E)$ |

## 2. Best, Expected, and Worst-Case Data Characteristics (CLO 1 & CLO 2)

1. **Best Case (`best_case`)**:
   - *Characteristics*: Uniform CPU/RAM demands fitting comfortably within VMs, relaxed deadlines, and low contention.
   - *Behavior*: All Greedy strategies achieve 100% completion and zero deadline violations; runtime stays minimal because concurrent reservation scans check few intervals.
2. **Expected Case (`expected_case`)**:
   - *Characteristics*: Heterogeneous CPU/RAM requirements, staggered arrivals, mixed priorities, and moderate deadline slack.
   - *Behavior*: Algorithm trade-offs emerge clearly — EDF reduces deadline misses, SJF improves average waiting time, Priority protects high-priority jobs, and DP maximizes aggregate profit.
3. **Worst Case (`worst_case`)**:
   - *Characteristics*: Tight deadlines, heavy resource contention, oversized incompatible tasks, and large `(C, R)` DP state spaces.
   - *Behavior*: Greedy policies record increased rejections and deadline violations; DP's pseudo-polynomial `O(n * C * R)` table scales cubically with cluster dimensions, making it significantly slower than Greedy for large capacities.

## 3. Experimental Methodology & Reproducibility

Use the **Benchmarks** page (`/benchmarks`) or `POST /api/benchmarks/run` with identical `seed`, `workload_size`, and `DEFAULT_BENCHMARK_VMS` (`14` total CPU, `28` GB RAM across 3 VMs) to measure real execution times (`time.perf_counter()`), utilization, makespan, and deadline violations and export results as CSV or Markdown.
