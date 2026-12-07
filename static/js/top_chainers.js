let topChainerStartupAttempts = 0;
const initializeTopChainerCharts = () => {
  const el = document.getElementById("chainer-data");
  if (!el || typeof Chart === "undefined") {
    if (topChainerStartupAttempts++ < 50) {
      window.setTimeout(initializeTopChainerCharts, 100);
    } else {
      console.warn("[Top Chainers] Chart.js or chainer data did not become available.");
    }
    return;
  }

  const destroyChart = (target) => {
    try {
      const existing = Chart.getChart(target);
      if (existing) existing.destroy();
    } catch (_e) {}
  };

  const data = JSON.parse(el.dataset.summary || "[]");
  if (!data.length) return;

  const usernames = data.map(u => u.username);
  const fuel = data.map(u => Number(u.fuel) || 0);
  const gas = data.map(u => Number(u.gas) || 0);
  const mccc = data.map(u => Number(u.mccc) || 0);
  const itc = data.map(u => Number(u.itc) || 0);
  const tracks = data.map(u => Number(u.tracks) || 0);
  const listen = data.map(u => Number(u.listen_time) || 0);
  const received = data.map(u => Number(u.received_time) || 0);
  const interactions = data.map(u => Number(u.interactions) || 0);

  Chart.defaults.color = "#ffcc80";
  Chart.defaults.borderColor = "rgba(255,140,0,0.25)";
  Chart.defaults.font.family = "'Share Tech Mono', monospace";

  const glowShadow = {
    id: "glowShadow",
    beforeDraw: c => {
      const x = c.ctx;
      x.save();
      x.shadowColor = "rgba(255,140,0,0.6)";
      x.shadowBlur = 15;
      x.shadowOffsetX = 0;
      x.shadowOffsetY = 0;
    },
    afterDraw: c => c.ctx.restore(),
  };

  // === Resource Overview Chart ===
  const resEl = document.getElementById("topChainerResources");
  if (resEl) {
    destroyChart(resEl);
    const resCtx = resEl.getContext("2d");
    const gradientFuel = resCtx.createLinearGradient(0, 0, 0, 400);
    gradientFuel.addColorStop(0, "rgba(255, 193, 7, 0.8)");
    gradientFuel.addColorStop(1, "rgba(255, 87, 34, 0.6)");
    const gradientGas = resCtx.createLinearGradient(0, 0, 0, 400);
    gradientGas.addColorStop(0, "rgba(255, 87, 34, 0.8)");
    gradientGas.addColorStop(1, "rgba(255, 193, 7, 0.6)");
    const gradientMccc = resCtx.createLinearGradient(0, 0, 0, 400);
    gradientMccc.addColorStop(0, "rgba(0, 255, 200, 0.9)");
    gradientMccc.addColorStop(1, "rgba(0, 150, 255, 0.6)");
    const gradientItc = resCtx.createLinearGradient(0, 0, 0, 400);
    gradientItc.addColorStop(0, "rgba(255, 215, 0, 0.9)");
    gradientItc.addColorStop(1, "rgba(255, 165, 0, 0.6)");

    new Chart(resCtx, {
      type: "bar",
      data: {
        labels: usernames,
        datasets: [
          { label: "FUEL", data: fuel, backgroundColor: gradientFuel },
          { label: "GAS", data: gas, backgroundColor: gradientGas },
          { label: "McCC", data: mccc, backgroundColor: gradientMccc },
          { label: "iTC", data: itc, backgroundColor: gradientItc },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: "#ffcc80" } } },
        scales: {
          x: { ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,140,0,0.1)" } },
          y: { beginAtZero: true, ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,140,0,0.1)" } },
        },
      },
      plugins: [glowShadow],
    });
  }

  // === Activity Overview Chart ===
  const actEl = document.getElementById("topChainerActivity");
  if (actEl) {
    destroyChart(actEl);
    const actCtx = actEl.getContext("2d");
    new Chart(actCtx, {
      type: "line",
      data: {
        labels: usernames,
        datasets: [
          { label: "Tracks", data: tracks, borderColor: "#ff9800", fill: false, tension: 0.3 },
          { label: "Listen Time", data: listen, borderColor: "#ffb74d", fill: false, tension: 0.3 },
          { label: "Received Time", data: received, borderColor: "#ffa726", fill: false, tension: 0.3 },
          { label: "Interactions", data: interactions, borderColor: "#00fff2", fill: false, tension: 0.3 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: "#ffcc80" } } },
        scales: {
          x: { ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,140,0,0.1)" } },
          y: { beginAtZero: true, ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,140,0,0.1)" } },
        },
        animation: {
          duration: 1200,
          easing: "easeOutQuart",
        },
      },
      plugins: [glowShadow],
    });
  }
};

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initializeTopChainerCharts, { once: true });
} else {
  initializeTopChainerCharts();
}
