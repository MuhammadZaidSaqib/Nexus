/* NEXUS Cloud — Interactive Scheduler Page Controller */

(function () {
    "use strict";

    const algoSelect = document.getElementById("schedAlgorithm");
    const alertHost = document.getElementById("globalAlertHost");

    function showAlert(msg, kind = "success") {
        if (!alertHost) return;
        alertHost.innerHTML = `<div class="alert alert-${kind} alert-dismissible fade show py-2 small" role="alert">${msg}<button type="button" class="btn-close btn-sm" data-bs-dismiss="alert"></button></div>`;
    }

    function toggleDpInputs() {
        const isDp = algoSelect && algoSelect.value === "dp";
        document.querySelectorAll(".dp-only").forEach(el => {
            if (isDp) el.classList.remove("d-none");
            else el.classList.add("d-none");
        });
    }

    function renderDecisions(decisions) {
        const tbody = document.getElementById("allocationResultsBody");
        if (!tbody) return;
        if (!decisions || !decisions.length) {
            tbody.innerHTML = `<tr><td colspan="9" class="text-center text-muted py-4">No allocation decisions returned.</td></tr>`;
            return;
        }
        tbody.innerHTML = decisions.map(d => {
            const deadlineBadge = d.completion_status === "rejected"
                ? `<span class="status-badge status-rejected">Rejected</span>`
                : (d.deadline_met
                    ? `<span class="status-badge status-completed">Met</span>`
                    : `<span class="status-badge status-rejected">Missed</span>`);
            return `
                <tr>
                    <td class="fw-medium text-dark">#${d.task_id} ${d.task_name}</td>
                    <td>${d.cpu_required} CPU / ${d.ram_required} GB</td>
                    <td>${d.allocated_vm_name || "—"}</td>
                    <td>${d.start_time !== null && d.start_time !== undefined ? d.start_time : "—"}</td>
                    <td>${d.finish_time !== null && d.finish_time !== undefined ? d.finish_time : "—"}</td>
                    <td>${d.deadline}</td>
                    <td>${deadlineBadge}</td>
                    <td><span class="status-badge status-${d.completion_status}">${d.completion_status}</span></td>
                    <td>$${Number(d.execution_cost || 0).toFixed(2)}</td>
                </tr>
            `;
        }).join("");
    }

    function renderSimulationOutput(data) {
        const m = data.metrics;
        document.getElementById("simSummarySection").classList.remove("d-none");
        document.getElementById("simScheduled").textContent = `${m.scheduled_tasks} / ${m.total_tasks}`;
        document.getElementById("simAlgoMeta").textContent = `${data.algorithm_name} (${data.execution_model}, ${data.vm_strategy})`;
        document.getElementById("simUtil").textContent = `${m.cpu_utilization}% / ${m.ram_utilization}%`;
        document.getElementById("simViolations").textContent = String(m.deadline_violations);
        document.getElementById("simMakespan").textContent = `Makespan: ${m.makespan} | Throughput: ${m.throughput}`;
        document.getElementById("simCost").textContent = `$${Number(m.total_cost).toFixed(2)}`;
        document.getElementById("simRuntime").textContent = `Runtime: ${m.algorithm_runtime_ms} ms`;

        const dpPanel = document.getElementById("dpKnapsackPanel");
        if (data.knapsack_summary) {
            const ks = data.knapsack_summary;
            dpPanel.classList.remove("d-none");
            document.getElementById("dpSummaryText").textContent =
                `Selected ${ks.selected_task_ids.length} optimal tasks (Profit=${ks.total_profit}) using ${ks.total_cpu}/${ks.cpu_capacity} CPU and ${ks.total_ram}/${ks.ram_capacity} GB RAM across ${ks.state_count.toLocaleString()} DP states.`;
        } else {
            dpPanel.classList.add("d-none");
        }

        renderDecisions(data.decisions);
    }

    let cachedVmwJobs = [];

    async function loadHistory() {
        const [runsRes, jobsRes, vmwRes] = await Promise.all([
            fetch("/api/schedule/results"),
            fetch("/api/vmware/jobs"),
            fetch("/api/vmware/vms"),
        ]);
        const runs = ((await runsRes.json()).data) || [];
        const jobs = ((await jobsRes.json()).data) || [];
        const vmwVms = ((await vmwRes.json()).data) || [];
        const vmById = {};
        vmwVms.forEach(v => { vmById[v.vm_id] = v; });
        cachedVmwJobs = jobs;
        const tbody = document.getElementById("runHistoryBody");

        const merged = [
            ...runs.map(r => ({ kind: "simulated", ts: r.created_at || "", item: r })),
            ...jobs.map(j => ({ kind: "vmware", ts: j.created_at || "", item: j })),
        ].sort((a, b) => (b.ts > a.ts ? 1 : b.ts < a.ts ? -1 : 0));

        if (!merged.length) {
            tbody.innerHTML = `<tr><td colspan="12" class="text-center text-muted py-4">No simulation runs or VMware jobs recorded yet.</td></tr>`;
            return;
        }
        tbody.innerHTML = merged.map(entry => {
            if (entry.kind === "simulated") {
                const r = entry.item;
                return `
                    <tr>
                        <td>Run #${r.run_id}</td>
                        <td><span class="badge bg-secondary">SIMULATED</span></td>
                        <td class="fw-semibold text-dark">${r.algorithm_name}</td>
                        <td><code>${r.execution_model}</code></td>
                        <td>${r.scheduled_tasks} / ${r.total_tasks}</td>
                        <td>${r.rejected_tasks}</td>
                        <td>${r.deadline_violations}</td>
                        <td>${r.cpu_utilization}%</td>
                        <td>${r.ram_utilization}%</td>
                        <td>$${Number(r.total_cost).toFixed(2)}</td>
                        <td>${r.algorithm_runtime_ms}</td>
                        <td><button type="button" class="btn btn-outline-primary btn-xs" data-inspect="${r.run_id}">View</button></td>
                    </tr>
                `;
            }
            const j = entry.item;
            const statusClass = j.status === "completed" ? "status-completed" : "status-rejected";
            const vmObj = vmById[j.vm_id];
            const vmMetrics = (vmObj && vmObj.metrics) ? vmObj.metrics : {};
            const cpuTxt = vmMetrics.guest_cpu_utilization_pct != null ? `${Number(vmMetrics.guest_cpu_utilization_pct).toFixed(1)}%` : "N/A";
            const ramTxt = vmMetrics.guest_ram_used_pct != null ? `${Number(vmMetrics.guest_ram_used_pct).toFixed(1)}%` : "N/A";
            const rejectedCount = j.status === "completed" ? 0 : 1;
            const violationCount = j.status === "completed" ? 0 : 1;
            const schedTxt = j.status === "completed" ? "1 / 1" : "0 / 1";
            return `
                <tr>
                    <td>Job #${j.job_id}</td>
                    <td><span class="badge bg-primary">REAL VMWARE</span></td>
                    <td class="fw-semibold text-dark">${j.algorithm_used}</td>
                    <td><code>${j.workload_type}</code> <div class="small text-muted">${j.vm_name || "Unassigned"}</div></td>
                    <td>${schedTxt} <span class="status-badge ${statusClass} ms-1">${j.status}</span></td>
                    <td>${rejectedCount}</td>
                    <td>${violationCount}</td>
                    <td>${cpuTxt}</td>
                    <td>${ramTxt}</td>
                    <td>Local</td>
                    <td>${j.execution_time_ms != null ? j.execution_time_ms : "N/A"}</td>
                    <td><button type="button" class="btn btn-outline-primary btn-xs" data-inspect-job="${j.job_id}">View</button></td>
                </tr>
            `;
        }).join("");
    }

    if (algoSelect) {
        algoSelect.addEventListener("change", toggleDpInputs);
        toggleDpInputs();
    }

    document.getElementById("seedAndReadyBtn").addEventListener("click", async function () {
        await fetch("/api/vms/seed", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ replace_existing: false }),
        });
        await fetch("/api/tasks/import", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ sample: true, replace_existing: true }),
        });
        showAlert("Sample VMs (VM-01..03) and 10 sample tasks loaded.", "success");
    });

    document.getElementById("schedulerForm").addEventListener("submit", async function (e) {
        e.preventDefault();
        const algo = algoSelect.value;
        const vmStrategy = document.getElementById("schedVmStrategy").value;
        const execModel = document.getElementById("schedExecModel").value;

        const isDp = algo === "dp";
        const endpoint = isDp ? "/api/schedule/dp" : "/api/schedule/greedy";
        const body = isDp
            ? {
                vm_strategy: vmStrategy,
                execution_model: execModel,
                cpu_capacity: document.getElementById("dpCpuCap").value || null,
                ram_capacity: document.getElementById("dpRamCap").value || null,
            }
            : {
                algorithm: algo,
                vm_strategy: vmStrategy,
                execution_model: execModel,
            };

        const btn = document.getElementById("runSimulationBtn");
        btn.disabled = true;
        btn.textContent = "Running...";
        try {
            const res = await fetch(endpoint, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(body),
            });
            const payload = await res.json();
            if (!res.ok) {
                showAlert(payload.message || "Simulation failed.", "danger");
                return;
            }
            showAlert(`Simulation run #${payload.data.run_id} (${payload.data.algorithm_name}) completed.`, "success");
            renderSimulationOutput(payload.data);
            loadHistory();
        } finally {
            btn.disabled = false;
            btn.textContent = "Start Simulation";
        }
    });

    document.getElementById("runHistoryBody").addEventListener("click", async function (e) {
        const jobId = e.target.getAttribute("data-inspect-job");
        if (jobId) {
            const job = cachedVmwJobs.find(item => String(item.job_id) === jobId);
            if (!job) return;
            const summary = document.getElementById("simSummarySection");
            summary.classList.remove("d-none");
            document.getElementById("simScheduled").textContent = job.status === "completed" ? "1 / 1" : "0 / 1";
            document.getElementById("simAlgoMeta").textContent = `REAL VMWARE Job #${job.job_id} — ${job.algorithm_used} on ${job.vm_name || "Unassigned"}`;
            document.getElementById("simUtil").textContent = job.isolation_mode || "—";
            document.getElementById("simViolations").textContent = job.status === "completed" ? "0" : "1";
            document.getElementById("simMakespan").textContent = `Workload: ${job.workload_type}`;
            document.getElementById("simCost").textContent = `Exit: ${job.exit_code != null ? job.exit_code : "—"}`;
            document.getElementById("simRuntime").textContent = `Runtime: ${job.execution_time_ms != null ? job.execution_time_ms + " ms" : "—"}`;

            const dpPanel = document.getElementById("dpKnapsackPanel");
            if (dpPanel) dpPanel.classList.add("d-none");

            const tbody = document.getElementById("allocationResultsBody");
            if (tbody) {
                const detail = job.result ? JSON.stringify(job.result) : (job.error_message || job.logs || "No output");
                const statusClass = job.status === "completed" ? "status-completed" : "status-rejected";
                const fmtTime = iso => {
                    if (!iso) return "N/A";
                    const d = new Date(iso);
                    return Number.isNaN(d.getTime()) ? iso : d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
                };
                const startTxt = fmtTime(job.created_at);
                const finishTxt = job.completed_at
                    ? `${fmtTime(job.completed_at)}${job.execution_time_ms != null ? ` (${job.execution_time_ms} ms)` : ""}`
                    : (job.execution_time_ms != null ? `${job.execution_time_ms} ms` : "N/A");
                tbody.innerHTML = `
                    <tr>
                        <td class="fw-medium text-dark">Job #${job.job_id} (${job.workload_type})</td>
                        <td><span class="badge bg-primary">REAL VMWARE</span></td>
                        <td>${job.vm_name || "—"}</td>
                        <td>${startTxt}</td>
                        <td>${finishTxt}</td>
                        <td>None</td>
                        <td><span class="status-badge ${statusClass}">${job.status}</span></td>
                        <td class="small" colspan="2">${detail}</td>
                    </tr>
                `;
            }
            summary.scrollIntoView({ behavior: "smooth", block: "start" });
            return;
        }

        const runId = e.target.getAttribute("data-inspect");
        if (!runId) return;
        const res = await fetch(`/api/schedule/results/${runId}`);
        const payload = await res.json();
        if (!res.ok) {
            showAlert(payload.message || `Could not load Run #${runId}.`, "danger");
            return;
        }
        const run = payload.data;
        const summary = document.getElementById("simSummarySection");
        summary.classList.remove("d-none");
        document.getElementById("simScheduled").textContent = `${run.scheduled_tasks} / ${run.total_tasks}`;
        document.getElementById("simAlgoMeta").textContent = `Saved Run #${run.run_id} — ${run.algorithm_name} (${run.execution_model})`;
        document.getElementById("simUtil").textContent = `${run.cpu_utilization}% / ${run.ram_utilization}%`;
        document.getElementById("simViolations").textContent = String(run.deadline_violations);
        document.getElementById("simMakespan").textContent = `Makespan: ${run.makespan}`;
        document.getElementById("simCost").textContent = `$${Number(run.total_cost).toFixed(2)}`;
        document.getElementById("simRuntime").textContent = `Runtime: ${run.algorithm_runtime_ms} ms`;

        const dpPanel = document.getElementById("dpKnapsackPanel");
        if (dpPanel) dpPanel.classList.add("d-none");

        const rawResults = run.results || [];
        const tbody = document.getElementById("allocationResultsBody");
        if (!rawResults.length) {
            if (tbody) {
                tbody.innerHTML = `<tr><td colspan="9" class="text-center text-muted py-4">Run #${run.run_id} (${run.algorithm_name}) has summary metrics above, but no per-task allocation rows are stored${run.experiment_id ? " (benchmark experiments store aggregate metrics only)" : ""}.</td></tr>`;
            }
        } else {
            const decisions = rawResults.map(r => ({
                task_id: r.task_id,
                task_name: r.task_name,
                cpu_required: "—",
                ram_required: "—",
                allocated_vm_name: r.vm_name,
                start_time: r.start_time,
                finish_time: r.finish_time,
                deadline: "—",
                deadline_met: r.deadline_met,
                completion_status: r.completion_status,
                execution_cost: r.execution_cost,
            }));
            renderDecisions(decisions);
        }

        summary.scrollIntoView({ behavior: "smooth", block: "start" });
    });

    document.addEventListener("DOMContentLoaded", loadHistory);
})();
