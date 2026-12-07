document.addEventListener("DOMContentLoaded", () => {
  const el = document.getElementById("track-interaction-data");
  if (!el) return;

  const tracks = JSON.parse(el.dataset.summary || "[]");
  if (!tracks.length) return;

  const labels = tracks.map((t, index) => {
    if (t.name && typeof t.name === 'string' && t.name.trim()) {
      return t.name.trim();
    }
    if (t.track_id) {
      return `Track #${t.track_id}`;
    }
    return `Track #${index + 1}`;
  });
  const listenings = tracks.map(t => t.listenings || 0);
  const likes = tracks.map(t => t.likes || 0);
  const boosts = tracks.map(t => t.boosts || 0);
  const comments = tracks.map(t => t.comments || 0);
  const downloads = tracks.map(t => t.downloads || 0);
  const follows = tracks.map(t => t.follows || 0);

  const mccc = tracks.map(t => t.mccc || 0);
  const fuel = tracks.map(t => t.fuel || 0);
  const gas = tracks.map(t => t.gas || 0);

  Chart.defaults.color = "#ffe0b2";
  Chart.defaults.borderColor = "rgba(255,152,0,0.25)";
  Chart.defaults.font.family = "'Share Tech Mono', monospace";

  const glowShadow = {
    id: "glowShadow",
    beforeDraw: c => {
      const x = c.ctx;
      x.save();
      x.shadowColor = "rgba(255,152,0,0.6)";
      x.shadowBlur = 10;
      x.shadowOffsetX = 0;
      x.shadowOffsetY = 0;
    },
    afterDraw: c => c.ctx.restore(),
  };

  // Engagement chart
  new Chart(document.getElementById("trackEngagementChart"), {
    type: "bar",
    data: {
      labels,
      datasets: [
        { label: "Listenings", data: listenings, backgroundColor: "rgba(255,152,0,0.5)" },
        { label: "Likes", data: likes, backgroundColor: "rgba(255,204,128,0.6)" },
        { label: "Boosts", data: boosts, backgroundColor: "rgba(255,183,77,0.6)" },
        { label: "Comments", data: comments, backgroundColor: "rgba(255,138,101,0.6)" },
        { label: "Downloads", data: downloads, backgroundColor: "rgba(255,111,0,0.6)" },
        { label: "Follows", data: follows, backgroundColor: "rgba(255,171,64,0.6)" },
      ],
    },
    options: {
      responsive: true,
      plugins: { legend: { labels: { color: "#ffcc80" } } },
      scales: {
        x: { ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,152,0,0.1)" } },
        y: { beginAtZero: true, ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,152,0,0.1)" } },
      },
    },
    plugins: [glowShadow],
  });

  // Resource chart
  new Chart(document.getElementById("trackResourceChart"), {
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
      plugins: { legend: { labels: { color: "#ffcc80" } } },
      scales: {
        x: { ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,152,0,0.1)" } },
        y: { beginAtZero: true, ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,152,0,0.1)" } },
      },
    },
    plugins: [glowShadow],
  });
});
