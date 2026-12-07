document.addEventListener("DOMContentLoaded", () => {
  const container = document.getElementById("scoreboard-container");
  const progression = JSON.parse(container.dataset.progression || "[]");

  if (!progression.length) {
    console.warn("No progression data found!");
    return;
  }

  const safeNumber = (value, decimals = 2) => Number(value ?? 0).toFixed(decimals);
  const parseNumber = (value) => Number(value ?? 0);
  const todayIso = container.dataset.today || progression[progression.length - 1]?.date || "";

  const interactionTotal = (d) => {
    if (d.interaction_total != null) {
      return parseNumber(d.interaction_total);
    }
    const sia = parseNumber(d.sia_count ?? d.live_interactions);
    return (
      parseNumber(d.tia_count)
      + parseNumber(d.pia_count)
      + parseNumber(d.aia_exchanges)
      + parseNumber(d.aia_views)
      + parseNumber(d.live_sessions)
      + sia
    );
  };

  const tbody = document.querySelector('#scoreboardTable tbody');
  tbody.innerHTML = "";

  progression.forEach((d) => {
    const row = document.createElement('tr');
    if (d.date === todayIso) {
      row.classList.add('today-row');
    }
    row.innerHTML = `
      <td>${d.date}</td>
      <td>${d.tracks ?? 0}</td>
      <td>${d.logins ?? 0}</td>
      <td>${interactionTotal(d)}</td>
      <td>${d.claims ?? 0}</td>
      <td>${d.listens ?? 0}</td>
      <td>${d.trades ?? 0}</td>
      <td>${d.shop_purchases ?? 0}</td>
      <td>${safeNumber(d.playtime, 2)}</td>
      <td>${safeNumber(d.live_points, 6)}</td>
      <td>${safeNumber(d.fuel, 6)}</td>
      <td>${safeNumber(d.gas, 6)}</td>
      <td>${safeNumber(d.mccc, 6)}</td>
      <td>${safeNumber(d.itc, 6)}</td>
    `;
    tbody.appendChild(row);
  });

  const ctx = document.getElementById('scoreboardChart').getContext('2d');
  new Chart(ctx, {
    type: 'line',
    data: {
      labels: progression.map(d => d.date),
      datasets: [
        { label: 'Tracks', data: progression.map(d => parseNumber(d.tracks)), borderColor: '#FF0000', fill: false, yAxisID: 'y1' },
        { label: 'Logins', data: progression.map(d => parseNumber(d.logins)), borderColor: '#00FF00', fill: false, yAxisID: 'y1' },
        { label: 'Interaction Total', data: progression.map(d => interactionTotal(d)), borderColor: '#A020F0', fill: false, yAxisID: 'y1' },
        { label: 'Claims', data: progression.map(d => parseNumber(d.claims)), borderColor: '#00BFFF', fill: false, yAxisID: 'y1' },
        { label: 'Listens', data: progression.map(d => parseNumber(d.listens)), borderColor: '#1E90FF', fill: false, yAxisID: 'y1' },
        { label: 'Trades', data: progression.map(d => parseNumber(d.trades)), borderColor: '#00CED1', fill: false, yAxisID: 'y1' },
        { label: 'Shop Purchases', data: progression.map(d => parseNumber(d.shop_purchases)), borderColor: '#FF6347', fill: false, yAxisID: 'y1' },
        { label: 'Total Playtime (s)', data: progression.map(d => parseNumber(d.playtime)), borderColor: '#FFD700', fill: false, yAxisID: 'y1' },
        { label: 'Live Points', data: progression.map(d => parseNumber(d.live_points)), borderColor: '#9370DB', fill: false, yAxisID: 'y1' },
        { label: 'Total Fuel', data: progression.map(d => parseNumber(d.fuel)), borderColor: '#FF8C00', fill: false, yAxisID: 'y2' },
        { label: 'Total Gas', data: progression.map(d => parseNumber(d.gas)), borderColor: '#FF4500', fill: false, yAxisID: 'y2' },
        { label: 'Total MCCC', data: progression.map(d => parseNumber(d.mccc)), borderColor: '#00FFFF', fill: false, yAxisID: 'y2' },
        { label: 'Total ITC', data: progression.map(d => parseNumber(d.itc)), borderColor: 'rgb(195, 0, 255)', fill: false, yAxisID: 'y2' },
        { label: 'Effectificienty', data: progression.map(d => parseNumber(d.effectificienty)), borderColor: '#7CFC00', borderWidth: 2, fill: false, yAxisID: 'y3' },
        { label: 'Δ Effectificienty', data: progression.map(d => parseNumber(d.effectificienty_delta)), borderColor: '#ADFF2F', borderDash: [6, 4], fill: false, yAxisID: 'y3' },
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      animation: { duration: 800, easing: 'easeOutQuart' },
      plugins: {
        title: { display: true, text: 'Last 31 Days – MusicChain Scoreboard 🌞', font: { size: 20 } },
        legend: { position: 'top' }
      },
      scales: {
        x: { title: { display: true, text: 'Date' }, ticks: { maxRotation: 60, minRotation: 30 } },
        y1: { type: 'linear', position: 'left', title: { display: true, text: 'Activity (counts / seconds)' }, grid: { drawOnChartArea: true } },
        y2: { type: 'linear', position: 'right', title: { display: true, text: 'Resources (MCCC, Fuel, Gas, ITC)' }, grid: { drawOnChartArea: false } },
        y3: { type: 'linear', position: 'right', offset: true, title: { display: true, text: 'Effectificienty / Δ' }, grid: { drawOnChartArea: false } }
      }
    }
  });
});
