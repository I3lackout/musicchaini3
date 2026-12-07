document.addEventListener("DOMContentLoaded", () => {
  // ✅ Safer JSON parse (avoids HTML escaping issues)
  const scriptTag = document.getElementById("insights-diary-data");
  let payload = {};
  try {
    payload = JSON.parse(scriptTag.textContent);
  } catch (e) {
    console.error("[Insights Diary] Invalid or missing JSON payload:", e);
    return;
  }

  if (!payload || !Array.isArray(payload.labels) || payload.labels.length === 0) {
    console.warn("[Insights Diary] Missing chart data.");
    return;
  }

  const defaultOptions = {
    responsive: true,
    interaction: { mode: "index", intersect: false },
    animation: { duration: 600, easing: "easeOutQuart" },
    plugins: {
      legend: { position: "top", labels: { color: "#ffa94d" } },
      tooltip: { callbacks: {} },
    },
    scales: {
      x: {
        title: { display: true, text: "Date", color: "#ffa94d" },
        ticks: { color: "#fff", maxRotation: 60, minRotation: 30 },
      },
      y: {
        beginAtZero: false,
        grid: { drawOnChartArea: true },
        ticks: { color: "#fff" },
      },
    },
  };

  // --- 🟡 Totals Chart ---
  const totalsCtx = document.getElementById("diaryTotalsChart");
  if (totalsCtx) {
    new Chart(totalsCtx.getContext("2d"), {
      type: "line",
      data: {
        labels: payload.labels,
        datasets: [
          { label: "McCC", data: payload.resources.mccc, borderColor: "#66ccff", backgroundColor: "rgba(102,204,255,0.25)", tension: 0.25, fill: false },
          { label: "Fuel", data: payload.resources.fuel, borderColor: "#ff6600", backgroundColor: "rgba(255,102,0,0.25)", tension: 0.25, fill: false },
          { label: "Gas", data: payload.resources.gas, borderColor: "#ffcc33", backgroundColor: "rgba(255,204,51,0.25)", tension: 0.25, fill: false },
          { label: "ITC", data: payload.resources.itc, borderColor: "#b388ff", backgroundColor: "rgba(179,136,255,0.25)", tension: 0.25, fill: false },
        ],
      },
      options: {
        ...defaultOptions,
        plugins: {
          ...defaultOptions.plugins,
          title: { display: true, text: "Daily Resource Totals", color: "#ffa94d" },
        },
      },
    });
  }

  // --- 💬 Interactions Chart ---
  const interactionTotalsCtx = document.getElementById("diaryInteractionTotalsChart");
  if (interactionTotalsCtx) {
    new Chart(interactionTotalsCtx.getContext("2d"), {
      type: "line",
      data: {
        labels: payload.labels,
        datasets: [
          { label: "PIAs Sent", data: payload.interactions.pia_sent, borderColor: "#4CAF50", backgroundColor: "rgba(76,175,80,0.2)", tension: 0.25, fill: false },
          { label: "PIAs Received", data: payload.interactions.pia_received, borderColor: "#1E88E5", backgroundColor: "rgba(30,136,229,0.2)", tension: 0.25, fill: false },
          { label: "TIAs Sent", data: payload.interactions.tia_sent, borderColor: "#8E24AA", backgroundColor: "rgba(142,36,170,0.2)", tension: 0.25, fill: false },
          { label: "TIAs Received", data: payload.interactions.tia_received, borderColor: "#039BE5", backgroundColor: "rgba(3,155,229,0.2)", tension: 0.25, fill: false },
          { label: "SIA Points", data: payload.interactions.sia_points, borderColor: "#FDD835", backgroundColor: "rgba(253,216,53,0.2)", tension: 0.25, fill: false, yAxisID: "y1" },
          { label: "AIA Points", data: payload.interactions.aia_points, borderColor: "#EF5350", backgroundColor: "rgba(239,83,80,0.2)", tension: 0.25, fill: false, yAxisID: "y1" },
        ],
      },
      options: {
        ...defaultOptions,
        plugins: {
          ...defaultOptions.plugins,
          title: { display: true, text: "Daily Interaction Totals", color: "#ffa94d" },
        },
        scales: {
          x: defaultOptions.scales.x,
          y: { ...defaultOptions.scales.y, beginAtZero: true, position: "left", title: { display: true, text: "Counts", color: "#ffa94d" } },
          y1: { beginAtZero: true, position: "right", title: { display: true, text: "Points", color: "#ffa94d" }, grid: { drawOnChartArea: false } },
        },
      },
    });
  }

  // --- 🎧 Playtime Chart ---
  const playtimeCtx = document.getElementById("diaryPlaytimeChart");
  if (playtimeCtx) {
    new Chart(playtimeCtx.getContext("2d"), {
      type: "line",
      data: {
        labels: payload.labels,
        datasets: [
          { label: "Tracks", data: payload.playtime.tracks, borderColor: "#ffcc33", backgroundColor: "rgba(255,204,51,0.25)", tension: 0.25, fill: false },
          { label: "Ads", data: payload.playtime.ads, borderColor: "#ff6600", backgroundColor: "rgba(255,102,0,0.25)", tension: 0.25, fill: false },
          { label: "Live Sessions", data: payload.playtime.live, borderColor: "#66ccff", backgroundColor: "rgba(102,204,255,0.25)", tension: 0.25, fill: false },
          { label: "Session Playtime", data: payload.playtime.sessions, borderColor: "#b388ff", backgroundColor: "rgba(179,136,255,0.25)", tension: 0.25, fill: false },
        ],
      },
      options: {
        ...defaultOptions,
        plugins: {
          ...defaultOptions.plugins,
          title: { display: true, text: "Daily Playtime Totals (seconds)", color: "#ffa94d" },
        },
        scales: {
          ...defaultOptions.scales,
          y: { ...defaultOptions.scales.y, beginAtZero: true, title: { display: true, text: "Seconds", color: "#ffa94d" } },
        },
      },
    });
  }
});