(function () {
  "use strict";

  const QUADRANT_COLORS = {
    healthy: "rgba(0, 255, 136, 0.85)",
    niche: "rgba(125, 249, 255, 0.85)",
    under_rewarded: "rgba(255, 107, 107, 0.85)",
    emerging: "rgba(201, 179, 255, 0.75)",
  };

  function parseJson(el, key, fallback) {
    try {
      const raw = el.getAttribute(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch (_e) {
      return fallback;
    }
  }

  function initScatter() {
    const root = document.getElementById("economic-efficiency-dashboard");
    const canvas = document.getElementById("nt-creator-efficiency-scatter");
    if (!root || !canvas || typeof Chart === "undefined") {
      return;
    }

    const scatter = parseJson(root, "data-scatter", {});
    const points = scatter.points || [];
    if (!points.length) {
      return;
    }

    const datasets = {};
    points.forEach((p) => {
      const q = p.quadrant || "emerging";
      if (!datasets[q]) {
        datasets[q] = {
          label: q.replace("_", " "),
          data: [],
          backgroundColor: QUADRANT_COLORS[q] || QUADRANT_COLORS.emerging,
          borderColor: "rgba(255,255,255,0.2)",
          pointRadius: 5,
          pointHoverRadius: 7,
        };
      }
      datasets[q].data.push({
        x: Number(p.activist_activity || 0),
        y: Number(p.creator_reward_mccc_equiv || 0),
        username: p.username,
      });
    });

    new Chart(canvas.getContext("2d"), {
      type: "scatter",
      data: { datasets: Object.values(datasets) },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label(ctx) {
                const pt = ctx.raw || {};
                return [
                  pt.username || "creator",
                  `Activist activity: ${pt.x}`,
                  `Reward (McCC eq.): ${Number(pt.y).toFixed(8)}`,
                ];
              },
            },
          },
        },
        scales: {
          x: {
            title: { display: true, text: "Activist interactions", color: "#a8b8c8" },
            ticks: { color: "#8fa3b8" },
            grid: { color: "rgba(255,255,255,0.06)" },
          },
          y: {
            title: { display: true, text: "Creator reward (McCC eq.)", color: "#a8b8c8" },
            ticks: { color: "#8fa3b8" },
            grid: { color: "rgba(255,255,255,0.06)" },
          },
        },
      },
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initScatter);
  } else {
    initScatter();
  }
})();
