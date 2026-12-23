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

    async function loadHistory() {
        const res = await fetch("/api/schedule/results");
        const payload = await res.json();
        const runs = payload.data || [];
        const tbody = document.getElementById("runHistoryBody");
        if (!runs.length) {
            tbody.innerHTML = `<tr><td colspan="11" class="text-center text-muted py-4">No simulation runs recorded yet.</td></tr>`;
            return;
        }
        tbody.innerHTML = runs.map(r => `
            <tr>
                <td>#${r.run_id}</td>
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
        `).join("");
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
        const runId = e.target.getAttribute("data-inspect");
        if (!runId) return;
        const res = await fetch(`/api/schedule/results/${runId}`);
        const payload = await res.json();
        if (!res.ok) return;
        const decisions = (payload.data.results || []).map(r => ({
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
    });

    document.addEventListener("DOMContentLoaded", loadHistory);
})();
