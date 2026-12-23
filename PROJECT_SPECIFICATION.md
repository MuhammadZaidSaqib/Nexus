# NEXUS CLOUD

## Intelligent Cloud Resource Allocation & Scheduling Simulator


**Programming Language:** Python 3
**Backend:** Flask
**Frontend:** HTML5, CSS3, JavaScript, Bootstrap
**Database:** SQLite
**Visualization:** Chart.js
**Testing:** pytest
**Version:** 1.0
**Development Approach:** Modular, test-driven, incremental development

---

# 1. PROJECT OVERVIEW

## 1.1 Project Description

NEXUS Cloud is an intelligent cloud resource allocation and scheduling simulator designed to demonstrate how computational tasks can be efficiently distributed among multiple Virtual Machines (VMs).

Modern cloud computing platforms receive large numbers of computational tasks with different requirements, including:

- CPU cores
- RAM requirements
- Execution time
- Task deadlines
- Task priorities
- Execution costs
- Task dependencies

Allocating these tasks inefficiently can result in resource wastage, overloaded virtual machines, missed deadlines, and increased operational costs.

NEXUS Cloud addresses this problem by implementing and comparing multiple algorithmic scheduling strategies.

The system will implement:

1. Greedy Algorithms
2. Dynamic Programming
3. Graph-Based Scheduling (optional extension)
4. Performance Benchmarking and Complexity Analysis

The project must provide both a functional scheduling simulator and an interactive dashboard for visualizing algorithmic decisions and experimental results.

**IMPORTANT:** This is a cloud resource allocation SIMULATOR. It must not claim to allocate actual AWS, Azure, or Google Cloud resources. All infrastructure and execution workloads are simulated unless a future integration is explicitly added.

## 1.2 Project Objectives

The primary objectives are:

1. Design an intelligent task allocation framework.
2. Implement multiple Greedy scheduling strategies.
3. Implement a Dynamic Programming optimization algorithm.
4. Simulate virtual machines with different resource capacities.
5. Evaluate CPU and RAM utilization.
6. Compare algorithmic performance using different datasets.
7. Analyze best-case, expected-case, and worst-case behavior.
8. Calculate time and space complexity.
9. Provide an interactive dashboard.
10. Produce reproducible experimental results.

## 1.3 Target Users

- Cloud computing learners
- Software engineers
- Algorithm researchers



---

# 2. TECHNOLOGY STACK

Use the following technologies.

| Component            | Technology                |
| -------------------- | ------------------------- |
| Programming Language | Python 3                  |
| Backend Framework    | Flask                     |
| Frontend             | HTML, CSS, JavaScript     |
| UI Framework         | Bootstrap 5               |
| Database             | SQLite                    |
| ORM                  | SQLAlchemy                |
| Charts               | Chart.js                  |
| Testing              | pytest                    |
| API Communication    | REST API                  |
| Real-Time Updates    | Flask-SocketIO (optional) |
| Version Control      | Git                       |
| Documentation        | Markdown                  |

Use stable, compatible versions of dependencies.

Create a requirements.txt file.

Do not introduce unnecessary frameworks or dependencies.

---

# 3. SYSTEM ARCHITECTURE

Use a modular layered architecture.

## 3.1 Architecture Overview

```text
                 USER
                   |
                   v
          FRONTEND DASHBOARD
          HTML / CSS / JS
                   |
                   v
             FLASK SERVER
                   |
          ---------------------
          |         |         |
          v         v         v
       TASK      VM         API
     MANAGER   MANAGER     ROUTES
          |         |
          ---------------------
                   |
                   v
            SCHEDULING ENGINE
                   |
       --------------------------
       |            |           |
       v            v           v
     GREEDY         DP        GRAPH
     ENGINE       ENGINE      ENGINE
       |            |           |
       --------------------------
                   |
                   v
           EVALUATION ENGINE
                   |
          ------------------
          |        |       |
          v        v       v
       RUNTIME  RESOURCE  COST
       ANALYSIS  ANALYSIS  ANALYSIS
                   |
                   v
              DATABASE
                SQLite
```

## 3.2 Architecture Requirements

Separate the following responsibilities:

- Frontend presentation
- Backend API
- Algorithm implementation
- Simulation engine
- Database operations
- Performance evaluation
- Testing

