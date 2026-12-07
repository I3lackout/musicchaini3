// static/js/ad_analytics.js
document.addEventListener("DOMContentLoaded", () => {
  // === ⚙️ CSRF token setup for future AJAX (safe for Flask) ===
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute("content");

  // === 📊 Retrieve chart data safely from data-* attributes ===
  const analyticsEl = document.getElementById("analytics-data");
  if (!analyticsEl) {
    console.warn("No analytics data element found.");
    return;
  }

  const creatorProgression = JSON.parse(analyticsEl.dataset.creator || "{}");
  const viewerProgression = JSON.parse(analyticsEl.dataset.viewer || "{}");

  // === ⚡ Chart.js global defaults ===
  Chart.defaults.color = "#ffe0b2";
  Chart.defaults.borderColor = "rgba(255, 152, 0, 0.25)";
  Chart.defaults.font.family = "'Share Tech Mono', monospace";

  // === 🔥 Glow plugin for neon shadow ===
  const glowShadow = {
    id: "glowShadow",
    beforeDraw: (chart) => {
      const ctx = chart.ctx;
      ctx.save();
      ctx.shadowColor = "rgba(255, 152, 0, 0.6)";
      ctx.shadowBlur = 12;
      ctx.shadowOffsetX = 0;
      ctx.shadowOffsetY = 0;
      ctx.lineJoin = "round";
    },
    afterDraw: (chart) => chart.ctx.restore(),
  };

  // === 🎨 Dual-axis Chart Builder ===
  function buildDualChart(ctx, label1, data1, label2, data2, labels) {
    new Chart(ctx, {
      type: "line",
      data: {
        labels: labels,
        datasets: [
          {
            label: label1,
            data: data1,
            borderColor: "#ff9800",
            backgroundColor: "rgba(255,152,0,0.2)",
            borderWidth: 2,
            tension: 0.3,
            yAxisID: "y",
          },
          {
            label: label2,
            data: data2,
            borderColor: "#ffcc80",
            backgroundColor: "rgba(255,204,128,0.15)",
            borderDash: [5, 5],
            borderWidth: 2,
            tension: 0.3,
            yAxisID: "y2",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: {
            beginAtZero: true,
            title: { display: true, text: label1, color: "#ffcc80" },
            grid: { color: "rgba(255,152,0,0.15)" },
            ticks: { color: "#ffcc80" },
          },
          y2: {
            beginAtZero: true,
            position: "right",
            grid: { drawOnChartArea: false },
            title: { display: true, text: label2, color: "#ffb74d" },
            ticks: { color: "#ffb74d" },
          },
          x: {
            ticks: { color: "#ffe0b2" },
            grid: { color: "rgba(255,152,0,0.1)" },
          },
        },
        plugins: {
          legend: { position: "bottom", labels: { color: "#ffb74d" } },
          tooltip: {
            backgroundColor: "rgba(30, 10, 0, 0.9)",
            titleColor: "#ffcc80",
            bodyColor: "#fff3e0",
            borderColor: "rgba(255,152,0,0.5)",
            borderWidth: 1,
            boxPadding: 6,
            cornerRadius: 10,
          },
        },
      },
      plugins: [glowShadow],
    });
  }

  // === 🚀 Creator Charts (AIAs Spent + Views) ===
  Object.keys(creatorProgression).forEach((cid) => {
    const p = creatorProgression[cid];
    const ctx = document.getElementById(`creatorChart-${cid}`);
    if (!ctx) return;
    buildDualChart(ctx, "AIAs Spent", p.aia_spent, "Views", p.views, p.labels);
    ctx.parentElement.style.height = "280px";
  });

  // === 👀 Viewer Charts (AIAs Given to Me + Views) ===
  Object.keys(viewerProgression).forEach((cid) => {
    const p = viewerProgression[cid];
    const ctx = document.getElementById(`viewerChart-${cid}`);
    if (!ctx) return;
    buildDualChart(ctx, "AIAs Given to Me", p.aia_given_to_me, "Views", p.views, p.labels);
    ctx.parentElement.style.height = "280px";
  });

  // === 🧱 Optional: AJAX refresh hook (future use) ===
  window.refreshAdCharts = (creatorData, viewerData) => {
    console.info("Live refresh not yet implemented.");
    // Future: destroy and rebuild charts dynamically
  };
});
