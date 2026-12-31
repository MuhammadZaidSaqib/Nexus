# NEXUS Cloud — Evolution Plan and Antigravity Implementation Specification

**Document type:** Product + technical implementation specification  
**Project:** NEXUS Cloud  
**Purpose:** Evolve the existing DAA resource-allocation simulator into one hybrid application with a persistent global REAL / SIMULATION mode. REAL MODE operates approved containerized workloads on real worker machines; SIMULATION MODE runs isolated synthetic and public-trace experiments.  
**Primary implementation agent:** Antigravity  
**Status:** Proposed implementation roadmap; features described as targets are not to be treated as implemented until verified.

---

## 0. Instructions to Antigravity — Read This First

You are working on an **existing NEXUS Cloud repository**. This is an incremental evolution of an existing project, not a greenfield rewrite.

### Your operating rules

1. **Audit the current repository before changing anything.** Read `PROJECT_SPECIFICATION.md`, `README.md`, `docs/ARCHITECTURE.md`, `docs/ALGORITHMS.md`, `docs/COMPLEXITY_ANALYSIS.md`, `docs/VMWARE_INTEGRATION.md`, the application models/services/routes, all algorithm modules, simulator/backends, guest agent, tests, and dependency files.
2. **Preserve the working CCP implementation.** Do not delete, replace, weaken, or rewrite the existing EDF, SJF, Priority, Multi-Resource Knapsack, DAG/CPM, simulator, benchmark, report, or dashboard functionality merely to make the new execution path easier.
3. **Implement a true global REAL / SIMULATION mode, not just a visual toggle.** The mode selector must govern every mode-sensitive page, API and service. The server must enforce separation. The existing simulator must remain runnable without Docker, VMware, a guest agent, or an Internet connection. Never represent simulated CPU/RAM/runtime values as real measurements.
4. **Reuse existing code where appropriate.** Extend the existing VM backend abstraction and VMware guest agent. Do not create duplicate scheduler, VM manager, task model, or dashboard systems without first proving that the current abstractions cannot be extended safely.
5. **Do not stop after producing a plan.** Inspect, implement, run tests, fix issues, and document results. Work in the stages in this document. Do not claim a stage is complete until its acceptance criteria pass.
6. **Do not implement all stages as one unreviewable change.** Complete one stage at a time, keep the application runnable, add tests, and report exactly what passed and what remains. The user may review between major stages.
7. **Do not invent test results, benchmark measurements, resource readings, or cloud-trace data.** Label synthetic, simulated, estimated, sampled, and measured values distinctly.
8. **Do not add Machine Learning just to make the project look advanced.** Start with a transparent historical median/EMA runtime estimator. A learned model can be considered only after enough reliable measured history exists.
9. **Do not introduce Kubernetes, a cloud-provider provisioning API, or unrelated product features in this roadmap.** The first target is a small, demonstrable private worker cluster using Docker on the existing VMware guests or local machines.
10. **Do not commit secrets, local `.env` files, database credentials, guest tokens, private keys, VM paths, or large public trace files.** Check `.gitignore` and inspect the final diff.
11. **Do not implement a frontend-only mode switch.** A user must not be able to make simulated data appear real by changing browser state or request parameters. Every mode-sensitive backend operation must enforce its execution domain.
12. **REAL MODE is the default selected interface mode, not permission to execute jobs automatically.** Real execution remains disabled until explicitly enabled and configured. If no real worker is available, show an honest REAL MODE empty/unavailable state; never silently fall back to simulation.

### First response / first action required

Before implementation, produce a concise audit containing:

- Current branch and `git status`.
- Existing modules and tests relevant to this work.
- Current behavior of the Docker branch in `agent/nexus_guest_agent.py`.
- Current behavior of `dispatch_vmware_job()` and the normal Greedy/DP scheduling services.
- Current VM backend and agent authentication design.
- Existing database schema and migration mechanism.
- Exact baseline commands and test results.
- Any risks or compatibility issues.
- How the current shared layout/navigation and session system can support a server-enforced global REAL / SIMULATION mode.
- Which existing pages, APIs, models and services currently mix or assume simulated versus real data.

Then start Stage 1. Do not ask the user to repeat information already present in the repository or this document. If a real Docker daemon or powered-on guest is unavailable, implement and test what can be tested with mocks, clearly mark live verification as pending, and provide exact manual verification commands.

---

# 1. Product Vision

## 1.1 What NEXUS should become

NEXUS Cloud should become a **hybrid cloud workload scheduling and execution platform** with two clearly separated operating modes:

### Mode A — Simulation and experimentation

- Create synthetic tasks using seeded workload patterns.
- Import supported public cluster traces and replay them through a simulated clock.
- Run EDF, SJF, Highest Priority First, heuristic VM placement, Multi-Resource Knapsack DP, and DAG-aware scheduling analysis.
- Measure algorithm runtime separately from simulated task execution time.
- Produce reproducible best/expected/worst-case experiments, charts, tables, and exports.
- Work without Docker, VMware, or a real worker node.

### Mode B — Real container execution

- Accept an approved job/container specification.
- Store the job in a persistent queue.
- Resolve dependencies and determine when it becomes ready.
- Use the DAA scheduling layer to choose which eligible job should run next and which real worker should execute it.
- Reserve CPU/RAM capacity before dispatch.
- Execute the approved container on a registered worker.
- Collect genuine execution status, logs, output, runtime, queue waiting time, CPU usage, and peak RAM where the worker can provide them.
- Persist results and show them on the dashboard.
- Record the measured execution history and use it to estimate future runtime.

The same normalized workload/job description should be usable in both modes where practical. However, simulation results and real execution results must never be mixed or labelled as the same type of evidence.

## 1.2 Product positioning

Target description after implementation and live verification:

> **NEXUS Cloud is a hybrid workload scheduling and execution platform that applies Design and Analysis of Algorithms techniques to allocate approved containerized jobs across a small pool of virtualized or physical workers, while retaining a simulation environment for reproducible algorithm comparison and large-scale workload-trace experiments.**

Do not call it a production-grade public cloud or claim AWS/Azure/GCP resource provisioning. The initial real infrastructure is a controlled private worker cluster, for example multiple VMware guests with Docker installed.

## 1.3 Core problem statement

A compute platform receives jobs with execution-time estimates, CPU and RAM requirements, deadlines, priority, execution cost, and optional dependencies. NEXUS must decide **which job runs on which worker and when**, while:

- Respecting each worker's available CPU and memory.
- Respecting job dependency constraints.
- Reducing queue waiting time and deadline misses where feasible.
- Comparing scheduling quality and resource utilization.
- Tracking execution cost using configured rates.
- Reporting energy only when genuinely measured or clearly marked as an estimate.
- Explaining theoretical time and space complexity and comparing it with empirical observations.

A scheduler cannot guarantee all deadlines when the workload is infeasible. NEXUS must report infeasibility/deadline misses honestly rather than claiming every deadline is met.

## 1.4 Global Execution Mode — One Application, Two Separate Environments

NEXUS must have one application shell and one persistent, global mode selector with exactly two top-level modes:

- **REAL MODE** — real jobs, real Docker containers, registered real workers/VMware guests, live telemetry, real execution results and real execution history.
- **SIMULATION MODE** — synthetic tasks, simulated VMs, simulated scheduling, deterministic execution, algorithm experiments and imported public-trace replay.

Public-trace replay is a capability inside SIMULATION MODE, not a third top-level execution mode.

### User experience requirements

1. Put the REAL / SIMULATION selector in the shared application header/navigation so it is available on every page.
2. Show a persistent and unmistakable active-mode indicator in the header and page content.
3. Default the selected interface mode to **REAL MODE** for a new user/session.
4. Persist the selected mode server-side for the authenticated user, or in the server-side session for the current local/demo installation. A browser-only `localStorage` value is not sufficient authority for backend operations.
5. Keep the user's current page when switching if that page has a meaningful equivalent in the other mode. Otherwise navigate to the closest relevant page and explain why.
6. Switching modes refreshes the current page's data, filters, actions, charts, tables, counts, history and contextual controls. It is a whole-application data-context change, not merely a badge change.
7. All pages must respect the selected mode: Dashboard, Tasks/Jobs, Queue, Virtual Machines/Workers, Scheduler, Algorithms, Benchmarks, Reports, History, Monitoring and any new pages.
8. In REAL MODE, show only real jobs and real infrastructure records. If real execution is disabled, no worker is configured, or a worker is offline, show an explicit empty/unavailable/error state. Never populate the real view with synthetic tasks or simulated metrics as a fallback.
9. In SIMULATION MODE, show only simulation tasks, simulated VMs, synthetic/public-trace inputs, simulated results and experiment history. Never dispatch a real container, invoke a VMware lifecycle operation, or mutate a real worker.
10. When switching from REAL to SIMULATION, do not cancel, pause, stop, suspend or otherwise alter any real job/container/worker. Real jobs continue in the background. Switching back to REAL retrieves their latest actual state from persisted records and worker reconciliation.
11. Mode switching changes the active user-interface context only. It does not change the worker fleet, stop a scheduler service, change a job's execution domain, or migrate records between modes.
12. Never combine real and simulated totals, charts, utilization, runtime, cost, waiting time, throughput, success rate or history. A comparison view may place them side by side only with separate labels, scales/definitions and provenance.