Algorithms must never be implemented directly inside Flask route handlers.

Algorithm implementations must be independently executable and testable.

---

# 4. PROJECT DIRECTORY STRUCTURE

Create the following structure:

```text
nexus-cloud-resource-allocator/
│
├── app/
│   ├── __init__.py
│   ├── config.py
│   │
│   ├── routes/
│   │   ├── dashboard.py
│   │   ├── tasks.py
│   │   ├── vms.py
│   │   ├── scheduling.py
│   │   ├── benchmarks.py
│   │   └── reports.py
│   │
│   ├── models/
│   │   ├── task.py
│   │   ├── virtual_machine.py
│   │   ├── schedule.py
│   │   └── experiment.py
│   │
│   ├── services/
│   │   ├── task_service.py
│   │   ├── vm_service.py
│   │   ├── scheduling_service.py
│   │   └── benchmark_service.py
│   │
│   ├── templates/
│   │   ├── base.html
│   │   ├── dashboard.html
│   │   ├── tasks.html
│   │   ├── virtual_machines.html
│   │   ├── scheduler.html
│   │   ├── algorithms.html
│   │   ├── benchmarks.html
│   │   └── reports.html
│   │
│   └── static/
│       ├── css/
│       │   └── style.css
│       ├── js/
│       │   ├── dashboard.js
│       │   ├── scheduler.js
│       │   └── charts.js
│       └── images/
│
├── algorithms/
│   ├── greedy/
│   │   ├── edf.py
│   │   ├── sjf.py
│   │   ├── priority.py
│   │   └── allocator.py
│   │
│   ├── dynamic_programming/
│   │   ├── multi_resource_knapsack.py
│   │   └── dp_visualizer.py
│   │
│   └── graph/
│       ├── dag.py
│       ├── topological_sort.py
│       └── critical_path.py
│
├── simulator/
│   ├── task_generator.py
│   ├── vm_manager.py
│   ├── execution_simulator.py
│   └── cloud_simulator.py
│
├── benchmarks/
│   ├── runtime.py
│   ├── complexity.py
│   ├── resource_metrics.py
│   └── comparison.py
│
├── datasets/
│   ├── sample_tasks.json
│   └── sample_vms.json
│
├── tests/
│   ├── test_greedy.py
│   ├── test_dp.py
│   ├── test_graph.py
│   ├── test_simulator.py
│   ├── test_benchmarks.py
│   └── test_api.py
│
├── docs/
│   ├── SRS.md
│   ├── ARCHITECTURE.md
│   ├── ALGORITHMS.md
│   ├── COMPLEXITY_ANALYSIS.md
│   └── USER_GUIDE.md
│
├── screenshots/
│
├── instance/
│
├── run.py
├── requirements.txt
├── .gitignore
├── .env.example
├── README.md
└── LICENSE
```

You may adjust the structure when technically necessary, but preserve separation between algorithms, simulation, backend, frontend, and testing.

---

# 5. CORE DATA MODELS

## 5.1 Task Model

Every task must contain:

| Attribute      | Type    | Description                                      |
| -------------- | ------- | ------------------------------------------------ |
| task_id        | Integer | Unique task identifier                           |
| name           | String  | Task name                                        |
| cpu_required   | Integer | Required CPU cores                               |
| ram_required   | Integer | Required RAM in GB                               |
| execution_time | Integer | Estimated execution duration                     |
| deadline       | Integer | Completion deadline                              |
| priority       | Integer | Task priority                                    |
| profit         | Integer | Optional scheduling value                        |
| arrival_time   | Integer | Task arrival time                                |
| status         | String  | Pending, scheduled, running, completed, rejected |

## 5.2 Virtual Machine Model

Each VM must contain:

| Attribute        | Type    | Description                            |
| ---------------- | ------- | -------------------------------------- |
| vm_id            | Integer | Unique VM identifier                   |
| name             | String  | VM name                                |
| total_cpu        | Integer | Total CPU cores                        |
| available_cpu    | Integer | Available CPU cores                    |
| total_ram        | Integer | Total RAM                              |
| available_ram    | Integer | Available RAM                          |
| processing_speed | Float   | Relative processing speed              |
| cost_per_unit    | Float   | Simulated cost per execution-time unit |
| status           | String  | Available, busy, offline               |

