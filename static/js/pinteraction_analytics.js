// static/js/interaction_charts.js
document.addEventListener("DOMContentLoaded", () => {
  const el = document.getElementById("interaction-data");
  if (!el) return;

  const data = JSON.parse(el.dataset.summary || "{}");
  const labels = Object.keys(data);
  if (labels.length === 0) return;

  const counts = labels.map(k => data[k].count || 0);
  const mccc = labels.map(k => data[k].mccc || 0);
  const fuel = labels.map(k => data[k].fuel || 0);
  const gas = labels.map(k => data[k].gas || 0);

  Chart.defaults.color = "#ffe0b2";
  Chart.defaults.font.family = "'Share Tech Mono', monospace";
  Chart.defaults.borderColor = "rgba(255, 152, 0, 0.25)";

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

  // === Interaction count chart ===
  new Chart(document.getElementById("interactionCountChart"), {
    type: "bar",
    data: {
      labels,
      datasets: [{
        label: "Count",
        data: counts,
        backgroundColor: "rgba(255,152,0,0.5)",
        borderColor: "#ff9800",
        borderWidth: 1.5,
      }],
    },
    options: {
      responsive: true,
      plugins: {
        legend: { labels: { color: "#ffcc80" } },
        tooltip: {
          backgroundColor: "rgba(30,10,0,0.9)",
          borderColor: "rgba(255,152,0,0.5)",
          borderWidth: 1,
          titleColor: "#ffcc80",
          bodyColor: "#fff3e0",
        },
      },
      scales: {
        x: { ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,152,0,0.1)" } },
        y: { beginAtZero: true, ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,152,0,0.1)" } },
      },
    },
    plugins: [glowShadow],
  });

  // === Resource flow chart ===
  new Chart(document.getElementById("interactionResourceChart"), {
    type: "line",
    data: {
      labels,
      datasets: [
        { label: "McCC", data: mccc, borderColor: "#00fff2ff", fill: false, tension: 0.3 },
        { label: "Fuel", data: fuel, borderColor: "#ffcc80", fill: false, tension: 0.3 },
        { label: "Gas", data: gas, borderColor: "#ff7043", fill: false, tension: 0.3 },
      ],
    },
    options: {
      responsive: true,
      plugins: {
        legend: { labels: { color: "#ffcc80" } },
        tooltip: {
          backgroundColor: "rgba(30,10,0,0.9)",
          borderColor: "rgba(255,152,0,0.5)",
          borderWidth: 1,
          titleColor: "#ffcc80",
          bodyColor: "#fff3e0",
        },
      },
      scales: {
        x: { ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,152,0,0.1)" } },
        y: { beginAtZero: true, ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,152,0,0.1)" } },
      },
    },
    plugins: [glowShadow],
  });
});
