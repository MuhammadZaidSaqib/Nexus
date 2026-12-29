/* NEXUS Cloud — Dashboard metrics and animated Chart.js visualizations. */

(function () {
    "use strict";

    const refreshBtn = document.getElementById("refreshStatsBtn");
    const chartInstances = {};
    const COLORS = {
        vermilion: "#E63922",
        ultramarine: "#1B49C8",
        ochre: "#C88A04",
        green: "#3B725B",
    };

    function setText(id, value) {
        const el = document.getElementById(id);
        if (el) el.textContent = value;
    }

    function toggleEmpty(emptyId, isEmpty) {
        const el = document.getElementById(emptyId);
        if (!el) return;
        el.classList.toggle("d-none", !isEmpty);
    }

    function destroyChart(key) {
        if (chartInstances[key]) {
            chartInstances[key].destroy();
            chartInstances[key] = null;
        }
    }

    function average(rows, key) {
        if (!rows.length) return 0;
        return rows.reduce((sum, row) => sum + Number(row[key] || 0), 0) / rows.length;
    }

    function familyForAlgorithm(name) {
        const normalized = String(name || "").toLowerCase();
        if (/edf|sjf|priority|greedy/.test(normalized)) return "Greedy";
        if (/dynamic|\bdp\b|knapsack/.test(normalized)) return "Dynamic Programming";
        if (/graph|dag|critical/.test(normalized)) return "Graph-based";
        return String(name || "Other").replace(/[_-]+/g, " ");
    }

    function aggregateAlgorithmFamilies(comparisons) {
        const grouped = new Map();
        comparisons.forEach((item) => {
            const family = familyForAlgorithm(item.algorithm_name);
            if (!grouped.has(family)) grouped.set(family, []);
            grouped.get(family).push(item);
        });

        const orderedFamilies = ["Greedy", "Dynamic Programming", "Graph-based"];
        return Array.from(grouped.entries())
            .map(([family, rows]) => ({
                family,
                avg_cpu_utilization: average(rows, "avg_cpu_utilization"),
                avg_ram_utilization: average(rows, "avg_ram_utilization"),
                avg_runtime_ms: average(rows, "avg_runtime_ms"),
                avg_cost: average(rows, "avg_cost"),
                avg_violations: average(rows, "avg_violations"),
            }))
            .sort((a, b) => {
                const aIndex = orderedFamilies.indexOf(a.family);
                const bIndex = orderedFamilies.indexOf(b.family);
                if (aIndex === -1 && bIndex === -1) return a.family.localeCompare(b.family);
                if (aIndex === -1) return 1;
                if (bIndex === -1) return -1;
                return aIndex - bIndex;
            });
    }

    function higherIsBetter(values) {
        const max = Math.max(...values.map(value => Number(value) || 0), 0);
        if (max === 0) return values.map(() => 0);
        return values.map(value => Math.max(0, Math.min(100, (Number(value || 0) / max) * 100)));
    }

    function lowerIsBetter(values) {
        const safeValues = values.map(value => Math.max(0, Number(value) || 0));
        const best = Math.min(...safeValues);
        const worst = Math.max(...safeValues);
        if (worst === best) return safeValues.map(() => 100);
        if (best === 0) return safeValues.map(value => ((worst - value) / worst) * 100);
        return safeValues.map(value => Math.max(0, Math.min(100, (best / value) * 100)));
    }

    function buildRadarDatasets(comparisons) {
        const families = aggregateAlgorithmFamilies(comparisons);
        if (!families.length) return [];

        const cpuScores = higherIsBetter(families.map(item => item.avg_cpu_utilization));
        const ramScores = higherIsBetter(families.map(item => item.avg_ram_utilization));
        const speedScores = lowerIsBetter(families.map(item => item.avg_runtime_ms));
        const costScores = lowerIsBetter(families.map(item => item.avg_cost));
        const deadlineScores = lowerIsBetter(families.map(item => item.avg_violations));
        const familyColors = {
            "Greedy": COLORS.vermilion,
            "Dynamic Programming": COLORS.ultramarine,
            "Graph-based": COLORS.ochre,
        };

        return families.map((family, index) => ({
            label: family.family,
            data: [cpuScores[index], ramScores[index], speedScores[index], costScores[index], deadlineScores[index]],
            borderColor: familyColors[family.family] || [COLORS.vermilion, COLORS.ultramarine, COLORS.ochre][index % 3],
        }));
    }

    function formatRunLabel(run, index) {
        if (!run.created_at) return `Run ${run.run_id || index + 1}`;
        const date = new Date(run.created_at);
        if (Number.isNaN(date.getTime())) return `Run ${run.run_id || index + 1}`;
        return new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric" }).format(date);
    }

    function renderDashboardCharts(stats) {
        const runs = (stats.recent_runs || []).slice().reverse();
        const hasRuns = runs.length > 0;

        toggleEmpty("resourceChartEmpty", !hasRuns);
        destroyChart("resource");
        if (hasRuns) {
            const runLabels = runs.map(formatRunLabel);
            chartInstances.resource = window.NexusCharts.renderResourceLineChart(
                "resourceUtilizationChart",
                runLabels,
                runs.map(run => Number(run.cpu_utilization || 0)),
                runs.map(run => Number(run.ram_utilization || 0))
            );
        }

        const comparisons = stats.algorithm_comparison || [];
        const radarDatasets = buildRadarDatasets(comparisons);
        toggleEmpty("algoPerfEmpty", radarDatasets.length === 0);
        destroyChart("algoPerf");
        if (radarDatasets.length) {
            chartInstances.algoPerf = window.NexusCharts.renderRadarChart(
                "algoPerfChart",
                ["CPU efficiency", "RAM efficiency", "Execution speed", "Cost efficiency", "Deadline success"],
                radarDatasets
            );
        }

        const hasTasks = Number(stats.total_tasks || 0) > 0;
        toggleEmpty("taskStatusEmpty", !hasTasks);
        destroyChart("status");
        if (hasTasks) {
            chartInstances.status = window.NexusCharts.renderDoughnutChart(
                "taskStatusChart",
                ["Pending", "Scheduled", "Running", "Completed", "Rejected"],
                [stats.pending_tasks, stats.scheduled_tasks, stats.running_tasks, stats.completed_tasks, stats.rejected_tasks],
                [COLORS.ochre, COLORS.ultramarine, "#7770A8", COLORS.green, COLORS.vermilion]
            );
        }

        const hasComparison = comparisons.length > 0;
        toggleEmpty("execTimeEmpty", !hasComparison);
        destroyChart("execTime");
        if (hasComparison) {
            const families = aggregateAlgorithmFamilies(comparisons);
            chartInstances.execTime = window.NexusCharts.renderBarChart(
                "execTimeChart",
                families.map(item => item.family),
                [{
                    label: "Average runtime (ms)",
                    data: families.map(item => item.avg_runtime_ms),
                    backgroundColor: COLORS.ochre,
                }]
            );
        }
    }

    async function renderRecentRunsTable(runs) {
        const tbody = document.getElementById("recentRunsBody");
        if (!tbody) return;

        let jobs = [];
        const vmById = {};
        try {
            const [jobsRes, vmwRes] = await Promise.all([
                fetch("/api/vmware/jobs"),
                fetch("/api/vmware/vms"),
            ]);
            if (jobsRes.ok) {
                jobs = ((await jobsRes.json()).data) || [];
            }
            if (vmwRes.ok) {
                const vmwVms = ((await vmwRes.json()).data) || [];
                vmwVms.forEach(v => { vmById[v.vm_id] = v; });
            }
        } catch (_err) {
            jobs = [];
        }

        const merged = [
            ...(runs || []).map(run => ({ kind: "simulated", ts: run.created_at || "", item: run })),
            ...jobs.map(job => ({ kind: "vmware", ts: job.created_at || "", item: job })),
        ].sort((a, b) => (b.ts > a.ts ? 1 : b.ts < a.ts ? -1 : 0));

        if (!merged.length) {
            tbody.innerHTML = '<tr><td colspan="12" class="text-center text-muted py-4">No simulation runs or VMware jobs recorded yet.</td></tr>';
            return;
        }
        tbody.innerHTML = merged.slice(0, 12).map(entry => {
            if (entry.kind === "simulated") {
                const run = entry.item;
                return `
                    <tr>
                        <td>Run #${run.run_id}</td>
                        <td><span class="badge bg-secondary">SIMULATED</span></td>
                        <td class="fw-semibold text-dark">${run.algorithm_name}</td>
                        <td><code>${run.execution_model}</code></td>
                        <td>${run.scheduled_tasks} / ${run.total_tasks}</td>
                        <td>${run.rejected_tasks}</td>
                        <td>${run.deadline_violations}</td>
                        <td>${Number(run.cpu_utilization).toFixed(1)}%</td>
                        <td>${Number(run.ram_utilization).toFixed(1)}%</td>
                        <td>${Number(run.makespan).toFixed(2)}</td>
                        <td>$${Number(run.total_cost).toFixed(2)}</td>
                        <td>${run.algorithm_runtime_ms}</td>
                    </tr>
                `;
            }
            const job = entry.item;
            const statusClass = job.status === "completed" ? "status-completed" : "status-rejected";
            const vmObj = vmById[job.vm_id];
            const vmMetrics = (vmObj && vmObj.metrics) ? vmObj.metrics : {};
            const cpuTxt = vmMetrics.guest_cpu_utilization_pct != null ? `${Number(vmMetrics.guest_cpu_utilization_pct).toFixed(1)}%` : "N/A";
            const ramTxt = vmMetrics.guest_ram_used_pct != null ? `${Number(vmMetrics.guest_ram_used_pct).toFixed(1)}%` : "N/A";
            const schedTxt = job.status === "completed" ? "1 / 1" : "0 / 1";
            const rejectedCount = job.status === "completed" ? 0 : 1;
            const violationCount = job.status === "completed" ? 0 : 1;
            const makespanTxt = job.execution_time_ms != null ? `${Number(job.execution_time_ms).toFixed(1)} ms` : "N/A";
            return `
                <tr>
                    <td>Job #${job.job_id}</td>
                    <td><span class="badge bg-primary">REAL VMWARE</span></td>
                    <td class="fw-semibold text-dark">${job.algorithm_used}</td>
                    <td><code>${job.workload_type}</code> <span class="small text-muted">${job.vm_name || ""}</span></td>
                    <td>${schedTxt} <span class="status-badge ${statusClass} ms-1">${job.status}</span></td>
                    <td>${rejectedCount}</td>
                    <td>${violationCount}</td>
                    <td>${cpuTxt}</td>
                    <td>${ramTxt}</td>
                    <td>${makespanTxt}</td>
                    <td>Local</td>
                    <td>${job.execution_time_ms != null ? job.execution_time_ms : "N/A"}</td>
                </tr>
            `;
        }).join("");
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
            const stats = payload.data || {};

            setText("metric-completed-tasks", String(stats.completed_tasks ?? 0));
            setText("metric-pending-tasks", String(stats.pending_tasks ?? 0));
            setText("metric-ram-utilization", `${Number(stats.ram_utilization || 0).toFixed(1)}%`);
            setText("metric-cpu-utilization", Number(stats.cpu_utilization || 0).toFixed(1));
            setText("metric-ram-current", Number(stats.ram_utilization || 0).toFixed(1));
            setText("metric-deadline-violations", String(stats.deadline_violations ?? 0));
            setText("metric-total-runs", String(stats.total_runs ?? 0));

            renderDashboardCharts(stats);
            renderRecentRunsTable(stats.recent_runs || []);
        } catch (error) {
            console.error("Unable to refresh dashboard metrics:", error);
        } finally {
            if (refreshBtn) {
                refreshBtn.disabled = false;
                refreshBtn.textContent = "Refresh";
            }
        }
    }

    if (refreshBtn) refreshBtn.addEventListener("click", refreshStats);
    document.addEventListener("DOMContentLoaded", refreshStats);
})();