### What users see in each mode

| Page | REAL MODE | SIMULATION MODE |
|---|---|---|
| Dashboard | Real workers, real job states, live/last-known telemetry, real execution metrics | Simulated VM capacity, task counts, simulated metrics and experiment summaries |
| Tasks / Jobs | Executable real-job submissions and their persisted states | Synthetic/imported task records and simulation task controls |
| Queue | Real persistent queue: blocked, ready, queued, reserved, running | Simulated ready/waiting/running event queues |
| VMs / Workers | Registered real workers and VMware guests; connection and Docker health | Simulated VM fleet and configured capacities |
| Scheduler | Real dispatch decisions, reservations and supported real scheduling policies | Full DAA algorithm experiments against simulated workloads |
| Algorithms | Algorithm descriptions and only those real scheduling operations that are genuinely wired and verified | Algorithm execution, comparison and complexity experiments |
| Benchmarks | Real execution measurements/controlled real-job trials; no synthetic values presented as measured | Best/expected/worst experiments, synthetic inputs and trace replay |
| Reports | Actual job execution reports, logs, artifacts and real telemetry provenance | Simulation and trace-replay reports |
| History | Real job attempts and actual state transitions | Simulation runs and simulated task results |
| Monitoring | Actual workers, containers, reservations and measured telemetry | Simulated VM/task state and simulated utilization |

A page or feature that has no valid real-mode operation must say **“Not available in REAL MODE”** or show an informational explanation. It must not silently display simulation output. Similarly, real-only worker controls must be disabled or absent in SIMULATION MODE.

### Default mode does not mean automatic execution

- New sessions select REAL MODE as their initial view.
- `NEXUS_REAL_EXECUTION_ENABLED` must remain false by default until an administrator explicitly configures and enables the feature.
- In a fresh installation with no configured worker, REAL MODE should show a clear setup/worker-unavailable message and no fabricated metrics.
- A user must explicitly submit a job and the real scheduler must explicitly dispatch it. Selecting REAL MODE must never start jobs automatically.

---

# 2. Existing Project — Preserve and Extend

The current repository is an established Flask + SQLAlchemy + SQLite + Bootstrap/JavaScript/Chart.js project. The uploaded project archive contains, among other files:

```text
algorithms/
  greedy/
    allocator.py
    edf.py
    sjf.py
    priority.py
  dynamic_programming/
    multi_resource_knapsack.py
  graph/
    dag.py
    topological_sort.py
    critical_path.py

app/
  models/
    task.py
    virtual_machine.py
    schedule.py
    experiment.py
    vmware_job.py
    migrations.py
  routes/
    tasks.py
    vms.py
    scheduling.py
    benchmarks.py
    reports.py
    vmware.py
  services/
    task_service.py
    vm_service.py
    scheduling_service.py
    benchmark_service.py
    dashboard_service.py
    vmware_service.py

agent/
  nexus_guest_agent.py

simulator/
  task_generator.py
  vm_manager.py
  execution_simulator.py
  cloud_simulator.py
  backends/

benchmarks/
tests/
docs/
```

The exact live repository may have changed. Use the actual checkout as the source of truth.

## 2.1 Existing capabilities that must remain working

- Flask application factory and configuration modes.
- SQLite database and existing records.
- Tasks and VM CRUD/workflows.
- EDF, SJF, Priority scheduling policies.
- Existing VM-selection strategies (for example First Fit, Best Fit, Minimum Completion Time, Minimum Cost) where currently implemented.
- Standard Multi-Resource 0/1 Knapsack DP.
- Space-optimized DP variant.
- DAG cycle detection, topological sorting, and critical-path analysis.
- Sequential and concurrent simulated VM resource reservations.
- Deterministic simulation clock.
- Synthetic task generation and existing workload patterns.
- Best/expected/worst-case benchmark runner and CSV/JSON/Markdown exports.
- Existing dashboard, scheduler, reports, algorithms, tasks, and VM pages.
- Existing VMware Workstation backend and guest-agent functionality.
- Existing tests. Never remove or weaken a test merely to obtain a green test run.

## 2.2 Current limitations to fix, not conceal

The implementation review identified the following items. Re-check each in the current checkout before changing it:

1. The guest agent's optional Docker path must be checked carefully: the current branch was observed to start a `python:3.11-slim` container that prints a JSON payload, rather than executing the requested allow-listed computation inside the container. Fix this so Docker success means the requested job really ran in the container and returned its actual result.
2. The normal DAA scheduling service currently operates on the simulated VM path. The VMware dispatch path is separate. Do not claim that EDF/SJF/HPF/DP batch scheduling is executing a batch on real VMware workers until an end-to-end integration exists and is tested.
3. The current VMware dispatch path was observed to dispatch one job at a time and choose an eligible VMware VM, rather than implement a real multi-job scheduling queue. Build the persistent real-job queue and connect the shared scheduling layer to it.
4. Existing DAG analysis is not automatically enforcing dependencies in the regular scheduler. Integrate dependencies into the real job workflow while retaining the existing graph analysis.
5. The current DP solver optimizes an aggregate CPU/RAM capacity. Aggregate capacity alone does not prove that tasks can be packed onto heterogeneous individual workers. Add a placement-feasibility stage before real dispatch; do not overcommit a worker.
6. Actual execution time is persisted for some VMware jobs, but per-job peak CPU, peak RAM, and real queue waiting time are not yet consistently collected and stored.
7. Runtime prediction from historical real jobs is not yet implemented. Start with a transparent baseline estimator, not an ML claim.
8. Public Borg, Alibaba, and Azure production trace ingestion/replay was not found in the uploaded project. Add explicit adapters and controlled replay; do not pretend the existing synthetic generator is a public-trace importer.
9. Energy measurement is not currently available. Do not display a fabricated energy value. A measured or explicitly estimated model can be added as a later optional capability.
10. A public-trace file being loaded into the application is not equivalent to actually executing the trace's original production workload. Trace replay belongs to simulation mode.

---

# 3. High-Level Architecture

Use one control plane, one shared application shell, a server-enforced global mode context, a shared scheduling interface, and two isolated execution/data paths.

```text
                          NEXUS CLOUD
                               |
                    Shared Application UI
                               |
                  Global REAL / SIMULATION Mode
                               |
                    Flask Control Plane / API
                               |
                 Job, Worker, Workflow, Auth APIs
                               |
                  Persistent Database / Queue
                               |
                 Dependency Resolver / Ready Set
                               |
                    Shared DAA Scheduler
                  /          |           \
                 /           |            \
               EDF          SJF         Priority
                 \           |           /
                  \     DP / Heuristic   /
                               |
                     Worker Placement Layer
                               |
                Capacity Reservation / Dispatch
                         /             \
                        /               \
          REAL EXECUTION MODE       SIMULATION MODE
          Docker Worker Agents      Virtual VM Manager
          VMware / Linux workers    Deterministic clock
          Real containers           Simulated execution
          Real metrics              Synthetic/trace data
                        \               /
                         \             /
                    Results / Measurements
                               |
                Runtime History / Experiments
                               |
                 Mode-Aware Unified Dashboard UI
                (REAL or SIMULATION data only)
```

## 3.1 Architectural rules

- Algorithm modules must remain independent of Flask routes.
- Routes validate request shape and call services; they must not contain scheduling algorithms or Docker command construction.
- Services coordinate database transactions, dependency state, scheduling, reservation, and dispatch.
- The scheduler returns a **placement decision**; it must not directly execute operating-system commands.
- A worker agent is responsible for executing a validated job on its own machine.
- The simulation engine and real execution engine implement a common conceptual result interface but have different measurement sources.
- A failure in the Docker/VMware service must not break the simulation pages.
- No hidden automatic switch from real execution to simulation is allowed. A real job failure must be reported as a real job failure, not marked successful by a simulated fallback.

