/* NEXUS Cloud — Chart.js helpers using the Gallery Vermilion visual system. */

(function () {
    "use strict";

    const palette = {
        vermilion: "#E63922",
        ultramarine: "#1B49C8",
        ochre: "#C88A04",
        ink: "#242321",
        muted: "#77736d",
        grid: "rgba(44, 39, 32, 0.10)",
        green: "#3B725B",
        paper: "#FAF9F6",
    };

    const paletteList = [palette.vermilion, palette.ultramarine, palette.ochre];

    function interactionOptions() {
        return {
            interaction: { mode: "nearest", intersect: false },
            onHover(event, activeElements) {
                if (event && event.native && event.native.target) {
                    event.native.target.style.cursor = activeElements.length ? "crosshair" : "default";
                }
            },
            transitions: {
                active: {
                    animation: { duration: 240, easing: "easeOutCubic" },
                },
            },
            animations: {
                colors: { duration: 420 },
                numbers: { duration: 680, easing: "easeOutQuart" },
            },
            plugins: {
                legend: {
                    position: "bottom",
                    labels: {
                        color: palette.muted,
                        usePointStyle: true,
                        pointStyle: "circle",
                        boxWidth: 7,
                        boxHeight: 7,
                        padding: 18,
                        font: { family: "Inter, sans-serif", size: 11, weight: "500" },
                    },
                },
                tooltip: {
                    backgroundColor: "rgba(36, 35, 33, 0.94)",
                    titleColor: "#ffffff",
                    bodyColor: "#f7f5f0",
                    borderColor: "rgba(255,255,255,0.12)",
                    borderWidth: 1,
                    padding: 11,
                    cornerRadius: 9,
                    displayColors: true,
                    boxPadding: 4,
                    titleFont: { weight: "600" },
                    bodyFont: { size: 11 },
                },
            },
        };
    }

    function baseOptions(yMax) {
        const common = interactionOptions();
        return {
            ...common,
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                ...common.plugins,
                legend: { ...common.plugins.legend },
            },
            scales: {
                x: {
                    grid: { display: false },
                    border: { display: false },
                    ticks: { color: palette.muted, font: { size: 10 } },
                },
                y: {
                    beginAtZero: true,
                    suggestedMax: yMax || undefined,
                    grid: { color: palette.grid, drawTicks: false },
                    border: { display: false, dash: [3, 5] },
                    ticks: { color: palette.muted, padding: 9, font: { size: 10 } },
                },
            },
        };
    }

    function renderBarChart(canvasId, labels, datasets, yMax) {
        const canvas = document.getElementById(canvasId);
        if (!canvas || typeof Chart === "undefined") return null;

        const styledDatasets = datasets.map((dataset, index) => ({
            ...dataset,
            backgroundColor: dataset.backgroundColor || paletteList[index % paletteList.length],
            borderRadius: 6,
            borderSkipped: false,
            maxBarThickness: 34,
            hoverBackgroundColor: dataset.hoverBackgroundColor || paletteList[index % paletteList.length],
        }));

        return new Chart(canvas.getContext("2d"), {
            type: "bar",
            data: { labels, datasets: styledDatasets },
            options: {
                ...baseOptions(yMax),
                datasets: { bar: { categoryPercentage: 0.68, barPercentage: 0.78 } },
            },
        });
    }

    function renderDoughnutChart(canvasId, labels, values, colors) {
        const canvas = document.getElementById(canvasId);
        if (!canvas || typeof Chart === "undefined") return null;

        const chartColors = colors || [palette.ochre, palette.ultramarine, "#6D66A8", palette.green, palette.vermilion];
        return new Chart(canvas.getContext("2d"), {
            type: "doughnut",
            data: {
                labels,
                datasets: [{
                    data: values,
                    backgroundColor: chartColors,
                    hoverBackgroundColor: chartColors,
                    borderWidth: 4,
                    borderColor: "#ffffff",
                    hoverOffset: 7,
                }],
            },
            options: {
                ...interactionOptions(),
                responsive: true,
                maintainAspectRatio: false,
                cutout: "68%",
                plugins: {
                    ...interactionOptions().plugins,
                    legend: {
                        ...interactionOptions().plugins.legend,
                        position: "bottom",
                    },
                },
            },
        });
    }

    function renderRadarChart(canvasId, labels, datasets) {
        const canvas = document.getElementById(canvasId);
        if (!canvas || typeof Chart === "undefined") return null;

        const styledDatasets = datasets.map((dataset, index) => {
            const color = dataset.borderColor || paletteList[index % paletteList.length];
            return {
                ...dataset,
                borderColor: color,
                backgroundColor: dataset.backgroundColor || `${color}22`,
                pointBackgroundColor: color,
                pointBorderColor: "#ffffff",
                pointBorderWidth: 2,
                pointRadius: 3,
                pointHoverRadius: 7,
                pointHoverBorderWidth: 2,
                borderWidth: 2,
                fill: true,
                tension: 0.18,
            };
        });

        const common = interactionOptions();
        return new Chart(canvas.getContext("2d"), {
            type: "radar",
            data: { labels, datasets: styledDatasets },
            options: {
                ...common,
                responsive: true,
                maintainAspectRatio: false,
                elements: { line: { borderJoinStyle: "round" } },
                scales: {
                    r: {
                        min: 0,
                        max: 100,
                        beginAtZero: true,
                        angleLines: { color: palette.grid },
                        grid: { color: palette.grid, circular: false },
                        pointLabels: {
                            color: palette.muted,
                            padding: 9,
                            font: { family: "Inter, sans-serif", size: 10, weight: "500" },
                        },
                        ticks: {
                            stepSize: 20,
                            color: "#99948c",
                            backdropColor: "transparent",
                            showLabelBackdrop: false,
                            font: { size: 9 },
                        },
                    },
                },
                plugins: {
                    ...common.plugins,
                    legend: {
                        ...common.plugins.legend,
                        position: "top",
                        align: "center",
                        labels: { ...common.plugins.legend.labels, padding: 15 },
                    },
                    tooltip: {
                        ...common.plugins.tooltip,
                        callbacks: {
                            label(context) {
                                return `${context.dataset.label}: ${Number(context.raw).toFixed(0)}/100`;
                            },
                        },
                    },
                },
            },
        });
    }

    function renderResourceLineChart(canvasId, labels, cpuValues, ramValues) {
        const canvas = document.getElementById(canvasId);
        if (!canvas || typeof Chart === "undefined") return null;

        const ctx = canvas.getContext("2d");
        const gradient = ctx.createLinearGradient(0, 0, 0, 300);
        gradient.addColorStop(0, "rgba(230, 57, 34, 0.20)");
        gradient.addColorStop(1, "rgba(230, 57, 34, 0.015)");
        const common = interactionOptions();

        return new Chart(ctx, {
            type: "line",
            data: {
                labels,
                datasets: [
                    {
                        label: "CPU",
                        data: cpuValues,
                        borderColor: palette.vermilion,
                        backgroundColor: gradient,
                        fill: true,
                        tension: 0.34,
                        borderWidth: 2.5,
                        pointRadius: 0,
                        pointHoverRadius: 6,
                        pointHoverBackgroundColor: palette.vermilion,
                        pointHoverBorderColor: "#ffffff",
                        pointHoverBorderWidth: 2,
                    },
                    {
                        label: "RAM",
                        data: ramValues,
                        borderColor: palette.ultramarine,
                        backgroundColor: "transparent",
                        fill: false,
                        tension: 0.34,
                        borderWidth: 2,
                        borderDash: [5, 5],
                        pointRadius: 0,
                        pointHoverRadius: 6,
                        pointHoverBackgroundColor: palette.ultramarine,
                        pointHoverBorderColor: "#ffffff",
                        pointHoverBorderWidth: 2,
                    },
                ],
            },
            options: {
                ...common,
                responsive: true,
                maintainAspectRatio: false,
                layout: { padding: { top: 8, right: 4, bottom: 0, left: 0 } },
                scales: {
                    x: {
                        grid: { display: false },
                        border: { display: false },
                        ticks: { color: palette.muted, maxRotation: 0, autoSkip: true, maxTicksLimit: 7, font: { size: 10 } },
                    },
                    y: {
                        min: 0,
                        max: 100,
                        grid: { color: palette.grid, drawTicks: false },
                        border: { display: false, dash: [3, 5] },
                        ticks: {
                            color: palette.muted,
                            stepSize: 25,
                            padding: 9,
                            font: { size: 10 },
                            callback: value => `${value}%`,
                        },
                    },
                },
                plugins: {
                    ...common.plugins,
                    legend: { display: false },
                    tooltip: {
                        ...common.plugins.tooltip,
                        mode: "index",
                        intersect: false,
                        callbacks: {
                            label(context) { return `${context.dataset.label}: ${Number(context.raw).toFixed(1)}%`; },
                        },
                    },
                },
            },
        });
    }

    window.NexusCharts = {
        renderBarChart,
        renderDoughnutChart,
        renderRadarChart,
        renderResourceLineChart,
    };
})();