## 5.3 Scheduling Result Model

Store:

- Algorithm name
- Task ID
- Allocated VM ID
- Start time
- Finish time
- Completion status
- Deadline status
- CPU utilization
- RAM utilization
- Execution cost

All simulation results must be stored so that experiments can be compared later.

---

# 6. TASK DATASET GENERATION

Create a dataset generator.

It must support:

1. Manual task creation.
2. Random task generation.
3. CSV or JSON dataset import.
4. Small datasets.
5. Medium datasets.
6. Large datasets.

Provide configurable workload sizes:

- 10 tasks
- 50 tasks
- 100 tasks
- 500 tasks
- 1000 tasks

Use reproducible random seeds.

The same seed and configuration must generate the same dataset.

Support different workload patterns:

- Uniform task lengths
- Random task lengths
- Clustered deadlines
- Tight deadlines
- Relaxed deadlines
- High-priority workloads
- CPU-intensive tasks
- RAM-intensive tasks
- Mixed workloads

Validate every generated task.

No task should require negative resources or have invalid deadlines.

---

# 7. VIRTUAL MACHINE MANAGEMENT

Implement a VM management module.

The system must support:

- Adding VMs
- Editing VM specifications
- Removing VMs
- Viewing VM capacities
- Tracking available CPU
- Tracking available RAM
- Tracking VM utilization

Example VM configuration:

| VM    | CPU |   RAM | Speed | Cost |
| ----- | --: | ----: | ----: | ---: |
| VM-01 |   4 |  8 GB |   1.0 |  2.0 |
| VM-02 |   8 | 16 GB |   1.5 |  3.5 |
| VM-03 |   2 |  4 GB |   0.8 |  1.0 |

These are simulated values.

Ensure resource capacities are never exceeded.

For sequential execution, resources are released when tasks finish.

For concurrent execution, resources remain reserved during each task's execution interval.

Clearly distinguish between the two execution models.

---

# 8. GREEDY SCHEDULING ENGINE

This is a mandatory CCP component.

Implement three Greedy strategies.

## 8.1 Earliest Deadline First (EDF)

Sort tasks according to their deadlines.

The task with the earliest deadline receives scheduling preference.

Requirements:

1. Sort tasks by deadline.
2. Evaluate available VMs.
3. Check CPU and RAM compatibility.
4. Select an appropriate VM.
5. Calculate the simulated execution interval.
6. Check deadline feasibility.
7. Record the allocation decision.

## 8.2 Shortest Job First (SJF)

Sort tasks by estimated execution time.

The shortest task receives scheduling preference.

Requirements:

- Sort tasks by execution duration.
- Select compatible VMs.
- Track waiting time.
- Track completion time.
- Record rejected or unscheduled tasks.

## 8.3 Highest Priority First

Sort tasks according to priority.

Higher-priority tasks receive preference.

Requirements:

- Support priority ordering.
- Handle equal-priority tasks using a deterministic tie-breaking rule.
- Check VM resource availability.
- Track task completion.

## 8.4 VM Selection Strategy

After ordering tasks, select a compatible VM.

The VM selection strategy should consider:

- Available CPU
- Available RAM
- Estimated completion time
- Resource wastage
- Execution cost

Use a documented selection rule such as best-fit or minimum estimated completion time.

Keep the task ordering strategy separate from VM selection.

## 8.5 Greedy Complexity Analysis

Analyze the following operations:

| Operation                     | Expected Complexity |
| ----------------------------- | ------------------- |
| Sorting tasks                 | O(n log n)          |
| Scanning m VMs for every task | O(nm)               |
| Basic allocation              | O(nm)               |
| Overall                       | O(n log n + nm)     |

Here:

- n = number of tasks
- m = number of virtual machines

These are expected structural bounds for the basic implementation. Recalculate complexity if a different data structure or selection strategy is introduced.

Provide best-case, expected-case, and worst-case analysis.

Do not claim that Greedy always produces an optimal global solution.

---

# 9. DYNAMIC PROGRAMMING ENGINE

This is another mandatory CCP component.

Implement:

**Multi-Resource 0/1 Knapsack using Dynamic Programming.**

## 9.1 Problem Definition

Given a collection of tasks, select the most valuable subset without exceeding available CPU and RAM capacities.

Each task has:

- CPU requirement
- RAM requirement
- Profit or value

The objective is to maximize total selected task value.

Constraints:

Total CPU used <= CPU capacity

Total RAM used <= RAM capacity

Each task can be selected at most once.

## 9.2 DP State

Define:

DP[i][c][r]

Where:

- i = number of tasks considered
- c = available CPU capacity
- r = available RAM capacity

The state represents the maximum value obtainable from the first i tasks under the given resource capacities.

## 9.3 State Transition

If the current task cannot fit:

DP[i][c][r] = DP[i-1][c][r]

Otherwise:

DP[i][c][r] = max(
DP[i-1][c][r],
profit[i] + DP[i-1][c-cpu[i]][r-ram[i]]
)

## 9.4 Initialization

DP[0][c][r] = 0

All capacities must be initialized correctly.

## 9.5 Output

The algorithm must return:

- Selected task IDs
- Total CPU consumption
- Total RAM consumption
- Total selected profit
- Remaining CPU capacity
- Remaining RAM capacity
- DP execution time

Implement backtracking to identify which tasks were selected.

## 9.6 Complexity Analysis

For n tasks, CPU capacity C, and RAM capacity R:

Time Complexity:

O(n × C × R)

Space Complexity:

O(n × C × R)

An optimized implementation may use O(C × R) memory with careful reverse iteration and separate reconstruction information.

Explain the trade-off between memory usage and reconstruction.

## 9.7 Important Design Constraint

The multi-resource knapsack module selects an optimal subset for a given aggregate CPU/RAM capacity.

It is not automatically a complete multi-VM scheduling algorithm.

Use it as the optimization/selection stage, then pass selected tasks to a documented VM assignment stage if demonstrating a complete allocation workflow.

Never claim that aggregate knapsack optimization alone guarantees an optimal allocation across heterogeneous VMs.

---

# 10. GRAPH-BASED SCHEDULING (OPTIONAL)

Implement a Directed Acyclic Graph (DAG) representation for task dependencies.

Example:

```text
       T1
      /  \
     T2   T3
      \  /
       T4
       |
       T5
```

Requirements:

- Represent task dependencies.
- Implement topological sorting.
- Detect cycles.
- Identify critical paths.
- Calculate task dependency order.

Use adjacency lists.

Expected complexity:

Topological Sorting: O(V + E)

Cycle Detection: O(V + E)

Critical Path in a DAG: O(V + E), after topological ordering.

Where:

- V = number of vertices
- E = number of edges

This component is optional for the initial CCP submission.

---

# 11. SIMULATION ENGINE

Create a simulation engine that models task execution.

The simulator must:

1. Receive incoming tasks.
2. Check their resource requirements.
3. Apply a selected scheduling strategy.
4. Allocate tasks to compatible VMs.
5. Calculate simulated start and finish times.
6. Track resource reservations.
7. Release resources after completion.
8. Detect deadline violations.
9. Calculate total execution cost.
10. Generate a scheduling report.

Use a deterministic simulation clock rather than actual waiting or sleeping.

The simulator must not execute real arbitrary task workloads.

Clearly document all assumptions.

For the first implementation, use a single scheduling policy and a defined execution model.

Support future extension to multiple policies and workload arrivals.

---

# 12. PERFORMANCE BENCHMARKING

This is essential for the CCP.

Build a benchmarking module.

## 12.1 Metrics

Measure:

- Algorithm execution time
- Number of scheduled tasks
- Number of rejected tasks
- Deadline violations
- CPU utilization
- RAM utilization
- Total simulated execution cost
- Total completion time (makespan)
- Throughput

Use consistent definitions for every metric.

For example:

CPU Utilization (%) =

(Used CPU Capacity / Total CPU Capacity) × 100

RAM Utilization (%) =

(Used RAM Capacity / Total RAM Capacity) × 100

Throughput =

Completed Tasks / Simulated Time

Cost =

Sum of (Task Duration × VM Cost Rate)

Document the units and assumptions.

## 12.2 Comparison

Compare:

- EDF vs SJF
- EDF vs Priority
- SJF vs Priority
- Greedy vs DP

Use identical datasets and equivalent resource capacities for fair comparisons.

The DP algorithm solves a subset-selection optimization problem, while the Greedy algorithms perform scheduling and VM assignment.

Clearly explain this difference when comparing results.

Do not present incomparable metrics as proof that one algorithm is universally superior.

## 12.3 Best, Expected and Worst Cases

Create three workload scenarios.

### Best Case

Examples:

- Tasks are compatible with available VMs.
- Resource requirements are relatively uniform.
- Deadlines are achievable.
- Scheduling decisions require limited resource scanning or state exploration.

### Expected Case

Examples:

- Mixed CPU and RAM requirements.
- Different execution times.
- Mixed priorities.
- Realistic deadline distributions.

### Worst Case

Examples:

- High resource contention.
- Large numbers of incompatible tasks.
- Tight deadlines.
- Large DP capacity state spaces.

For each experiment:

1. Explain the dataset characteristics.
2. Predict algorithmic behavior.
3. Run the algorithm.
4. Record actual measurements.
5. Compare observed behavior with theoretical complexity.

Do not label a random dataset as a worst-case input without explaining why.

---

# 13. FRONTEND DESIGN

Create a professional, modern, light-themed dashboard.

## 13.1 Design Direction

The UI should resemble a modern cloud infrastructure SaaS product.

Design characteristics:

- Clean light background.
- White content cards.
- Professional typography.
- Consistent spacing.
- Subtle shadows.
- Rounded corners.
- Professional blue and indigo accents.
- Responsive layout.
- Sidebar navigation.
- Clear visual hierarchy.
- Accessible color contrast.

Avoid excessive gradients, unnecessary animations, oversized text, and decorative clutter.

## 13.2 Main Dashboard

Display:

- Total tasks
- Completed tasks
- Pending tasks
- Available VMs
- CPU utilization
- RAM utilization
- Deadline violations
- Total simulated cost

Include charts:

1. CPU utilization.
2. RAM utilization.
3. Task status distribution.
4. Algorithm performance comparison.
5. Execution time comparison.

All dashboard data must come from actual simulation results or explicitly identified sample data.

## 13.3 Tasks Page

Features:

- View tasks.
- Create task.
- Edit task.
- Delete task.
- Import dataset.
- Generate random tasks.
- Filter by priority.
- Filter by status.
- Search tasks.

## 13.4 Virtual Machines Page

Display:

- VM name
- CPU capacity
- RAM capacity
- Available resources
- Current status
- Utilization

Provide VM creation, editing, and deletion.

## 13.5 Scheduler Page

Provide controls to:

- Select EDF.
- Select SJF.
- Select Highest Priority.
- Select DP.
- Choose a dataset.
- Start simulation.
- View allocation results.

Display:

- Task assignment.
- Selected VM.
- Start time.
- Finish time.
- Deadline status.
- Resource usage.

## 13.6 Algorithm Comparison Page

Compare algorithms through:

- Execution time.
- CPU utilization.
- RAM utilization.
- Task completion rate.
- Deadline violations.
- Total simulated cost.

Use charts and sortable tables.

## 13.7 Benchmark Page

Allow users to:

- Select workload size.
- Select workload type.
- Select algorithms.
- Run experiments.
- View experimental results.
- Export results as CSV.

## 13.8 Reports Page

Generate downloadable reports containing:

- Experiment configuration.
- Dataset description.
- Algorithm used.
- Results.
- Performance metrics.
- Complexity information.
- Comparison charts.

---

# 14. DATABASE DESIGN

Use SQLAlchemy with SQLite.

Create these tables:

1. tasks
2. virtual_machines
3. scheduling_runs
4. scheduling_results
5. experiments

Use proper foreign keys and relationships.

Store experiment metadata and algorithm results separately.

Avoid storing unnecessary duplicate data.

Add database initialization and sample-data seeding commands.

---

# 15. API DESIGN

Implement REST endpoints.

Suggested routes:

## Dashboard

GET /api/dashboard/stats

## Tasks

GET /api/tasks

POST /api/tasks

PUT /api/tasks/\<id>

DELETE /api/tasks/\<id>