## 3.2 Global execution-mode architecture and enforcement

Implement a backend-owned mode context, for example `ExecutionModeService` plus a small `ModeContext` value (`REAL` or `SIMULATION`). Adapt names to the current codebase; do not create duplicate application infrastructure.

The global selector is a user/session preference for which environment the interface is currently viewing. It is **not** the mechanism that starts or stops execution engines. Real worker agents and the real queue continue independently of which mode a browser is viewing.

### Server-side mode context

- Store the active mode in the authenticated user's preference when user accounts/preferences exist. Otherwise store it in the server-side Flask session for the current installation.
- New users/sessions default to `REAL`.
- Expose a small mode endpoint such as `GET /api/mode` and `PUT /api/mode` to read/change the selected view mode. Validate values against the two allowed modes only.
- The mode-switch request must update only the selected view context. It must not call Docker, `vmrun`, worker power controls, job cancellation, simulation execution or scheduling dispatch.
- Include the active mode in page bootstrapping and mode-sensitive API requests. Reject stale requests from an old page context when the session has switched modes (for example, return HTTP 409 with a refresh/context-changed response).
- The server, not a frontend variable or query string, is authoritative for the active view context.
- A user-controlled mode setting is not authorization. Real operations still require the relevant authentication, role/permission, feature flag and worker policy.

### Strict real/simulation service boundaries

Use distinct services and explicit route boundaries. Adapt route names to current Flask conventions; the following is an architectural example, not a requirement to duplicate existing routes:

- Real operations: `/api/real/jobs`, `/api/real/workers`, `/api/real/queue`, `/api/real/executions`.
- Simulation operations: `/api/simulation/tasks`, `/api/simulation/vms`, `/api/simulation/runs`, `/api/simulation/experiments`, `/api/simulation/traces`.
- Shared read-only mode metadata: `/api/mode`.

Rules:

1. A REAL endpoint must call only real-job/worker/queue services and real persistence. It must never use synthetic task lists or simulated VM availability to make a real placement decision.
2. A SIMULATION endpoint must call only simulation services and data. It must never call the Docker execution service, real worker dispatch, VMware lifecycle controls or real reservation manager.
3. The frontend must not be trusted to enforce mode. Enforce domain checks in routes and again in the service layer for critical side effects.
4. Do not implement one generic `POST /api/tasks` endpoint whose meaning is ambiguous. Keep executable real-job submission distinct from simulation-task creation/run operations.
5. A request sent to a route for the wrong domain must fail safely with a clear 403/409/422 response; it must not be redirected to the other execution engine.
6. A real Docker/VMware failure must remain a real failure/unknown state. There is no automatic fallback to a simulation result.
7. Simulation mode must not expose real worker control buttons. Real mode must not expose simulation run controls as if they were operational actions.

### Persistence and query isolation

- Preserve the existing simulation `Task`, simulated VM, scheduling-run, benchmark and experiment records.
- Preserve real `ExecutionJob`, `VMwareJob`/execution-attempt, worker and runtime-observation records as a separate domain.
- Prefer separate domain models/tables for entities with different lifecycles (real executable job versus simulation task). If a shared table is unavoidable, every record must have an immutable `execution_mode`/domain discriminator and every query must filter it.
- Do not migrate old simulation records into the real-job domain or relabel them as real.
- Dashboard aggregates, pagination, exports, history and search must use the selected domain. Do not calculate a combined total unless the page is explicitly a comparison report and its real/simulated components remain separately visible.
- Database migrations must preserve all existing rows and be idempotent.

### Mode-aware UI behavior

- Add the selector to the common base layout/header, not separately to each template.
- Use one shared navigation and design system. Change page data, available actions, labels and relevant controls according to the selected mode.
- Preserve Gallery Vermilion styling and existing layout conventions.
- On switch, fetch the selected mode's data and re-render all mode-dependent widgets. Clear stale rows/charts from the previous mode before inserting the new data.
- Do not show a transient old-mode chart/table under the new mode label while requests are loading. Show a loading state and then the correct result.
- Persist mode on navigation and browser refresh. Handle multiple tabs and stale asynchronous responses safely.
- Display REAL or SIMULATION provenance on every result/detail/report view. Trace replay records must show `SIMULATION · TRACE REPLAY`.
- If a route has no meaningful equivalent in the selected mode, explain the limitation and provide a relevant navigation link; never quietly reuse the other mode's output.

## 3.3 Mode switching and running-work guarantees

Switching mode is a view change only:

- Real jobs already submitted or running continue in the real queue/worker, independent of the active browser mode.
- A browser switch does not send stop/cancel/pause/suspend requests.
- Real worker heartbeat, reconciliation and resource accounting continue while the user is viewing SIMULATION MODE.
- Returning to REAL MODE reloads actual persisted job states and fresh/last-known worker telemetry.
- A real job can be cancelled only through an explicit, separately authorized real-job cancellation action.
- Simulation runs and virtual clock operations continue only when explicitly requested through simulation controls; switching modes does not accidentally start or terminate a run.

## 3.4 Global mode acceptance criteria

The global mode feature is complete only when all of the following pass:

1. A new browser/session selects REAL MODE by default.
2. The shared selector is visible from every main application page.
3. The selected mode survives navigation and browser refresh using server-side state.
4. Switching to SIMULATION refreshes Dashboard, Tasks, Queue, VMs, Scheduler, Algorithms, Benchmarks, Reports, History and Monitoring to simulation-domain data/actions.
5. Switching to REAL refreshes those pages to real-domain data/actions only.
6. A new installation with no real workers still shows REAL MODE, with an honest unavailable/setup state and no simulated fallback.
7. The simulation API cannot dispatch a Docker job or invoke VMware lifecycle operations; tests prove this.
8. The real API cannot create or schedule a simulated task; tests prove this.
9. A stale request from the previous mode is rejected rather than writing to the wrong domain.
10. Switching modes does not cancel, pause, stop or alter running real jobs.
11. Switching back to REAL shows the same real jobs with their latest persisted/reconciled states.
12. Real and simulation metrics, counts, histories, exports and charts never mix silently.
13. Mode selection alone causes no job submission, simulation run, worker dispatch or lifecycle side effect.
14. Both modes remain usable independently, and the simulator still works when Docker/VMware are unavailable.

## 3.5 Recommended modules

Reuse current modules and add only what is needed. Suggested additions, adjusted to fit the existing style:

```text
app/
  models/
    execution_job.py
    job_dependency.py
    worker_node.py              # only if VirtualMachine cannot represent worker cleanly
    job_execution.py
    runtime_observation.py
    trace_dataset.py            # optional metadata model
  routes/
    jobs.py
    workers.py
    workflows.py                # optional separate route if useful
    traces.py                   # simulation-only trace APIs
  services/
    job_service.py
    queue_service.py
    dependency_service.py
    real_scheduler_service.py
    worker_service.py
    runtime_metrics_service.py
    runtime_estimator.py
    container_execution_service.py
    trace_import_service.py
    trace_replay_service.py

worker/
  nexus_worker_agent.py         # can extend existing agent rather than duplicate it

algorithms/
  adapters/
    job_to_task.py              # optional adapter layer

benchmarks/
  trace_experiments.py          # or extend current benchmark service
```

This is a suggested organization, not permission to duplicate existing classes. First inspect whether current Task, VirtualMachine, VMwareJob, VMBackend and VMManager can be extended without breaking the simulator.

---

# 4. Domain Model and Job Lifecycle

## 4.1 Do not conflate a CCP Task with an executable container job

The existing `Task` model is designed for algorithmic scheduling and simulation. A real executable job requires additional fields such as container image, command, input/output, execution state, and logs.

Preferred approach:

- Keep the existing `Task` model and its current simulator behavior.
- Add a separate real `ExecutionJob` model.
- Provide a conversion/adapter that maps an ExecutionJob to the algorithm's normalized task representation when scheduling.
- Store the original job specification and actual execution result separately.

If the current model design makes this separation unnecessary, document why before reusing the existing model.

## 4.2 Real job specification

Each real job should support these fields:

| Field | Meaning | Validation |
|---|---|---|
| `id` | Unique job ID | Server-generated |
| `name` | Display name | Required, bounded length |
| `image` | Approved Docker image | Must match allowlist/policy |
| `image_digest` | Immutable image digest | Resolve/pin where supported |
| `command` | Executable and arguments | Structured string/list; never shell-evaluated |
| `environment` | Approved environment variables | Secret values handled separately; deny unsafe keys |
| `cpu_limit` | Requested CPU quota | Positive and within configured maximum |
| `memory_limit_bytes` | Requested memory limit | Positive and within configured maximum |
| `execution_time_estimate` | Initial estimated duration | Optional positive value; not treated as measurement |
| `deadline_at` | Absolute UTC deadline | Optional; timezone-aware |
| `priority` | Scheduling priority | Document whether larger or smaller value wins |
| `profit` | DP objective value | Optional non-negative/validated number |
| `input_manifest` | Approved input files or object references | No arbitrary host paths |
| `output_manifest` | Expected output paths/artifacts | Confined to job workspace |
| `dependency_ids` | Parent job IDs | Must exist and form an acyclic graph |
| `retry_policy` | Retry limit and conditions | Bounded and safe |
| `network_policy` | Network access profile | Default disabled |
| `created_at` | Submission time | Server timestamp |
| `submitted_by` | User/owner | Authenticated identity when auth exists |

Do not let an unauthenticated browser request submit arbitrary commands, host paths, Docker options, bind mounts, privileged settings, or unrestricted images.

## 4.3 Job lifecycle state machine

Use a documented, centrally validated state machine. Suggested states:

```text
SUBMITTED
   |
   +--> VALIDATION_FAILED
   |
   v
BLOCKED (waiting for dependencies)
   |
   v
READY (all dependencies succeeded)
   |
   v
QUEUED
   |
   v
RESERVED (worker resources reserved)
   |
   v
DISPATCHING
   |
   v
RUNNING
   |-------------------|
   v                   v
SUCCEEDED            FAILED
   |
   +--> TIMED_OUT / CANCELLED / RETRY_WAIT as applicable
```

Additional valid terminal states may include `REJECTED`, `SKIPPED_DEPENDENCY_FAILED`, or `DEADLINE_EXPIRED`. Define them once and use them consistently across database, API and UI.

Rules:

- A job cannot become `READY` while any parent dependency is incomplete.
- A job cannot become `RUNNING` until a worker acknowledges dispatch.
- A job cannot become `SUCCEEDED` solely because an HTTP request to the worker returned 200. The container must have actually exited successfully and the worker must return a validated execution result.
- If the worker disconnects during execution, use an explicit `LOST` or `UNKNOWN`/reconciliation state. Do not blindly mark success or retry a potentially non-idempotent job.
- A failed prerequisite must prevent dependent jobs from running. Mark dependents as blocked or skipped with a clear reason.
- Every transition should have a timestamp and reason.

## 4.4 Deadline semantics

Support two concepts clearly:

- **Soft deadline:** Run the job even if it may finish late; record whether it met the deadline.
- **Hard deadline/admission policy:** Do not start a job if it is already impossible/expired under the configured policy. The system may reject, defer or mark it expired, but must explain why.

A scheduler is not allowed to promise that every deadline will be met. Report deadline success rate and deadline violations.

---

# 5. Worker and VM Management

## 5.1 Worker abstraction

A worker is a real machine/VM that can run approved containers. Reuse the existing VMware backend and agent. A worker record should expose:

- Worker ID and name.
- Backend type (`vmware`, `local_docker`, or future supported backend).
- Endpoint/agent URL (credentials stored securely, never shown in full after saving).
- Total CPU quota/capacity.
- Total RAM capacity.
- Available/reserved CPU and RAM.
- Live CPU/RAM usage where available.
- Docker availability and version.
- Agent version and last heartbeat.
- Health state (`ONLINE`, `OFFLINE`, `DEGRADED`, `UNKNOWN`).
- Scheduling enabled/disabled.
- Per-worker execution concurrency limit.
- Optional configured cost rates.

Do not treat a powered-off or disconnected VMware guest as an available execution target.

## 5.2 Heartbeats and capacity

Workers must send a heartbeat at a configurable interval. A heartbeat should update:

- Agent identity and version.
- Host/guest CPU and memory information.
- Docker daemon availability.
- Current running containers/jobs.
- Worker health and last-seen timestamp.

Use **configured capacity minus active NEXUS reservations** for safe scheduling. Live CPU usage is a measurement, not a substitute for reservation accounting. Do not assume that an idle CPU percentage means the worker has unlimited allocatable capacity.

## 5.3 Resource reservation and concurrency safety

Before dispatch:

1. Start a database transaction or use the project's safe reservation mechanism.
2. Confirm that the job remains queued and dependencies are complete.
3. Confirm that the worker is healthy, online, scheduling-enabled and has enough unreserved CPU/RAM.
4. Atomically reserve the requested resources.
5. Change job state to `RESERVED`/`DISPATCHING` and create an execution record.
6. Commit the transaction.
7. Dispatch to the worker.
8. If dispatch definitively fails, release the reservation and record the failure.
9. When the worker confirms completion/failure, release the reservation exactly once.

Protect against two scheduler loops allocating the same capacity. Use transaction/locking/version checks or a single scheduler leader. SQLite is acceptable for a single-controller local demonstration, but do not claim it is a robust multi-controller distributed queue. If multi-host concurrent control-plane deployment is required, plan a PostgreSQL migration and appropriate transactional queue/locking strategy.

---

# 6. Stage 1 — Real Docker Job Execution

**Priority: Highest.** Fix and verify actual Docker execution before adding advanced scheduling.

## 6.1 Goal

Submit one approved container job to a real Docker daemon on a registered worker, enforce CPU and RAM limits, execute the requested program, collect its genuine output and metrics, persist the result, and display it in NEXUS.

## 6.2 Safe initial scope

Start with a small set of approved image/workload templates. Examples:

- `nexus-python-worker` (a project-maintained image) running known Python tasks.
- A video-compression test using a known sample input and a pinned FFmpeg image, only if the environment supports it.
- A report-generation job using a known input fixture.

Do not initially allow arbitrary public images or arbitrary commands from every user. Use a server-side allowlist with pinned tags/digests where practical.

## 6.3 Docker execution behavior

The worker agent should execute the actual approved workload inside Docker. The Docker branch must not merely print a fabricated success payload.

Implementation requirements:

- Use Docker SDK or `docker run` through `subprocess.run`/`Popen` with a list of arguments; never use `shell=True` or concatenate untrusted shell strings.
- Select one approach after inspecting current dependency and deployment constraints. Document it and keep it consistent.
- Verify Docker daemon availability and image availability/pull policy before accepting execution.
- Pin or record the image digest actually used.
- Apply CPU limit (`--cpus` or equivalent) and memory limit (`--memory`); verify the daemon accepted these settings.
- Add a bounded process/container timeout.
- Capture exit code, stdout/stderr logs, start time and end time.
- Bound log size and response payload size.
- Provide a per-job workspace with only explicitly mounted input and output directories.
- Copy/collect output artifacts safely and validate output paths.
- Record the execution mode as Docker, never as direct subprocess.
- Clean up containers and temporary directories on success, failure, timeout and cancellation.

## 6.4 Container security defaults

Unless an administrator explicitly configures a reviewed exception, apply safe restrictions:

- No privileged containers.
- Drop Linux capabilities (`cap-drop=ALL`) and add back only what a reviewed workload requires.
- `no-new-privileges`.
- Non-root container user where the image supports it.
- Read-only root filesystem where possible.
- Bounded writable temporary filesystem and output mount.
- PID/process limit.
- CPU and memory limits.
- Default `network=none`.
- No Docker socket mount.
- No host root filesystem mounts.
- No arbitrary bind mounts.
- No host PID or host network mode.
- No device access by default.
- Image allowlist and size/pull controls.
- Execution timeout and cancellation.
- Do not expose worker agent token inside the job container.

If the worker OS or Docker version cannot enforce a requested security limit, fail closed or mark the job as unsupported. Do not claim isolation that was not applied.

## 6.5 API/UI for Stage 1

Suggested APIs; adapt to existing Flask conventions:

- `POST /api/jobs` — validate and create an approved job.
- `GET /api/jobs` — list and filter jobs.
- `GET /api/jobs/<job_id>` — details and state transitions.
- `POST /api/jobs/<job_id>/cancel` — request cancellation.
- `GET /api/jobs/<job_id>/logs` — bounded logs.
- `GET /api/jobs/<job_id>/artifacts` — list completed output artifacts.

These are real-job APIs and must be protected by the REAL domain/context. Keep simulation-task creation and experiment routes separate. Add a small global mode API (for example `GET/PUT /api/mode`) that changes only the server-side selected view context; it must never dispatch/cancel a job or start a simulation.

Add a simple job submission page/modal and a job detail view. Clearly label the execution backend and worker.

## 6.6 Stage 1 acceptance tests

