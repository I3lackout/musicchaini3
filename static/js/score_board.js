document.addEventListener("DOMContentLoaded", () => {
  const tbody = document.querySelector('#scoreboardTable tbody');

  // --- Fill Table ---
  progression.forEach(d => {
    const row = document.createElement('tr');
    row.innerHTML = `
      <td>${d.date}</td>
      <td>${d.tracks}</td>
      <td>${d.logins}</td>
      <td>${d.interactions}</td>
      <td>${d.claims}</td>
      <td>${d.listens}</td>
      <td>${d.trades}</td>
      <td>${d.playtime.toFixed(2)}</td>
      <td>${d.fuel.toFixed(6)}</td>
      <td>${d.gas.toFixed(6)}</td>
      <td>${d.mccc.toFixed(6)}</td>
      <td>${d.itc}</td>
    `;
    tbody.appendChild(row);
  });

  // --- Chart.js Line Chart ---
  const ctx = document.getElementById('scoreboardChart').getContext('2d');

  new Chart(ctx, {
    type: 'line',
    data: {
      labels: progression.map(d => d.date),
      datasets: [
        // Activity (left axis)
        { label: 'Tracks', data: progression.map(d => d.tracks), borderColor: '#FF0000', fill: false, yAxisID: 'y1' },
        { label: 'Logins', data: progression.map(d => d.logins), borderColor: '#00FF00', fill: false, yAxisID: 'y1' },
        { label: 'Interactions', data: progression.map(d => d.interactions), borderColor: '#A020F0', fill: false, yAxisID: 'y1' },
        { label: 'Claims', data: progression.map(d => d.claims), borderColor: '#00BFFF', fill: false, yAxisID: 'y1' },
        { label: 'Listens', data: progression.map(d => d.listens), borderColor: '#1E90FF', fill: false, yAxisID: 'y1' },
        { label: 'Trades', data: progression.map(d => d.trades), borderColor: '#00CED1', fill: false, yAxisID: 'y1' },
        { label: 'Playtime (s)', data: progression.map(d => d.playtime), borderColor: '#FFD700', fill: false, yAxisID: 'y1' },

        // Resources (right axis)
        { label: 'Fuel', data: progression.map(d => d.fuel), borderColor: '#FF8C00', fill: false, yAxisID: 'y2' },
        { label: 'Gas', data: progression.map(d => d.gas), borderColor: '#FF4500', fill: false, yAxisID: 'y2' },
        { label: 'MCCC', data: progression.map(d => d.mccc), borderColor: '#00FFFF', fill: false, yAxisID: 'y2' },
        { label: 'ITC', data: progression.map(d => d.itc), borderColor: '#DAA520', fill: false, yAxisID: 'y2' }
      ]
    },
    options: {
      responsive: true,
      interaction: { mode: 'index', intersect: false },
      animation: { duration: 800, easing: 'easeOutQuart' },
      plugins: {
        title: {
          display: true,
          text: 'Last 31 Days – Blockchain Scoreboard 🌞',
          font: { size: 20 }
        },
        legend: { position: 'top' }
      },
      scales: {
        x: {
          title: { display: true, text: 'Date' },
          ticks: { maxRotation: 60, minRotation: 30 }
        },
        y1: {
          type: 'linear',
          position: 'left',
          title: { display: true, text: 'Activity (counts / seconds)' },
          grid: { drawOnChartArea: true }
        },
        y2: {
          type: 'linear',
          position: 'right',
          title: { display: true, text: 'Resources (MCCC, Fuel, Gas, ITC)' },
          grid: { drawOnChartArea: false }
        }
      }
    }
  });
});