POST /api/tasks/generate

POST /api/tasks/import

## Virtual Machines

GET /api/vms

POST /api/vms

PUT /api/vms/\<id>

DELETE /api/vms/\<id>

## Scheduling

POST /api/schedule/greedy

POST /api/schedule/dp

GET /api/schedule/results

## Benchmarking

POST /api/benchmarks/run

GET /api/benchmarks/results

GET /api/benchmarks/export

Use proper HTTP status codes and JSON responses.

Validate input on the backend.

Never trust frontend validation alone.

---

# 16. TESTING REQUIREMENTS

Use pytest.

Create unit tests for all algorithm implementations.

## Greedy Tests

- Tasks sorted correctly.
- EDF selects earliest deadlines first.
- SJF selects shortest jobs first.
- Priority selects highest priority first.
- Incompatible tasks are rejected.
- CPU capacity is never exceeded.
- RAM capacity is never exceeded.
- Deadline violations are calculated correctly.

## DP Tests

- Empty task list.
- Single task.
- All tasks fit.
- No task fits.
- CPU constraint is binding.
- RAM constraint is binding.
- Optimal subset is selected.
- Selected tasks never exceed capacities.
- Backtracking returns correct task IDs.

## Graph Tests

- Valid DAG.
- Disconnected graph.
- Cycle detection.
- Topological sorting.
- Critical path.

## API Tests

- Task creation.
- Task retrieval.
- Task update.
- VM creation.
- Scheduling request.
- Invalid input handling.

All tests must be executable.

Run the full test suite before declaring a development phase complete.

---

# 17. SECURITY AND SOFTWARE QUALITY

Although this is an educational simulator, follow good software engineering practices.

Requirements:

- Validate all user inputs.
- Use parameterized database queries through SQLAlchemy.
- Use environment variables for sensitive configuration.
- Never commit real credentials.
- Implement appropriate error handling.
- Prevent invalid resource allocations.
- Avoid hardcoded absolute file paths.
- Keep application secrets outside source code.
- Do not expose debug mode in production.
- Add secure defaults.

Authentication is optional for the first release. If implemented, use secure password hashing and session handling.

---

# 18. DOCUMENTATION REQUIREMENTS

Create a professional README.md.

It must include:

1. Project title.
2. Project overview.
3. Problem statement.
4. Main objectives.
5. Features.
6. Technology stack.
7. Architecture diagram.
8. Algorithms implemented.
9. Complexity analysis.
10. Dataset format.
11. Installation instructions.
12. Running instructions.
13. Screenshots.
14. API overview.
15. Testing instructions.
16. Limitations.
17. Future improvements.
18. License.

Also create:

- SRS.md
- ARCHITECTURE.md
- ALGORITHMS.md
- COMPLEXITY_ANALYSIS.md
- USER_GUIDE.md

Use Mermaid diagrams where appropriate.

Do not fabricate screenshots, benchmark results, test coverage, or performance improvements.

---

# 19. DEVELOPMENT PHASES

Build the application incrementally.

Do not attempt to generate the entire application in one step.

## Phase 1: Project Foundation

- Initialize project.
- Create directory structure.
- Set up Python virtual environment.
- Install dependencies.
- Configure Flask.
- Configure SQLite and SQLAlchemy.
- Create initial README.
- Build base dashboard layout.

Acceptance criteria:

- Application starts successfully.
- Database initializes.
- Dashboard loads.
- Directory structure is organized.

## Phase 2: Task and VM Management

- Implement models.
- Implement CRUD operations.
- Create task generator.
- Create VM manager.
- Implement resource validation.

Acceptance criteria:

- Tasks can be created and managed.
- VMs can be created and managed.
- Invalid resource requirements are rejected.

## Phase 3: Greedy Algorithms

- Implement EDF.
- Implement SJF.
- Implement Priority First.
- Implement VM selection.
- Add unit tests.

Acceptance criteria:

- All three algorithms work.
- Scheduling decisions are reproducible.
- Resource constraints are respected.

## Phase 4: Dynamic Programming

- Implement multi-resource knapsack.
- Implement state transitions.
- Implement solution reconstruction.
- Add tests.
- Document complexity.

Acceptance criteria:

- Correct optimal subset is returned.
- CPU and RAM capacities are respected.
- DP complexity is documented.

## Phase 5: Simulation and Benchmarking

- Implement execution simulator.
- Implement performance metrics.
- Implement workload scenarios.
- Compare algorithms.
- Export experimental results.

Acceptance criteria:

- Results are reproducible.
- Metrics are correctly calculated.
- Experiments can be repeated.

## Phase 6: Dashboard Integration

- Connect backend APIs.
- Add charts.
- Add scheduling interface.
- Add comparison interface.
- Add responsive layout.

Acceptance criteria:

- Dashboard displays real backend data.
- Scheduling can be triggered through the UI.
- Charts reflect actual experiment results.

## Phase 7: Finalization

- Complete tests.
- Fix defects.
- Improve documentation.
- Add screenshots.
- Create architecture diagrams.
- Prepare demonstration.
- Finalize GitHub repository.

Acceptance criteria:

- All essential features work.
- Tests pass.
- Installation instructions are verified.
- Project can be demonstrated locally.

---

# 20. CCP ACADEMIC REQUIREMENTS

The implementation must directly support the COMP 222 CCP.

The instructor requires:

### CLO 1

Explain best, expected and worst-case algorithm behavior.

### CLO 2

Identify data characteristics that cause different algorithmic behaviors.

### CLO 3

Determine time and space complexity.

Every algorithm documentation page must include:

1. Algorithm purpose.
2. Input and output.
3. Pseudocode.
4. Explanation.
5. Best-case complexity.
6. Expected-case complexity.
7. Worst-case complexity.
8. Space complexity.
9. Example execution.
10. Experimental observations.

Include a dedicated academic report section connecting experimental observations with theoretical analysis.

---

# 21. IMPORTANT IMPLEMENTATION RULES FOR ANTIGRAVITY

Follow these instructions throughout development.

1. Do not generate the whole application in one response.
2. Build one development phase at a time.
3. Inspect existing files before modifying them.
4. Never overwrite working code without checking dependencies.
5. Keep algorithms separate from Flask routes.
6. Do not create fake buttons or nonfunctional UI controls.
7. Do not use placeholder benchmark results as real measurements.
8. Do not hardcode dashboard statistics.
9. Do not claim real cloud integration.
10. Write clean, readable, maintainable code.
11. Add type hints to important Python functions.
12. Document non-obvious algorithmic decisions.
13. Write tests alongside algorithm implementations.
14. Use meaningful Git commit messages.
15. Keep requirements.txt updated.
16. Ensure the project runs using documented commands.
17. Verify every feature before marking it complete.
18. Do not remove functionality to make tests pass.
19. Explain important architectural decisions.
20. Maintain a DEVELOPMENT_LOG.md to record completed work, decisions, and outstanding issues.

When a phase is complete:

- List the files created or modified.
- Explain what was implemented.
- Show the commands used to run it.
- Execute relevant tests.
- Report actual test results.
- Identify outstanding issues.
- Wait for approval before proceeding to the next phase.

---

# 22. FINAL PROJECT EXPECTATIONS

The finished NEXUS Cloud project must be:

- Academically correct.
- Algorithmically sound.
- Fully functional.
- Modular and maintainable.
- Visually professional.
- Reproducible.
- Properly tested.
- Properly documented.
- Suitable for a public GitHub repository.
- Suitable for inclusion in a software engineering portfolio.

The priority is not simply making a visually impressive dashboard.

The priority is implementing correct algorithms and presenting their decisions, performance, and limitations transparently.

**Build a real, testable algorithmic simulation platform with a professional user interface.**

---

# 23. INITIAL INSTRUCTION

Start with PHASE 1 ONLY.

Before writing code:

1. Analyze this complete specification.
2. Propose the initial directory structure.
3. Explain the architecture briefly.
4. Identify dependencies.
5. Identify any ambiguous technical decisions.
6. Create an implementation plan for Phase 1.

Then implement Phase 1.

Do not proceed to Phase 2 until Phase 1 has been tested and approved.

**Project Name: NEXUS Cloud**

**Mission: Build an intelligent, algorithm-driven cloud resource allocation simulator that demonstrates practical applications of Design and Analysis of Algorithms.**