- Docker absent: job is not reported as successfully executed.
- Docker image not approved: request rejected.
- Invalid CPU/RAM: request rejected before dispatch.
- Valid test container: requested computation really executes in container and returns expected output.
- CPU and memory flags/limits are applied and verifiable.
- Exit code 0 produces success only after container exit.
- Non-zero exit produces failed status and logs.
- Timeout stops the container and records `TIMED_OUT`.
- Cancellation stops the correct container and records cancellation.
- Container cleanup occurs on all terminal paths.
- Output artifact is retrievable and confined to job workspace.
- Database records actual image digest, execution mode, timestamps, exit code and measured runtime.
- Existing simulator and all existing tests remain working.

**Do not proceed to Stage 2 until a live Docker job has been executed and its output, CPU/RAM limits, exit code, runtime and cleanup have been manually verified, or clearly report which live verification is blocked by the environment.**

---

# 7. Stage 2 — Persistent Queue and Real Greedy Scheduler

## 7.1 Goal

Support multiple submitted jobs and schedule them across multiple healthy real workers rather than dispatching one job manually to the first matching guest.

## 7.2 Queue design

- Persist every submitted job before scheduling.
- Maintain explicit `BLOCKED`, `READY`, `QUEUED`, `RESERVED`, `DISPATCHING`, and `RUNNING` states.
- Use one scheduler service/loop with a configurable polling interval for the first local cluster version.
- Do not run a scheduling loop inside a web request.
- Add a start/stop CLI command or dedicated process entry point for the scheduler.
- Use a database lease/leader lock or a documented single-scheduler deployment rule to avoid duplicate scheduling.
- Worker agents execute jobs; the control plane schedules and tracks them.
- Worker polling/dispatch must use authenticated agent requests.
- Recover stale reservations after a defined timeout by querying worker state before releasing capacity or retrying.

## 7.3 Greedy scheduling policies

Reuse the existing EDF, SJF and Priority ordering functions. Add a real-job adapter instead of duplicating the algorithm logic.

Policies:

- **EDF:** earlier effective deadline first.
- **SJF:** shorter estimated runtime first; use historical prediction where available, otherwise the declared estimate/default and clearly record the source.
- **Highest Priority First:** use the documented priority convention from the existing project. Do not silently change whether a smaller or larger number is more important.

Tie-breaking must be deterministic, e.g. priority/deadline/runtime then `created_at` then job ID.

## 7.4 Worker selection policies

Reuse and verify existing strategies:

- First Fit.
- Best Fit.
- Minimum Completion Time (uses estimated remaining queue time/load only if available).
- Minimum Cost (uses configured cost rates; do not invent prices).

For every candidate worker:

- Check worker online/healthy and scheduling enabled.
- Check CPU/RAM capacity after active reservations.
- Check concurrency limit.
- Check image/runtime compatibility.
- Check job constraints and deadline policy.

Only dispatch after a safe reservation.

## 7.5 Scheduling output

Every scheduling decision should record:

- Algorithm and version.
- Job ordering rank.
- Candidate workers considered.
- Rejection reason for each ineligible worker where useful.
- Selected worker.
- CPU/RAM requested and available at decision time.
- Estimated runtime and estimate source.
- Deadline and estimated finish time.
- Placement strategy.
- Decision timestamp.

## 7.6 Stage 2 acceptance tests

- Submit multiple jobs at once and verify they persist in queue.
- EDF/SJF/Priority each produce their expected ordering on deterministic fixtures.
- Multiple healthy workers receive jobs based on chosen placement strategy.
- Offline worker is never selected.
- A worker that lacks CPU or RAM is never selected.
- Concurrent scheduler ticks cannot reserve the same capacity twice.
- Failed dispatch releases reservation exactly once.
- Running jobs retain reservations until completion/failure/confirmed termination.
- Jobs are not duplicated after scheduler restart.
- Simulation mode still works unchanged.
- At least two real workers are used in an end-to-end live demonstration before claiming multi-worker real scheduling is verified.

---

# 8. Stage 3 — DAG-Aware Real Job Workflows

## 8.1 Goal

Move dependency handling from analysis-only functionality into real job readiness and execution.

## 8.2 Workflow representation

A workflow is a directed graph:

- Vertex = real ExecutionJob.
- Directed edge `A -> B` = B depends on successful completion of A.

Reuse current DAG and topological-sort utilities.

## 8.3 Submission validation

- Validate that every dependency ID exists and belongs to the same authorized workflow/owner.
- Reject self-dependencies.
- Reject cycles before any job is dispatched.
- Store edges persistently.
- Return a useful cycle path or validation explanation when possible.
- A job with dependencies starts in `BLOCKED` unless all parents already succeeded.

## 8.4 Readiness rules

A job becomes `READY` only if every direct prerequisite has status `SUCCEEDED`.

- Parent succeeds: re-evaluate dependents and move newly eligible children to READY/QUEUED.
- Parent fails/times out/cancels: dependent jobs remain blocked or become `SKIPPED_DEPENDENCY_FAILED` according to a documented workflow policy.
- Do not run children simply because the parent was dispatched or started.
- Do not infer successful dependency completion from a missing worker response.

## 8.5 Critical path and estimated finish

Reuse Critical Path Method for workflow analysis. Use actual runtime history when available and fallback estimates only with labels. Explain that critical path estimates are predictions, not guarantees.

## 8.6 Stage 3 acceptance tests

- Valid acyclic workflow is accepted.
- Cyclic workflow is rejected before execution.
- Child remains blocked while parent is queued/running.
- Child becomes ready only after parent succeeds.
- Failed parent prevents child execution.
- Independent branches can run in parallel if worker resources allow.
- Critical path and slack outputs are consistent with test fixtures.
- Dashboard displays dependency edges and each job state.

---

# 9. Stage 4 — DP Option and Measured Runtime History

## 9.1 Goal

Connect the existing Multi-Resource Knapsack DP option to real job admission/planning while collecting measured execution history and producing transparent runtime estimates.

## 9.2 Important DP limitation

The existing DP solves a multi-resource 0/1 knapsack variant using aggregate CPU and RAM capacities. A real worker pool is a set of individual bins, often with heterogeneous capabilities. Aggregate feasibility does not guarantee individual placement feasibility.

Required approach:

1. Build a candidate set from jobs that are READY and eligible under dependencies/deadlines.
2. Run the existing DP to select a high-value subset under an explicitly stated aggregate capacity/budget horizon.
3. Run a placement-feasibility stage against individual worker capacities.
4. If the selected set cannot be placed, apply a deterministic repair/re-optimization rule or use a placement-aware selection method. Document the exact method and complexity.
5. Never dispatch a job that does not fit an individual worker.
6. Jobs not selected by the current DP planning batch remain queued; do not silently delete/reject them.
7. Persist the selected set, rejected-from-current-plan set, actual placement feasibility and achieved profit separately.

Do not claim that ordinary two-dimensional aggregate knapsack exactly solves heterogeneous multi-bin VM allocation.

## 9.3 Runtime measurements

Persist one `JobExecution` record for each attempt and a separate `RuntimeObservation` or equivalent history record. A retry is a new attempt, not an overwrite of the old attempt.

Recommended measurements:

- Submitted timestamp.
- Queue-ready timestamp.
- Worker-reserved timestamp.
- Container start timestamp.
- Container finish timestamp.
- Queue wait duration (ready -> actual start; also retain submitted -> start if useful).
- Actual wall-clock execution duration (container start -> finish).
- CPU time consumed if Docker/cgroups exposes it.
- CPU usage samples or peak sampled CPU percentage.
- Peak memory bytes and percentage of the enforced limit if measurable.
- Configured CPU quota and memory limit.
- Image digest, command template/workload class, input size, worker hardware profile.
- Exit code, timeout/failure status, logs reference.
- Metric source and quality/availability flags.

Use a monotonic clock for local durations and UTC wall-clock timestamps for audit/display. Do not use simulated clock values in real execution records.

## 9.4 CPU and memory measurement

Implement a documented sampler on the worker while a container is running:

- Prefer Docker Engine stats/API or cgroup v2 counters where available.
- Sample at a configurable interval, initially around one second, and make the interval configurable for testing.
- Record peak RAM from a trustworthy source (`memory.peak`, Docker stats max/usage where supported, or clearly labelled sampled peak).
- Record CPU as both raw/normalized values where possible: CPU usage relative to the configured container quota and/or host CPU capacity.
- Store `NULL`/`unavailable` when the platform cannot report a metric. Never replace missing telemetry with 0 or 100%.
- Document that a one-second sampler can miss short spikes; label values as sampled peaks unless an exact kernel counter is used.

