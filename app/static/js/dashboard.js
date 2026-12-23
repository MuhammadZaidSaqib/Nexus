/* NEXUS Cloud — Dashboard Live Metrics & Chart.js Controller */

(function () {
    "use strict";

    const refreshBtn = document.getElementById("refreshStatsBtn");
    const chartInstances = {};

    function setText(id, value) {
        const el = document.getElementById(id);
        if (el) el.textContent = value;
    }

    function toggleEmpty(emptyId, isEmpty) {
        const el = document.getElementById(emptyId);
        if (!el) return;
        if (isEmpty) {
            el.classList.remove("d-none");
        } else {
            el.classList.add("d-none");
        }
    }

    function destroyChart(key) {
        if (chartInstances[key]) {
            chartInstances[key].destroy();
            chartInstances[key] = null;
        }
    }

    function renderDashboardCharts(stats) {
        const runs = (stats.recent_runs || []).slice().reverse();
        const hasRuns = runs.length > 0;

        toggleEmpty("cpuChartEmpty", !hasRuns);
        toggleEmpty("ramChartEmpty", !hasRuns);
        destroyChart("cpu");
        destroyChart("ram");

        if (hasRuns) {
            const runLabels = runs.map(r => `#${r.run_id} ${r.algorithm_name}`);
            chartInstances.cpu = window.NexusCharts.renderBarChart(
                "cpuUtilizationChart",
                runLabels,
                [{ label: "CPU %", data: runs.map(r => r.cpu_utilization), backgroundColor: "#2563eb" }],
                100
            );
            chartInstances.ram = window.NexusCharts.renderBarChart(
                "ramUtilizationChart",
                runLabels,
                [{ label: "RAM %", data: runs.map(r => r.ram_utilization), backgroundColor: "#4f46e5" }],
                100
            );
        }

        const hasTasks = stats.total_tasks > 0;
        toggleEmpty("taskStatusEmpty", !hasTasks);
        destroyChart("status");
        if (hasTasks) {
            chartInstances.status = window.NexusCharts.renderDoughnutChart(
                "taskStatusChart",
                ["Pending", "Scheduled", "Running", "Completed", "Rejected"],
                [
                    stats.pending_tasks,
                    stats.scheduled_tasks,
                    stats.running_tasks,
                    stats.completed_tasks,
                    stats.rejected_tasks,
                ],
                ["#f59e0b", "#3b82f6", "#6366f1", "#10b981", "#ef4444"]
            );
        }

        const cmp = stats.algorithm_comparison || [];
        const hasCmp = cmp.length > 0;
        toggleEmpty("algoPerfEmpty", !hasCmp);
        toggleEmpty("execTimeEmpty", !hasCmp);
        destroyChart("algoPerf");
        destroyChart("execTime");

        if (hasCmp) {
            const algoLabels = cmp.map(a => a.algorithm_name);
            chartInstances.algoPerf = window.NexusCharts.renderBarChart(
                "algoPerfChart",
                algoLabels,
                [
                    { label: "Avg CPU %", data: cmp.map(a => a.avg_cpu_utilization), backgroundColor: "#2563eb" },
                    { label: "Avg RAM %", data: cmp.map(a => a.avg_ram_utilization), backgroundColor: "#4f46e5" },
                ],
                100
            );
            chartInstances.execTime = window.NexusCharts.renderBarChart(
                "execTimeChart",
                algoLabels,
                [
                    { label: "Avg Runtime (ms)", data: cmp.map(a => a.avg_runtime_ms), backgroundColor: "#0ea5e9" },
                ]
            );
        }
    }

    function renderRecentRunsTable(runs) {
        const tbody = document.getElementById("recentRunsBody");
        if (!tbody) return;
        if (!runs || !runs.length) {
            tbody.innerHTML = `<tr><td colspan="11" class="text-center text-muted py-4">No simulation runs recorded yet. Visit the Scheduler or Benchmarks page to execute a run.</td></tr>`;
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
                <td>${Number(r.cpu_utilization).toFixed(1)}%</td>
                <td>${Number(r.ram_utilization).toFixed(1)}%</td>
                <td>${Number(r.makespan).toFixed(2)}</td>
                <td>$${Number(r.total_cost).toFixed(2)}</td>
                <td>${r.algorithm_runtime_ms}</td>
            </tr>
        `).join("");
    }

    async function refreshStats() {
        if (refreshBtn) {
            refreshBtn.disabled = true;
            refreshBtn.textContent = "Refreshing...";
        }
        try {
            const response = await fetch("/api/dashboard/stats");
            if (!response.ok) return;
            const payload = await response.json();
            const stats = payload.data;

            setText("metric-total-tasks", String(stats.total_tasks));
            setText("metric-completed-tasks", String(stats.completed_tasks));
            setText("metric-pending-tasks", String(stats.pending_tasks));

            const vmEl = document.getElementById("metric-available-vms");
            if (vmEl) {
                vmEl.innerHTML = `${stats.available_vms} <span class="kpi-unit">/ ${stats.total_vms}</span>`;
            }

            setText("metric-cpu-utilization", `${Number(stats.cpu_utilization).toFixed(1)}%`);
            setText("metric-cpu-capacity", `${stats.total_cpu_capacity} total cores`);
            setText("metric-ram-utilization", `${Number(stats.ram_utilization).toFixed(1)}%`);
            setText("metric-ram-capacity", `${stats.total_ram_capacity} GB total RAM`);
            setText("metric-deadline-violations", String(stats.deadline_violations));
            setText("metric-total-cost", `$${Number(stats.total_simulated_cost).toFixed(2)}`);

            renderDashboardCharts(stats);
            renderRecentRunsTable(stats.recent_runs);
        } finally {
            if (refreshBtn) {
                refreshBtn.disabled = false;
                refreshBtn.textContent = "Refresh Metrics";
            }
        }
    }

    if (refreshBtn) {
        refreshBtn.addEventListener("click", refreshStats);
    }
    document.addEventListener("DOMContentLoaded", refreshStats);
})();
