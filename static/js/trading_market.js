let tradingChartStartupAttempts = 0;
const initializeTradingCharts = () => {
  const el = document.getElementById("trade-data");
  if (!el || typeof Chart === "undefined") {
    if (tradingChartStartupAttempts++ < 50) {
      window.setTimeout(initializeTradingCharts, 100);
    } else {
      console.error("[Trading Market] Chart.js or trade data did not become available.");
    }
    return;
  }

  const destroyChart = (target) => {
    try {
      const existing = Chart.getChart(target);
      if (existing) existing.destroy();
    } catch (_e) {}
  };

  const labels = JSON.parse(el.dataset.labels || "[]");
  const resourceKeys = [
    "mccc",
    "fuel",
    "gas",
    "pinteraction",
    "tinteraction",
  ];
  const gaveVolume = JSON.parse(el.dataset.gaveVolume || "{}");
  const receivedVolume = JSON.parse(el.dataset.receivedVolume || "{}");
  const gaveCount = JSON.parse(el.dataset.gaveCount || "{}");
  const receivedCount = JSON.parse(el.dataset.receivedCount || "{}");
  const users = JSON.parse(el.dataset.users || "{}");
  const efficiency = JSON.parse(el.dataset.efficiency || "[]");

  const gaveValues = resourceKeys.map((key) => Number(gaveVolume[key] || 0));
  const receivedValues = resourceKeys.map((key) => Number(receivedVolume[key] || 0));
  const gaveCountValues = resourceKeys.map((key) => Number(gaveCount[key] || 0));
  const receivedCountValues = resourceKeys.map((key) => Number(receivedCount[key] || 0));

  const userLabels = Object.keys(users);
  const userValues = Object.values(users);

  Chart.defaults.color = "#ffcc80";
  Chart.defaults.borderColor = "rgba(255,140,0,0.25)";
  Chart.defaults.font.family = "'Share Tech Mono', monospace";

  const glowShadow = {
    id: "glowShadow",
    beforeDraw: (chart) => {
      const ctx = chart.ctx;
      ctx.save();
      ctx.shadowColor = "rgba(255,140,0,0.6)";
      ctx.shadowBlur = 15;
    },
    afterDraw: (chart) => chart.ctx.restore(),
  };

  const parityLinePlugin = {
    id: "parityLine",
    afterDraw(chart) {
      if (chart.config.type !== "bar") return;
      const yScale = chart.scales.y;
      if (!yScale) return;
      const parity = 100;
      if (parity < yScale.min || parity > yScale.max) return;
      const { left, right } = chart.chartArea;
      const y = yScale.getPixelForValue(parity);
      const ctx = chart.ctx;
      ctx.save();
      ctx.strokeStyle = "rgba(0,255,136,0.85)";
      ctx.lineWidth = 1.5;
      ctx.setLineDash([6, 4]);
      ctx.beginPath();
      ctx.moveTo(left, y);
      ctx.lineTo(right, y);
      ctx.stroke();
      ctx.fillStyle = "#00ff88";
      ctx.font = "11px 'Share Tech Mono', monospace";
      ctx.fillText("100% parity", left + 6, y - 6);
      ctx.restore();
    },
  };

  const chartLabels = labels.length ? labels : resourceKeys.map((k) => k.toUpperCase());

  // === Volume: gave vs received ===
  const volCtx = document.getElementById("tradeVolumeChart");
  if (volCtx) {
    destroyChart(volCtx);
    const ctx = volCtx.getContext("2d");
    const gradientGave = ctx.createLinearGradient(0, 0, 0, 400);
    gradientGave.addColorStop(0, "rgba(255,152,0,0.9)");
    gradientGave.addColorStop(1, "rgba(255,87,34,0.55)");
    const gradientReceived = ctx.createLinearGradient(0, 0, 0, 400);
    gradientReceived.addColorStop(0, "rgba(0,255,136,0.85)");
    gradientReceived.addColorStop(1, "rgba(0,180,96,0.45)");

    new Chart(ctx, {
      type: "bar",
      data: {
        labels: chartLabels,
        datasets: [
          {
            label: "Gave (outflow)",
            data: gaveValues,
            backgroundColor: gradientGave,
            borderColor: "rgba(255,200,0,0.9)",
            borderWidth: 1.5,
          },
          {
            label: "Received (inflow)",
            data: receivedValues,
            backgroundColor: gradientReceived,
            borderColor: "rgba(0,255,136,0.9)",
            borderWidth: 1.5,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { labels: { color: "#ffcc80" } },
          tooltip: {
            callbacks: {
              footer(items) {
                const gave = items.find((i) => i.dataset.label === "Gave (outflow)");
                const recv = items.find((i) => i.dataset.label === "Received (inflow)");
                if (!gave || !recv) return "";
                const g = Number(gave.raw || 0);
                const r = Number(recv.raw || 0);
                if (g <= 0) return "";
                return `Relative: ${(r / g * 100).toFixed(1)}% received vs gave`;
              },
            },
          },
        },
        scales: {
          x: { ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,140,0,0.1)" } },
          y: { beginAtZero: true, ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,140,0,0.1)" } },
        },
      },
      plugins: [glowShadow],
    });
  }

  // === Trade frequency: gave vs received ===
  const countCtx = document.getElementById("tradeCountChart");
  if (countCtx) {
    destroyChart(countCtx);
    new Chart(countCtx.getContext("2d"), {
      type: "bar",
      data: {
        labels: chartLabels,
        datasets: [
          {
            label: "Gave side",
            data: gaveCountValues,
            backgroundColor: "rgba(255,152,0,0.75)",
            borderColor: "#ffcc80",
            borderWidth: 1,
          },
          {
            label: "Received side",
            data: receivedCountValues,
            backgroundColor: "rgba(0,255,136,0.55)",
            borderColor: "#00ff88",
            borderWidth: 1,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: "#ffcc80" } } },
        scales: {
          x: { ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,140,0,0.1)" } },
          y: {
            beginAtZero: true,
            ticks: { stepSize: 1, color: "#ffcc80" },
            grid: { color: "rgba(255,140,0,0.1)" },
          },
        },
      },
      plugins: [glowShadow],
    });
  }

  // === Efficiency vs McCC parity ===
  const effCtx = document.getElementById("tradeEfficiencyChart");
  if (effCtx) {
    destroyChart(effCtx);
    const effLabels = efficiency.map((t) => t.pair || t.label);
    const effValues = efficiency.map((t) => Number(t.creator_efficiency_pct || 0));
    const effColors = effValues.map((v) =>
      v >= 100 ? "rgba(0,255,136,0.75)" : "rgba(255,87,34,0.75)"
    );

    new Chart(effCtx.getContext("2d"), {
      type: "bar",
      data: {
        labels: effLabels.length ? effLabels : ["No McCC/FUEL/GAS trades yet"],
        datasets: [
          {
            label: "Offer-creator value received (% of parity)",
            data: effValues.length ? effValues : [0],
            backgroundColor: effColors.length ? effColors : ["rgba(120,120,120,0.4)"],
            borderColor: "#ffcc80",
            borderWidth: 1,
          },
        ],
      },
      options: {
        indexAxis: effLabels.length > 4 ? "y" : "x",
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { labels: { color: "#ffcc80" } },
          tooltip: {
            callbacks: {
              afterLabel(ctx) {
                const row = efficiency[ctx.dataIndex];
                if (!row) return "";
                return [
                  `Gave equiv: ${row.gave_mccc_equiv} McCC`,
                  `Received equiv: ${row.received_mccc_equiv} McCC`,
                  row.traded_at ? `When: ${row.traded_at}` : "",
                ].filter(Boolean);
              },
            },
          },
        },
        scales: {
          x: { ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,140,0,0.1)" } },
          y: {
            beginAtZero: true,
            suggestedMax: Math.max(120, ...(effValues.length ? effValues : [100])),
            ticks: { color: "#ffcc80", callback: (v) => `${v}%` },
            grid: { color: "rgba(255,140,0,0.1)" },
          },
        },
      },
      plugins: [glowShadow, parityLinePlugin],
    });
  }

  // === McCC-equivalent gave vs received (per trade) ===
  const equivCtx = document.getElementById("tradeEquivChart");
  if (equivCtx) {
    destroyChart(equivCtx);
    const equivLabels = efficiency.map((t) => t.pair || t.label);
    const gaveEquiv = efficiency.map((t) => Number(t.gave_mccc_equiv || 0));
    const recvEquiv = efficiency.map((t) => Number(t.received_mccc_equiv || 0));

    new Chart(equivCtx.getContext("2d"), {
      type: "bar",
      data: {
        labels: equivLabels.length ? equivLabels : ["No McCC/FUEL/GAS trades yet"],
        datasets: [
          {
            label: "Gave (McCC equiv.)",
            data: gaveEquiv.length ? gaveEquiv : [0],
            backgroundColor: "rgba(255,152,0,0.75)",
            borderColor: "#ff9800",
            borderWidth: 1,
          },
          {
            label: "Received (McCC equiv.)",
            data: recvEquiv.length ? recvEquiv : [0],
            backgroundColor: "rgba(0,255,136,0.65)",
            borderColor: "#00ff88",
            borderWidth: 1,
          },
        ],
      },
      options: {
        indexAxis: equivLabels.length > 4 ? "y" : "x",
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

  // === User participation ===
  const userCtx = document.getElementById("tradeUserChart");
  if (userCtx) {
    destroyChart(userCtx);
    new Chart(userCtx.getContext("2d"), {
      type: "line",
      data: {
        labels: userLabels.length ? userLabels : ["No participants yet"],
        datasets: [
          {
            label: "Trades Participated",
            data: userValues.length ? userValues : [0],
            borderColor: "#ff9800",
            pointBackgroundColor: "#ffcc80",
            tension: 0.3,
            fill: false,
          },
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
        animation: { duration: 1200, easing: "easeOutQuart" },
      },
      plugins: [glowShadow],
    });
  }
};

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initializeTradingCharts, { once: true });
} else {
  initializeTradingCharts();
}