## 9.5 Runtime estimator — no ML initially

Build a small, testable service:

- First choice: median runtime of comparable successful prior jobs.
- Optional smoothing: Exponential Moving Average (EMA) with configurable alpha.
- Group by workload class/image digest, input-size range, worker profile/CPU architecture and relevant resource limit.
- Avoid using failed, timed-out, or incomparable executions as successful runtime samples; retain them for failure analysis.
- Use a cold-start fallback such as user estimate, template default, or global workload-class median, and label its source.
- Return estimate, number of observations, confidence/quality indicator, and source.
- Do not claim statistical certainty. Do not call this ML.
- Store the estimate used at scheduling time as well as the eventual actual runtime, so prediction error can be measured.

Useful evaluation metrics:

- Mean Absolute Error (MAE).
- Median Absolute Error.
- Mean Absolute Percentage Error only where actual runtime is safely non-zero and appropriate.
- Prediction bias (over/under estimate).
- Error by workload class and worker profile.

## 9.6 Stage 4 acceptance tests

- Runtime observations are created only from real successful execution metrics with known provenance.
- Every retry creates a separate attempt.
- Queue wait and execution duration are computed from correct timestamps.
- Missing CPU/RAM telemetry is stored as missing, not fabricated.
- Peak memory and CPU sampler behavior is tested with mocked fixtures and at least one live Docker container where available.
- Runtime estimator falls back correctly with no history.
- Repeated comparable jobs change the estimate in the expected direction.
- Estimator reports sample count and estimate source.
- Prediction error is computed from stored estimate vs actual runtime.
- DP-selected jobs are individually placeable before dispatch.
- Non-selected jobs remain queued.

---

# 10. Stage 5 — Dashboard, Results, and Experiments

## 10.1 Global mode selector and dashboard modes

The entire application must use the global REAL / SIMULATION selector defined in Section 1.4 and enforced in Section 3.2. This is not a local dashboard filter.

- In `REAL MODE`, Dashboard and every other page load only real execution/worker records and real measurements.
- In `SIMULATION MODE`, Dashboard and every other page load only simulated records. Within this mode the user may choose synthetic datasets or `TRACE REPLAY` as a simulation input/source.
- `TRACE REPLAY` is not a third top-level operating mode and never executes the original trace jobs as real containers.

Do not aggregate simulation and real data into one chart, counter, report or history list. A dedicated comparison report may display both side by side only if each series and value is explicitly labelled with its provenance and units.

## 10.2 Real execution dashboard

Display:

- Total submitted, blocked, queued, reserved, running, succeeded, failed, timed-out and cancelled jobs.
- Current worker status and heartbeat.
- CPU/RAM configured capacity, reservations and live usage separately.
- Running containers and assigned workers.
- Queue length and queue waiting time.
- Actual execution time and runtime estimate.
- Peak sampled CPU and RAM, with source/availability labels.
- Deadline status and violations.
- Execution logs and output artifacts.
- Per-workflow DAG state and critical path.

## 10.3 Simulation/trace dashboard

Retain existing content and add clear source labels:

- Synthetic generated dataset.
- Imported public trace subset.
- Trace replay configuration and time scaling.
- Algorithm runtime.
- Simulated task execution/makespan.
- CPU/RAM simulated utilization.
- Completed/rejected/unallocated tasks.
- Deadline violations.
- Cost model inputs and results.
- Theoretical vs empirical complexity observations.

## 10.4 Real job detail page

Show:

- Job specification (safe, non-secret fields).
- Dependency graph and parent/child states.
- Scheduling algorithm and placement strategy.
- Selected worker and reason.
- Requested CPU/RAM and reserved capacity.
- Actual container image digest and execution mode.
- State transition timeline.
- Start/finish timestamps, queue wait, wall runtime.
- CPU/RAM telemetry and whether sampled/estimated/unavailable.
- Exit code, logs, and output artifacts.
- Retry attempts and failure reason.

## 10.5 Experiments

Support at least three experiment families:

### A. Synthetic simulation experiments

- Fixed random seeds.
- Small/medium/large workload sizes.
- Best/expected/worst data distributions.
- Same tasks and VM fleet across algorithms.
- EDF, SJF, Priority, heuristic baseline, and DP where applicable.
- Repeated timing runs for algorithm runtime.

### B. Real container experiments

- Use safe, deterministic, known container workloads.
- Run on a documented worker configuration.
- Repeat comparable executions.
- Record actual runtime, queue waiting, peak memory, CPU samples, success/failure, and worker load.
- Keep real measurements separate from simulation.

### C. Public trace replay experiments

- Replay historical events through the simulation engine, not as real execution.
- Allow controlled time scaling and sampling/subsetting.
- Preserve trace source/version/field provenance.
- Compare scheduler behavior using the same trace window across policies.

Charts/tables should include, when supported by actual data:

- Algorithm runtime.
- Task/job makespan.
- Queue waiting time.
- Throughput and completion rate.
- Deadline success/violation rate.
- CPU utilization.
- RAM utilization.
- Rejected/unallocated work.
- DP selected profit vs achievable placed profit.
- Runtime-estimation error.
- Cost.
- Energy only if measured or explicitly labelled estimated.

---

# 11. Public Cloud Trace Support

## 11.1 Goal

Add an optional trace ingestion and replay subsystem for large-scale experiments. It is not part of real container execution.

Candidate sources:

- Google Borg Cluster Trace.
- Alibaba Cluster Trace.
- Azure Public Dataset.

Use the official source documentation for the exact version, schema, terms of use, and download method. Do not assume all traces contain the same task fields.

## 11.2 Trace adapter design

Create source-specific adapters that map the subset of source fields into a normalized internal event/job representation.

Each imported record should preserve:

- Source dataset name and release/version.
- Original record identifier.
- Source timestamp/units.
- Original fields or reference to raw row.
- Normalized fields.
- Fields that are unavailable.
- Any transformation or assumption applied.

Do not fabricate deadlines, priority, RAM, profit, dependencies or execution durations if the source does not provide them. If an experiment needs a missing field, use an explicitly named scenario assumption and show it in the experiment metadata.

## 11.3 Trace replay

- Replay via the existing simulation clock or a dedicated virtual clock.
- Support time scaling (e.g. replay 1 hour of trace in 1 minute) without changing original recorded timestamps.
- Allow selecting a bounded time window and sample size.
- Reproduce runs using a saved configuration and source subset.
- Keep raw large datasets outside Git; add only small fixtures and instructions.
- Provide an importer report with rows read, rows accepted, rows skipped, missing-field counts and mapping assumptions.

## 11.4 Stage acceptance tests

- Each adapter has a small, redistributable or generated fixture.
- Missing source fields remain null/unavailable.
- Time units and conversions are tested.
- Replaying the same fixture/configuration twice produces deterministic event order and comparable outputs.
- Simulation records clearly identify `TRACE_REPLAY` as their source.
- No public trace replay record is labelled as an actually executed Docker workload.

---

# 12. Cost and Energy Semantics

## 12.1 Cost

Cost may be calculated from administrator-configured worker rates, such as CPU-second and RAM-GB-second. The rate source must be visible and configurable.

- Do not hardcode a price as though it were a real cloud provider price.
- Keep estimated cost and actual billed cost distinct.
- For VMware/local worker experiments, label cost as a configured model or estimate, not a provider invoice.

## 12.2 Energy

Energy is not currently measured by the project. Do not add a dashboard widget that displays fake energy values.

Potential future implementations:

- Read hardware energy counters such as Intel RAPL when available and permitted.
- Use an external power meter.
- Use an explicit power model calibrated from measured hardware, clearly label it as an estimate.

If no trustworthy source is available, display `Unavailable` and document why. Energy is a later optional extension, not a blocker for the first real Docker job.

---

# 13. Security, Reliability, and Operational Requirements

## 13.1 Authentication

- Preserve the guest-agent Bearer-token approach or improve it without breaking existing VMware functionality.
- Use unique credentials per worker where practical.
- Store secrets in environment variables or a secure secret store, never in source code or UI responses.
- Support token rotation and revocation.
- Do not log authorization headers or secret environment variables.
- For deployment over an untrusted network, use TLS; do not send long-lived bearer tokens over plain Internet HTTP.

## 13.2 Job submission and command safety

- Never pass a user-controlled shell string to `shell=True`.
- Accept structured command/argument arrays or a fixed server-side workload template.
- Apply image allowlisting and resource maxima.
- Reject arbitrary Docker flags, privileged mode, host mounts, Docker socket mounts and host networking.
- Validate environment variables and redact secrets.
- Restrict input/output paths to a job-specific workspace.

