document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("search-form");
  const table = document.getElementById("artists-table");

  if (form) {
    form.addEventListener("submit", async e => {
      e.preventDefault();
      const query = form.query.value;

      try {
        const res = await fetch(`/creators/?query=${encodeURIComponent(query)}`, {
          headers: { "X-Requested-With": "XMLHttpRequest" }
        });
        const html = await res.text();

        const parser = new DOMParser();
        const doc = parser.parseFromString(html, "text/html");
        const newTable = doc.getElementById("artists-table");

        if (newTable && table) {
          table.innerHTML = newTable.innerHTML;
        }
      } catch (err) {
        console.error("Search failed:", err);
      }
    });
  }

  const el = document.getElementById("artist-data");
  if (!el) return;

  const initArtistCharts = (attempts = 0) => {
    if (typeof Chart === "undefined") {
      if (attempts < 50) {
        return window.setTimeout(() => initArtistCharts(attempts + 1), 100);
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

    const labels = data.map(a => a.artist);
    const listenings = data.map(a => a.listenings || 0);
    const likes = data.map(a => a.likes || 0);
    const boosts = data.map(a => a.boosts || 0);
    const comments = data.map(a => a.comments || 0);
    const downloads = data.map(a => a.downloads || 0);
    const followers = data.map(a => a.followers || 0);
    const mccc = data.map(a => a.mccc || 0);
    const fuel = data.map(a => a.fuel || 0);
    const gas = data.map(a => a.gas || 0);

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

    const engEl = document.getElementById("artistEngagementChart");
    if (engEl) {
      destroyChart(engEl);
      new Chart(engEl, {
        type: "bar",
        data: {
          labels,
          datasets: [
            { label: "Listenings", data: listenings, backgroundColor: "rgba(255,152,0,0.5)" },
            { label: "Likes", data: likes, backgroundColor: "rgba(255,204,128,0.6)" },
            { label: "Boosts", data: boosts, backgroundColor: "rgba(255,183,77,0.6)" },
            { label: "Comments", data: comments, backgroundColor: "rgba(255,138,101,0.6)" },
            { label: "Downloads", data: downloads, backgroundColor: "rgba(255,138,101,0.6)" },
            { label: "Followers", data: followers, backgroundColor: "rgba(255,138,101,0.6)" },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { labels: { color: "#ffcc80" } } },
          scales: {
            x: { ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,152,0,0.1)" } },
            y: { beginAtZero: true, ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,152,0,0.1)" } },
          },
        },
        plugins: [glowShadow],
      });
    }

    const resEl = document.getElementById("artistResourceChart");
    if (resEl) {
      destroyChart(resEl);
      new Chart(resEl, {
        type: "line",
        data: {
          labels,
          datasets: [
            { label: "McCC", pointRadius: 3, data: mccc, borderColor: "#00fff2ff", fill: false, tension: 0.3 },
            { label: "Fuel", pointRadius: 3, data: fuel, borderColor: "#ffcc80", fill: false, tension: 0.3 },
            { label: "Gas", pointRadius: 3, data: gas, borderColor: "#ff7043", fill: false, tension: 0.3 },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { labels: { color: "#ffcc80" } } },
          scales: {
            x: { ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,152,0,0.1)" } },
            y: { beginAtZero: true, ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,152,0,0.1)" } },
          },
        },
        plugins: [glowShadow],
      });
    }
  };

  initArtistCharts();
});
