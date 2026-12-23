/* NEXUS Cloud — Reusable Chart.js Visualization Helpers */

(function () {
    "use strict";

    function baseOptions(yMax) {
        return {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: "bottom",
                    labels: {
                        boxWidth: 12,
                        color: "#475569",
                        font: { size: 11 },
                    },
                },
            },
            scales: {
                x: {
                    grid: { display: false },
                    ticks: { color: "#475569", font: { size: 11 } },
                },
                y: {
                    beginAtZero: true,
                    suggestedMax: yMax || undefined,
                    grid: { color: "#e2e8f0" },
                    ticks: { color: "#475569", font: { size: 11 } },
                },
            },
        };
    }

    function renderBarChart(canvasId, labels, datasets, yMax) {
        const canvas = document.getElementById(canvasId);
        if (!canvas || typeof Chart === "undefined") {
            return null;
        }
        return new Chart(canvas.getContext("2d"), {
            type: "bar",
            data: { labels, datasets },
            options: baseOptions(yMax),
        });
    }

    function renderDoughnutChart(canvasId, labels, values, colors) {
        const canvas = document.getElementById(canvasId);
        if (!canvas || typeof Chart === "undefined") {
            return null;
        }
        return new Chart(canvas.getContext("2d"), {
            type: "doughnut",
            data: {
                labels,
                datasets: [
                    {
                        data: values,
                        backgroundColor: colors,
                        borderWidth: 2,
                        borderColor: "#ffffff",
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: "bottom",
                        labels: { boxWidth: 12, color: "#475569", font: { size: 11 } },
                    },
                },
            },
        });
    }

    window.NexusCharts = {
        renderBarChart,
        renderDoughnutChart,
    };
})();
