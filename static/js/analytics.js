let analyticsChartStartupAttempts = 0;
const initializeAnalyticsCharts = () => {
  const el = document.getElementById("analytics-data");
  if (!el || typeof Chart === "undefined") {
    if (analyticsChartStartupAttempts++ < 50) {
      window.setTimeout(initializeAnalyticsCharts, 100);
    } else {
      console.warn("[Analytics] Chart.js or analytics data did not become available.");
    }
    return;
  }

  const destroyChart = (target) => {
    try {
      const existing = Chart.getChart(target);
      if (existing) existing.destroy();
    } catch (_e) {}
  };

  const tia = JSON.parse(el.dataset.tia || "{}");
  const pia = JSON.parse(el.dataset.pia || "{}");
  const sia = JSON.parse(el.dataset.sia || "{}");
  const aia = JSON.parse(el.dataset.aia || "{}");
  const justListened = JSON.parse(el.dataset.justListened || "[]");
  const listenSummary = JSON.parse(el.dataset.listenSummary || "{}");

  const labels = ["Listen", "Like", "Boost", "Follow", "Download", "Comment"];
  const mccc = labels.map(k => tia[k.toLowerCase()]?.mccc || 0);
  const fuel = labels.map(k => tia[k.toLowerCase()]?.fuel || 0);
  const gas = labels.map(k => tia[k.toLowerCase()]?.gas || 0);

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

  // === 1️⃣ Interaction Counts ===
  const icEl = document.getElementById("interactionCountChart");
  if (icEl) {
    destroyChart(icEl);
    new Chart(icEl, {
      type: "bar",
      data: {
        labels,
        datasets: [
          { label: "McCC", data: mccc, backgroundColor: "rgba(0,255,255,0.5)" },
          { label: "Fuel", data: fuel, backgroundColor: "rgba(255,204,128,0.6)" },
          { label: "Gas", data: gas, backgroundColor: "rgba(255,112,67,0.6)" },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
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
        scales: {
          x: { 
            ticks: { color: "#ffcc80" }, 
            grid: { color: "rgba(255,152,0,0.1)" } 
          },
          y: { 
            beginAtZero: true, 
            ticks: { color: "#ffcc80" },
            grid: { color: "rgba(255,152,0,0.15)" },
          },
        },
      },
      plugins: [glowShadow],
    });
  }

  // === 2️⃣ Resource Flow Line Chart ===
  const rfEl = document.getElementById("resourceFlowChart");
  if (rfEl) {
    destroyChart(rfEl);
    new Chart(rfEl, {
      type: "line",
      data: {
        labels,
        datasets: [
          { label: "McCC", data: mccc, borderColor: "#00e5ff", fill: false, tension: 0.3 },
          { label: "Fuel", data: fuel, borderColor: "#ffcc80", fill: false, tension: 0.3 },
          { label: "Gas", data: gas, borderColor: "#ff7043", fill: false, tension: 0.3 },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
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
        scales: {
          x: { 
            ticks: { color: "#ffcc80" }, 
            grid: { color: "rgba(255,152,0,0.1)" },
          },
          y: { 
            beginAtZero: true, 
            ticks: { color: "#ffcc80" },
            grid: { color: "rgba(255,152,0,0.15)" },
          },
        },
      },
      plugins: [glowShadow],
    });
  }

  // === 3️⃣ Listening & Listened Resource Chart ===
  const jlEl = document.getElementById("justListenedResourceChart");
  if (jlEl) {
    destroyChart(jlEl);
    const hasTimelinePoints = Array.isArray(justListened) && justListened.length > 0;
    const jlPoints = hasTimelinePoints
      ? justListened
      : [
          {
            point: 1,
            kind: "listened",
            track: "Listened (you listen)",
            mccc: Number(listenSummary?.listened?.mccc || 0),
            fuel: Number(listenSummary?.listened?.fuel || 0),
            gas: Number(listenSummary?.listened?.gas || 0),
          },
          {
            point: 2,
            kind: "listening",
            track: "Listening (on your tracks)",
            mccc: Number(listenSummary?.listening?.mccc || 0),
            fuel: Number(listenSummary?.listening?.fuel || 0),
            gas: Number(listenSummary?.listening?.gas || 0),
          },
        ];

    const jlLabels = jlPoints.map((p, i) => {
      if (!hasTimelinePoints) {
        return p.track || `#${i + 1}`;
      }
      const kindTag = p.kind === "listening" ? "Listening" : "Listened";
      const trackName = p.track || p.title || "";
      return `#${p.point || i + 1} · ${kindTag}${trackName ? " · " + trackName : ""}`;
    });
    const mcccListening = jlPoints.map(p => (p.kind === "listening" ? Number(p.mccc || 0) : 0));
    const mcccListened = jlPoints.map(p => (p.kind === "listened" ? Number(p.mccc || 0) : 0));
    const fuelListening = jlPoints.map(p => (p.kind === "listening" ? Number(p.fuel || 0) : 0));
    const fuelListened = jlPoints.map(p => (p.kind === "listened" ? Number(p.fuel || 0) : 0));
    const gasListening = jlPoints.map(p => (p.kind === "listening" ? Number(p.gas || 0) : 0));
    const gasListened = jlPoints.map(p => (p.kind === "listened" ? Number(p.gas || 0) : 0));

    const baseRadius = jlPoints.length > 40 ? 3.5 : 5;
    const listeningRadii = jlPoints.map(p => (p.kind === "listening" ? baseRadius : 2));
    const listenedRadii = jlPoints.map(p => (p.kind === "listened" ? baseRadius : 2));

    new Chart(jlEl, {
      type: "line",
      data: {
        labels: jlLabels,
        datasets: [
          {
            label: "McCC Listening",
            data: mcccListening,
            borderColor: "#00e5ff",
            backgroundColor: "rgba(0,229,255,0.28)",
            pointBackgroundColor: "#00e5ff",
            pointBorderColor: "#00ffff",
            pointStyle: "rectRot",
            pointRadius: listeningRadii,
            pointHoverRadius: 7,
            fill: false,
            tension: 0.3,
          },
          {
            label: "McCC Listened",
            data: mcccListened,
            borderColor: "rgba(128,222,234,0.85)",
            backgroundColor: "rgba(0,255,255,0.14)",
            pointBackgroundColor: "#80deea",
            pointBorderColor: "#00e5ff",
            borderDash: [5, 3],
            pointStyle: "circle",
            pointRadius: listenedRadii,
            pointHoverRadius: 7,
            fill: false,
            tension: 0.3,
          },
          {
            label: "Fuel Listening",
            data: fuelListening,
            borderColor: "#ffb74d",
            backgroundColor: "rgba(255,183,77,0.28)",
            pointBackgroundColor: "#ffb74d",
            pointBorderColor: "#ffa726",
            pointStyle: "rectRot",
            pointRadius: listeningRadii,
            pointHoverRadius: 7,
            fill: false,
            tension: 0.3,
          },
          {
            label: "Fuel Listened",
            data: fuelListened,
            borderColor: "rgba(255,224,130,0.85)",
            backgroundColor: "rgba(255,204,128,0.14)",
            pointBackgroundColor: "#ffe082",
            pointBorderColor: "#ffcc80",
            borderDash: [5, 3],
            pointStyle: "circle",
            pointRadius: listenedRadii,
            pointHoverRadius: 7,
            fill: false,
            tension: 0.3,
          },
          {
            label: "Gas Listening",
            data: gasListening,
            borderColor: "#ff5722",
            backgroundColor: "rgba(255,87,34,0.28)",
            pointBackgroundColor: "#ff5722",
            pointBorderColor: "#ff7043",
            pointStyle: "rectRot",
            pointRadius: listeningRadii,
            pointHoverRadius: 7,
            fill: false,
            tension: 0.3,
          },
          {
            label: "Gas Listened",
            data: gasListened,
            borderColor: "rgba(255,138,101,0.85)",
            backgroundColor: "rgba(255,112,67,0.14)",
            pointBackgroundColor: "#ff8a65",
            pointBorderColor: "#ff7043",
            borderDash: [5, 3],
            pointStyle: "circle",
            pointRadius: listenedRadii,
            pointHoverRadius: 7,
            fill: false,
            tension: 0.3,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        interaction: {
          mode: "index",
          intersect: false,
        },
        plugins: {
          legend: { position: "bottom", labels: { color: "#ffb74d" } },
          tooltip: {
            backgroundColor: "rgba(30, 10, 0, 0.92)",
            titleColor: "#ffcc80",
            bodyColor: "#fff3e0",
            borderColor: "rgba(255,152,0,0.5)",
            borderWidth: 1,
            boxPadding: 6,
            cornerRadius: 10,
            callbacks: {
              title: (items) => {
                if (!items.length) return "";
                const idx = items[0].dataIndex;
                const pt = jlPoints[idx] || {};
                const roleLabel =
                  pt.kind === "listening"
                    ? "Listening (on your tracks)"
                    : "Listened (you listen)";
                return pt.track && hasTimelinePoints
                  ? `#${pt.point || idx + 1} · ${roleLabel} — ${pt.track}`
                  : roleLabel;
              },
              label: (ctx) => {
                const val = Number(ctx.parsed.y || 0);
                return `${ctx.dataset.label}: ${val.toFixed(10)}`;
              },
              afterBody: (items) => {
                if (!items.length || !hasTimelinePoints) return [];
                const pt = jlPoints[items[0].dataIndex] || {};
                const metaLines = [];
                if (pt.listener) metaLines.push(`Listener: ${pt.listener}`);
                if (pt.seconds) metaLines.push(`Playtime: ${Number(pt.seconds).toFixed(2)}s`);
                if (pt.timestamp) metaLines.push(`Time: ${pt.timestamp}`);
                return metaLines;
              },
            },
          },
        },
        scales: {
          x: {
            ticks: {
              color: "#ffcc80",
              maxRotation: 45,
              autoSkip: true,
              maxTicksLimit: 16,
            },
            grid: { color: "rgba(255,152,0,0.1)" },
          },
          y: {
            beginAtZero: true,
            ticks: {
              color: "#ffcc80",
              callback: (v) => {
                const num = Number(v || 0);
                if (num === 0) return "0";
                return Math.abs(num) < 0.001 ? num.toFixed(8) : num.toFixed(4);
              },
            },
            grid: { color: "rgba(255,152,0,0.15)" },
          },
        },
      },
      plugins: [glowShadow],
    });
  }

  // === 4️⃣ PIA Given vs Received ===
  const piaEl = document.getElementById("piaChart");
  if (piaEl) {
    destroyChart(piaEl);
    const piaLabels = Object.keys(pia);
    const givenMccc = piaLabels.map(k => pia[k].given?.mccc || 0);
    const givenFuel = piaLabels.map(k => pia[k].given?.fuel || 0);
    const givenGas = piaLabels.map(k => pia[k].given?.gas || 0);
    const recvMccc = piaLabels.map(k => pia[k].received?.mccc || 0);
    const recvFuel = piaLabels.map(k => pia[k].received?.fuel || 0);
    const recvGas = piaLabels.map(k => pia[k].received?.gas || 0);

    new Chart(piaEl, {
      type: "bar",
      data: {
        labels: piaLabels.length ? piaLabels : ["No PIA activity"],
        datasets: [
          { label: "Given McCC", data: givenMccc.length ? givenMccc : [0], backgroundColor: "rgba(0,255,255,0.4)" },
          { label: "Given Fuel", data: givenFuel.length ? givenFuel : [0], backgroundColor: "rgba(255,204,128,0.4)" },
          { label: "Given Gas", data: givenGas.length ? givenGas : [0], backgroundColor: "rgba(255,112,67,0.4)" },
          { label: "Received McCC", data: recvMccc.length ? recvMccc : [0], backgroundColor: "rgba(0,255,255,0.7)" },
          { label: "Received Fuel", data: recvFuel.length ? recvFuel : [0], backgroundColor: "rgba(255,204,128,0.7)" },
          { label: "Received Gas", data: recvGas.length ? recvGas : [0], backgroundColor: "rgba(255,112,67,0.7)" },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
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
        scales: {
          x: { 
            stacked: true, 
            ticks: { color: "#ffcc80" },
            grid: { color: "rgba(255,152,0,0.1)" },
          },
          y: { 
            stacked: true, 
            beginAtZero: true, 
            ticks: { color: "#ffcc80" },
            grid: { color: "rgba(255,152,0,0.15)" },
          },
        },
      },
      plugins: [glowShadow],
    });
  }

  // === 5️⃣ SIA Stream Interaction Chart ===
  const siaEl = document.getElementById("siaChart");
  if (siaEl) {
    destroyChart(siaEl);
    const siaLabels = Object.keys(sia);
    const vMccc = siaLabels.map(k => Number(sia[k]?.viewer?.mccc || 0));
    const vFuel = siaLabels.map(k => Number(sia[k]?.viewer?.fuel || 0));
    const vGas  = siaLabels.map(k => Number(sia[k]?.viewer?.gas || 0));
    const hMccc = siaLabels.map(k => Number(sia[k]?.host?.mccc || 0));
    const hFuel = siaLabels.map(k => Number(sia[k]?.host?.fuel || 0));
    const hGas  = siaLabels.map(k => Number(sia[k]?.host?.gas || 0));

    new Chart(siaEl, {
      type: "bar",
      data: {
        labels: siaLabels.length ? siaLabels : ["No stream sessions"],
        datasets: [
          { label: "Viewer Fuel", data: vFuel.length ? vFuel : [0], backgroundColor: "rgba(255,204,128,0.5)" },
          { label: "Viewer Gas", data: vGas.length ? vGas : [0], backgroundColor: "rgba(255,112,67,0.5)" },
          { label: "Viewer McCC", data: vMccc.length ? vMccc : [0], backgroundColor: "rgba(0,255,255,0.5)" },
          { label: "Host Fuel", data: hFuel.length ? hFuel : [0], backgroundColor: "rgba(255,183,77,0.85)" },
          { label: "Host Gas", data: hGas.length ? hGas : [0], backgroundColor: "rgba(255,87,34,0.85)" },
          { label: "Host McCC", data: hMccc.length ? hMccc : [0], backgroundColor: "rgba(0,200,220,0.85)" },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom", labels: { color: "#ffb74d" } } },
        scales: {
          x: { stacked: true, ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,152,0,0.1)" } },
          y: { stacked: true, beginAtZero: true, ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,152,0,0.15)" } },
        },
      },
      plugins: [glowShadow],
    });
  }

  // === 6️⃣ AIA Advertising Chart ===
  const aiaEl = document.getElementById("aiaChart");
  if (aiaEl) {
    destroyChart(aiaEl);
    const aiaLabels = Object.keys(aia);
    const cMccc = aiaLabels.map(k => Number(aia[k]?.creator?.mccc || 0));
    const cFuel = aiaLabels.map(k => Number(aia[k]?.creator?.fuel || 0));
    const cGas  = aiaLabels.map(k => Number(aia[k]?.creator?.gas || 0));
    const vMccc = aiaLabels.map(k => Number(aia[k]?.viewer?.mccc || 0));
    const vFuel = aiaLabels.map(k => Number(aia[k]?.viewer?.fuel || 0));
    const vGas  = aiaLabels.map(k => Number(aia[k]?.viewer?.gas || 0));

    new Chart(aiaEl, {
      type: "bar",
      data: {
        labels: aiaLabels.length ? aiaLabels : ["No ad campaigns"],
        datasets: [
          { label: "Creator McCC", data: cMccc.length ? cMccc : [0], backgroundColor: "rgba(0,255,255,0.6)" },
          { label: "Creator Fuel", data: cFuel.length ? cFuel : [0], backgroundColor: "rgba(255,204,128,0.6)" },
          { label: "Creator Gas", data: cGas.length ? cGas : [0], backgroundColor: "rgba(255,112,67,0.6)" },
          { label: "Viewer McCC", data: vMccc.length ? vMccc : [0], backgroundColor: "rgba(0,200,220,0.85)" },
          { label: "Viewer Fuel", data: vFuel.length ? vFuel : [0], backgroundColor: "rgba(255,183,77,0.85)" },
          { label: "Viewer Gas", data: vGas.length ? vGas : [0], backgroundColor: "rgba(255,87,34,0.85)" },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom", labels: { color: "#ffb74d" } } },
        scales: {
          x: { stacked: true, ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,152,0,0.1)" } },
          y: { stacked: true, beginAtZero: true, ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,152,0,0.15)" } },
        },
      },
      plugins: [glowShadow],
    });
  }
};

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initializeAnalyticsCharts, { once: true });
} else {
  initializeAnalyticsCharts();
}