## 13.3 Worker reliability

- Use heartbeats and last-seen timeouts.
- Reconcile job state after agent restart.
- Make dispatch idempotent using a unique execution/attempt ID.
- Use bounded retries and distinguish safe retryable jobs from non-idempotent jobs.
- Release reservations exactly once.
- Clean up abandoned containers and workspaces through a safe reconciliation process.

## 13.4 Logging and audit

Record who submitted the job, which worker ran it, what approved image digest was used, which scheduler/placement policy was used, when state transitions occurred, and why the job succeeded/failed. Exclude secrets and sensitive environment values.

## 13.5 No overclaiming

Do not describe the system as production-ready, multi-tenant, fault-tolerant, energy-efficient, or public-cloud-enabled unless the corresponding feature is implemented, configured, and verified. Use accurate terms such as `local worker`, `VMware guest`, `private worker cluster prototype`, `simulated trace replay`, and `measured runtime`.

---

# 14. Testing Strategy

## 14.1 Preserve current tests

Run the existing full suite before changes and after each stage. Preserve known failures as visible until fixed for a real reason. Do not delete/skip/weaken assertions to get green results.

## 14.2 Unit tests

Add tests for:

- Job request validation.
- State transition rules.
- DAG validation and dependency readiness.
- Job-to-existing-Task adapter.
- EDF/SJF/Priority ordering on real-job fixtures.
- Worker capacity checking.
- Atomic reservation behavior.
- Runtime estimator behavior and cold start.
- Telemetry parsing and unavailable metrics.
- Trace field mapping/time conversion.
- Cost calculation provenance.

## 14.3 Integration tests with mocks

Mock Docker/worker agent and verify:

- Image allowlist.
- Safe argument construction.
- Resource limit arguments.
- Timeout and cancellation.
- Exit-code handling.
- Logs and artifacts.
- Database lifecycle and retries.
- Worker disconnect/reconciliation.

Mocks prove orchestration behavior only. They do not prove Docker actually ran a container.

## 14.4 Live integration tests

When Docker and a worker are available, execute at least:

1. A short known container job that prints a deterministic result.
2. A CPU-limited workload.
3. A memory-limited workload that stays below the configured limit.
4. A deliberate failure workload.
5. A timeout/cancellation workload.
6. Two or more queued jobs scheduled across available workers.
7. A DAG workflow with a parent and dependent child.

Capture evidence: command used, job ID, worker, image digest, configured limits, exit code, logs, timestamps and observed metrics. Do not publish secrets.

## 14.5 Global execution-mode tests

Add automated tests for the Section 3.4 acceptance criteria. At minimum verify:

- New session defaults to REAL MODE.
- Mode preference persists server-side across navigation and refresh.
- The common selector appears on every main page.
- REAL queries return only real-job/worker/execution records.
- SIMULATION queries return only simulated-task/VM/experiment records.
- Simulation APIs cannot dispatch Docker jobs, invoke worker agents or call VMware lifecycle methods.
- Real APIs cannot create simulated tasks or start benchmark/trace-replay runs.
- Stale requests from the previous mode are rejected safely.
- Missing real infrastructure does not trigger a synthetic-data fallback.
- Mode selection itself has no job submission, container, worker lifecycle or simulation-run side effect.
- A real job continues while the browser switches to SIMULATION MODE and is visible with its actual state after switching back to REAL MODE.
- Charts, counters, exports, search, history and pagination remain scoped to the selected mode.

## 14.6 Regression checks

At minimum verify:

- Existing home/dashboard routes.
- Tasks and VM pages.
- Scheduler and report routes.
- EDF/SJF/Priority.
- Standard and optimized DP equivalence on supported fixtures.
- DAG and cycle-detection tests.
- Sequential/concurrent simulator capacity invariants.
- Existing benchmark exports.
- VMware status/discovery/registration/dispatch tests.
- All new real-job paths.
- Global REAL/SIMULATION mode isolation and mode-switch running-job guarantees.

---

# 15. Implementation Phases and Definition of Done

Antigravity must implement these phases in order. Keep each phase independently runnable and testable.

| Phase | Scope | Required outcome |
|---|---|---|
| 0 | Repository audit, baseline and mode architecture | Verified code map; server-side REAL/SIMULATION context and isolation design; no regressions |
| 1 | Real Docker execution | One real approved container job executes with limits, output and metrics; REAL MODE can show its actual state |
| 2 | Persistent queue + Greedy | Multiple real jobs are scheduled to eligible workers safely; real queue and simulation queue stay separate |
| 3 | DAG workflows | Dependencies gate real job readiness and execution; simulation DAG remains available independently |
| 4 | DP + runtime history | DP planning is placement-safe; real measurements drive transparent estimates; simulation DP remains unchanged |
| 5 | Global mode UI, dashboard + experiments | Shared selector is wired across every page; all REAL/SIMULATION page data and actions are isolated |
| 6 | Public trace adapters | Selected trace subsets can be imported and replayed reproducibly in SIMULATION MODE only |
| 7 | Multi-worker hardening | More than one real worker is verified; failure handling and recovery are tested in REAL MODE |

A phase is complete only when:

- Code exists in the repository.
- Automated tests cover critical behavior.
- Relevant existing tests still pass or any pre-existing failure is accurately explained.
- Live tests are completed where the acceptance criteria require them, or explicitly marked pending due to environment limits.
- Documentation and `.env.example` are updated.
- No secret or local-only artifact is accidentally committed.
- The final phase report lists the exact changed files and test commands/results.

---

# 16. Suggested Configuration

Extend `.env.example` with documented settings only when they are actually used. Suggested names (adapt to current conventions):

```dotenv
# Global interface mode (new sessions default to REAL; mode is also persisted server-side)
NEXUS_DEFAULT_EXECUTION_MODE=REAL

# Real execution feature gate (separate from the selected interface mode)
NEXUS_REAL_EXECUTION_ENABLED=false

# Worker agent
NEXUS_WORKER_AGENT_TOKEN=replace-with-a-long-random-secret
NEXUS_WORKER_HEARTBEAT_SECONDS=10
NEXUS_WORKER_OFFLINE_AFTER_SECONDS=45

# Docker execution policy
NEXUS_DOCKER_ENABLED=false
NEXUS_DOCKER_ALLOWED_IMAGES=nexus-python-worker:stable
NEXUS_DOCKER_DEFAULT_NETWORK=none
NEXUS_DOCKER_MAX_CPU=4
NEXUS_DOCKER_MAX_MEMORY_MB=4096
NEXUS_DOCKER_DEFAULT_TIMEOUT_SECONDS=300
NEXUS_DOCKER_LOG_LIMIT_MB=10
NEXUS_DOCKER_STATS_INTERVAL_SECONDS=1

# Real queue/scheduler
NEXUS_REAL_SCHEDULER_ENABLED=false
NEXUS_SCHEDULER_POLL_SECONDS=2
NEXUS_SCHEDULER_MAX_DISPATCH_PER_TICK=10
NEXUS_WORKER_MAX_CONCURRENT_JOBS=2

# Runtime estimator
NEXUS_RUNTIME_ESTIMATOR=median
NEXUS_RUNTIME_EMA_ALPHA=0.3
NEXUS_RUNTIME_MIN_SAMPLES=3

# Optional trace directory (large trace files stay outside Git)
NEXUS_TRACE_DATA_DIR=./local_traces
```

These are proposed names, not a requirement to create unused configuration knobs. Validate numeric ranges and safe defaults. Real execution should be disabled by default until an administrator explicitly enables it and configures approved images/workers.

---

# 17. User-Facing Workflows

## 17.1 Submit a real job

1. User selects `REAL MODE` using the global selector.
2. User opens `Real Jobs`.
3. User selects an approved workload/image template.
4. User supplies validated parameters and input files.
5. User chooses CPU/RAM limits within the allowed maximum.
6. User optionally sets deadline, priority and dependencies.
7. NEXUS validates and stores the job in the real-job domain.
8. Job waits for dependency completion if required.
9. Ready job enters the real persistent queue.
10. Scheduler selects the job and a compatible real worker.
11. NEXUS reserves real worker resources and dispatches to the worker.
12. Worker runs the actual Docker container.
13. Worker returns terminal status, output, logs and measurements.
14. NEXUS persists the execution attempt, releases the reservation, and updates dependencies.
15. Dashboard displays the complete timeline and actual measurements.
16. User may switch to SIMULATION MODE; the real job continues unaffected in the background.

## 17.2 Run a simulation experiment

1. User selects `SIMULATION MODE` using the global selector.
2. User chooses a synthetic dataset or imported trace subset.
3. User fixes seed, time window, VM fleet and experiment parameters.
4. User selects EDF/SJF/Priority/heuristic/DP.
5. NEXUS runs all selected algorithms against equivalent input conditions.
6. Results are saved with theoretical/empirical labels in the simulation domain.
7. Dashboard compares algorithm runtime, makespan, utilization, waiting, throughput and deadline behavior.
8. Simulation actions never dispatch real containers or modify real workers.

## 17.3 Compare real execution with simulation

The user may choose a normalized workload fixture and run:

- A real container test on a worker.
- A simulation using the same declared CPU/RAM/runtime assumptions.

Display the difference clearly. Do not claim that a simulated VM and a physical guest are equivalent hardware.

---

# 18. Required Antigravity Final Report

After each phase, provide:

1. **Phase completed:** exact phase and scope.
2. **Files created:** complete list.
3. **Files modified:** complete list.
4. **Architecture changes:** what calls what; identify real vs simulated paths and explain how global mode is enforced server-side.
5. **Behavior implemented:** concrete user-visible and backend behavior, including the pages that switch with REAL / SIMULATION mode.
6. **Security controls:** actual Docker restrictions and worker auth implemented.
7. **Database changes:** tables/columns/migration behavior.
8. **Tests executed:** exact commands and counts.
9. **Live verification:** exact job IDs, worker, image digest, resource limits, exit code, runtime and metrics if actually tested.
10. **Unverified items:** anything only mocked, not available in the environment, or still incomplete.
11. **Known limitations:** be specific.
12. **Run instructions:** exact PowerShell commands for Windows control plane and exact Linux commands for guest workers where relevant.
13. **Git status:** branch, changed files and whether there are uncommitted changes. Do not commit or push unless the user explicitly requests it.
14. **Next phase:** state the next acceptance criteria, not a vague future promise.

Never write “fully implemented”, “real Docker execution verified”, “multi-worker scheduling verified”, “trace support complete”, or “energy measured” unless the corresponding evidence exists.

---

# 19. Full Antigravity Implementation Prompt — Use This Master Specification

Copy the following prompt into Antigravity while this complete Markdown file is available at the repository root:

> You are modifying the existing NEXUS Cloud repository. Read the entire `NEXUS_CLOUD_EVOLUTION_AND_ANTIGRAVITY_IMPLEMENTATION_SPEC.md` before editing any code. Treat it as the master product and technical specification. The final product must be ONE application with a persistent global REAL / SIMULATION selector and two strictly separated execution/data environments. REAL MODE is the default selected interface mode; SIMULATION MODE is selected explicitly. REAL MODE being selected must not automatically enable or launch a job. If real execution is not configured, show a clear real-environment unavailable/setup state; do not silently show simulated data.
>
> First audit the actual checkout: branch, `git status`, project structure, models, migrations, APIs, services, UI/base layout, DAA algorithms, simulator, VMware backend/agent, Docker execution branch, datasets, docs, and tests. Report the baseline and identify which specification items already exist, are partial, or are missing. Do not trust old summaries over the current code.
>
> Then implement the complete specification sequentially through Phases 0–7. Do not stop after producing an audit or plan. At each phase, implement the code, add/adjust tests, run the relevant tests, fix regressions, update documentation and report what is truly complete before moving to the next phase. Keep each phase independently runnable. If a required live environment (Docker daemon, powered-on guest, additional worker or trace file) is unavailable, implement and test all safe portions possible, mark live verification as PENDING, give exact commands needed for verification, and continue with phases that do not depend on that unavailable environment. Do not fabricate results.
>
> Implement the global mode as a backend-enforced application context, not a frontend-only toggle. Put the REAL / SIMULATION selector in the shared header so it is accessible from every page. Persist the selected view mode server-side across navigation and refresh. Wire Dashboard, Tasks/Jobs, Queue, Virtual Machines/Workers, Scheduler, Algorithms, Benchmarks, Reports, History and Monitoring to the selected domain. REAL pages must query real jobs/workers/measurements only; SIMULATION pages must query simulated tasks/VMs/experiments only. Mode switching must refresh all relevant data and controls. A no-worker REAL MODE must show an honest unavailable state, never synthetic fallback. SIMULATION MODE must never call Docker, real worker dispatch or VMware lifecycle operations. Switching modes must never cancel, pause, stop or alter running real jobs; they continue in the background and are visible again when REAL MODE is selected. Trace replay is a SIMULATION sub-feature, not a third top-level mode.
>
> Fix the existing Docker guest-agent placeholder so an approved requested workload genuinely executes inside the container and the returned result comes from that process. Implement safe image allowlisting, pinned/recorded image identity, structured command arguments (no shell interpolation), CPU/RAM limits, secure isolation defaults, bounded timeout/logs, job-scoped workspaces, output validation, real exit-code handling, cancellation/cleanup and persistent execution attempts/measurements. Do not claim Docker execution based on a container that only prints a success JSON payload.
>
> Implement the persistent real-job queue and connect the existing EDF, SJF and Priority policies plus compatible worker placement to multiple real jobs. Maintain atomic CPU/RAM reservations, worker heartbeats, capacity/health checks, dispatch acknowledgements, failure reconciliation and reservation release. Preserve the existing simulated scheduler as a separate mode. Integrate DAG dependencies into real job readiness so dependent jobs cannot start until prerequisites succeed. Integrate the existing Multi-Resource Knapsack DP as a placement-aware real admission/planning option without claiming aggregate capacity proves individual-worker feasibility. Collect actual per-attempt runtime, queue wait, CPU samples/peak, RAM samples/peak, exit status and provenance where available; store missing metrics as unavailable, never invent them. Add a transparent median/EMA runtime estimator with sample count and prediction-error reporting; do not add ML initially.
>
> Keep public trace adapters and replay inside SIMULATION MODE. Add bounded import/normalization for selected Google Borg, Alibaba and Azure trace subsets; retain source provenance and missing fields; keep large raw traces outside Git. Keep synthetic experiments and real execution reports separate. Any real/simulation comparison must present both sources separately and disclose hardware/model assumptions. Do not fabricate energy usage; label energy unsupported unless genuinely measured or explicitly estimated by a documented model.
>
> Preserve all existing DAA algorithms, simulator features, seed-based datasets, SQLite records, VMware functionality, routes and Gallery Vermilion UI. Extend rather than rebuild. Do not weaken or delete tests to obtain passing results. Do not introduce Kubernetes or public-cloud provisioning unless explicitly required by a later approved scope. Keep secrets and local environment files out of Git. Do not commit, push, merge or create a PR unless the user explicitly asks.
>
> At the end of every phase, report exact files created/modified, architecture/data-flow changes, database migrations, security controls, exact test commands and results, live verification evidence, unverified items, limitations and run instructions. Never claim a feature is complete unless its acceptance criteria have passed. Continue through the full roadmap in order, while keeping the repository runnable and reporting any blocker honestly.

---

# 20. Final Product Definition

The final target is not “replace the simulator with Docker.” It is one NEXUS application with a global REAL / SIMULATION selector and two distinct operating environments:

- **REAL MODE:** A real execution subsystem that schedules and runs approved containerized jobs on registered worker nodes, collects actual results/telemetry and keeps running jobs alive independently of the browser's selected view.
- **SIMULATION MODE:** The existing DAA simulator for synthetic workloads, public-trace replay, deterministic scheduling experiments, algorithm comparisons and large-scale reproducible analysis.
- **Shared DAA scheduling layer:** Reusable EDF, SJF, Priority, DP and dependency-aware planning logic with mode-specific resource adapters. A decision is not considered real execution until the real worker acknowledges and runs the job.
- **Strict domain separation:** Real jobs/workers/measurements and simulation tasks/VMs/results remain distinct in persistence, services, APIs, dashboards, history and exports.
- **Measurement and history:** Store actual observations with provenance and estimate future runtime transparently. Keep estimates distinct from measurements.
- **Unified interface:** One shared navigation and dashboard design, with every page switching to the selected mode's valid data and actions. There is no silent cross-mode fallback.

The project should first prove one genuine Docker job, then multiple real jobs, then dependency-aware jobs, then DP/runtime-history integration, then the complete global-mode UI, public trace experiments and multi-worker hardening.

**Preserve the original NEXUS CCP work throughout. The simulator remains essential for algorithm analysis; real execution makes the project more practical, not less algorithmic.**
