// Global chart references
window.charts = window.charts || {};

function renderBlockchainCharts(data) {
  if (!data) return;
  const globalData = data.global_chart_json;
  const chainData = data.chain_chart_json;
  const blocks = data.blocks || [];

  if (!globalData || !chainData) return;

  // ---------- Global Progression Chart ----------
  const globalCtx = document.getElementById('globalProgressionChart')?.getContext('2d');
  if (globalCtx) {
    if (window.charts.globalProgressionChart) window.charts.globalProgressionChart.destroy();

    window.charts.globalProgressionChart = new Chart(globalCtx, {
      type: 'line',
      data: {
        labels: globalData.labels,
        datasets: [
          { label: '🎧 Listenings', data: globalData.listenings, borderColor: '#1e90ff', fill: true, tension: 0.3 },
          { label: '▶️ Playtime (day[s])', data: (globalData.playtime || []).map(p => p/86400), borderColor: '#f9f871', fill: true, tension: 0.3 },
          { label: '💖 Likes', data: globalData.likes, borderColor: '#ff6384', fill: true, tension: 0.3 },
          { label: '🔋 Boosts', data: globalData.boosts, borderColor: '#ff00ff', fill: true, tension: 0.3 },
          { label: '👀 Track Follows', data: globalData.track_follows, borderColor: '#ff0000ff', fill: true, tension: 0.3 },
          { label: '⬇️ Downloads', data: globalData.downloads, borderColor: '#ae00ff', fill: true, tension: 0.3 },
          { label: '💬 Comments', data: globalData.comments, borderColor: '#ce7dc7', fill: true, tension: 0.3 },

          // === Resources ===
          { label: '💎 MCCC', data: globalData.mccc_all, borderColor: '#00ffff', backgroundColor: 'rgba(0,255,255,0.1)', fill: true, tension: 0.3, yAxisID: 'y1' },
          { label: '⛽ Fuel', data: globalData.fuel_all, borderColor: '#ffa500', backgroundColor: 'rgba(255,165,0,0.1)', fill: true, tension: 0.3, yAxisID: 'y1' },
          { label: '🛢️ Gas', data: globalData.gas_all, borderColor: '#ff4500', backgroundColor: 'rgba(255,69,0,0.1)', fill: true, tension: 0.3, yAxisID: 'y1' }
        ]
      },
      options: {
        animation: false,
        responsive: true,
        scales: {
          y: { beginAtZero: true },   // main stats
          y1: { 
            beginAtZero: true,
            position: 'right',
            grid: { drawOnChartArea: false }
          }
        }
      }
    });
  }

  // ---------- Chain ROI Chart ----------
  const chainCtx = document.getElementById('chainProgressionChart')?.getContext('2d');
  if (chainCtx) {
    if (window.charts.chainProgressionChart) window.charts.chainProgressionChart.destroy();

    const pointColors = (chainData.roi_all || []).map(val => val > 1 ? 'green' : 'red');

    window.charts.chainProgressionChart = new Chart(chainCtx, {
      type: 'line',
      data: {
        labels: chainData.labels,
        datasets: [{
          label: '🪙 ROI',
          data: chainData.roi_all,
          borderColor: '#9400D3',
          backgroundColor: 'rgba(148,0,211,0.2)',
          fill: true,
          tension: 0.3,
          pointBackgroundColor: pointColors,
          pointRadius: 6,
          pointHoverRadius: 8
        }]
      },
      options: {
        animation: false,
        responsive: true,
        plugins: { legend: { display: true } },
        scales: { y: { beginAtZero: true } }
      }
    });
  }

  // ---------- Global Resources Chart ----------
  const resourcesCtx = document.getElementById('globalResourcesChart')?.getContext('2d');
  if (resourcesCtx) {
    if (window.charts.globalResourcesChart) window.charts.globalResourcesChart.destroy();

    window.charts.globalResourcesChart = new Chart(resourcesCtx, {
      type: 'line',
      data: {
        labels: globalData.labels,
        datasets: [
          // MCCC
          { label: '💎 MCCC (Listener)', data: globalData.mccc_listener, borderColor: '#1e90ff', fill: false, tension: 0.3 },
          { label: '💎 MCCC (Creator)', data: globalData.mccc_creator, borderColor: '#32cd32', fill: false, tension: 0.3 },
          { label: '💎 MCCC (Chain)', data: globalData.mccc_chain, borderColor: '#800080', fill: false, tension: 0.3 },

          // Fuel
          { label: '⛽ Fuel (Listener)', data: globalData.fuel_listener, borderColor: '#ffa500', fill: false, tension: 0.3 },
          { label: '⛽ Fuel (Creator)', data: globalData.fuel_creator, borderColor: '#ff8c00', fill: false, tension: 0.3 },
          { label: '⛽ Fuel (Chain)', data: globalData.fuel_chain, borderColor: '#e67300', fill: false, tension: 0.3 },

          // Gas
          { label: '🛢️ Gas (Listener)', data: globalData.gas_listener, borderColor: '#ff4500', fill: false, tension: 0.3 },
          { label: '🛢️ Gas (Creator)', data: globalData.gas_creator, borderColor: '#dc143c', fill: false, tension: 0.3 },
          { label: '🛢️ Gas (Chain)', data: globalData.gas_chain, borderColor: '#b22222', fill: false, tension: 0.3 }
        ]
      },
      options: {
        animation: false,
        responsive: true,
        plugins: { legend: { position: 'bottom' } },
        scales: {
          y: { beginAtZero: false, title: { display: true, text: 'Resource Amount' } }
        }
      }
    });
  }

  // ---------- Per-Track Charts (if any exist in DOM) ----------
  blocks.forEach(block => {
    const canvas = document.getElementById('trackChart' + block.id)?.getContext('2d');
    if (!canvas) return;

    if (window.charts['trackChart' + block.id]) window.charts['trackChart' + block.id].destroy();

    const p = block.progression || {
      labels: [],
      listenings: [],
      playtime: [],
      likes: [],
      boosts: [],
      track_follows: [],
      downloads: [],
      comments: [],
      mccc_listener: [],
      mccc_creator: [],
      mccc_chain: [],
      fuel_listener: [],
      fuel_creator: [],
      fuel_chain: [],
      gas_listener: [],
      gas_creator: [],
      gas_chain: [],
      roi_all: []
    };

    window.charts['trackChart' + block.id] = new Chart(canvas, {
      type: 'line',
      data: {
        labels: p.labels,
        datasets: [
          { label: '🎧 Listenings', data: p.listenings, borderColor: '#1e90ff', fill: true, tension: 0.3 },
          { label: '▶️ Playtime (sec)', data: p.playtime, borderColor: '#f9f871', fill: true, tension: 0.3 },
          { label: '💖 Likes', data: p.likes, borderColor: '#ff6384', fill: true, tension: 0.3 },
          { label: '🔋 Boosts', data: p.boosts, borderColor: '#ff00ff', fill: true, tension: 0.3 },
          { label: '👀 Track Follows', data: p.track_follows, borderColor: '#ff0000ff', fill: true, tension: 0.3 },
          { label: '⬇️ Downloads', data: p.downloads, borderColor: '#ae00ff', fill: true, tension: 0.3 },
          { label: '💬 Comments', data: p.comments, borderColor: '#ce7dc7', fill: true, tension: 0.3 },

          // Resources per role
          { label: '💎 MCCC (Listener)', data: p.mccc_listener, borderColor: '#1e90ff', fill: false, tension: 0.3, yAxisID: 'y1' },
          { label: '💎 MCCC (Creator)', data: p.mccc_creator, borderColor: '#32cd32', fill: false, tension: 0.3, yAxisID: 'y1' },
          { label: '💎 MCCC (Chain)', data: p.mccc_chain, borderColor: '#800080', fill: false, tension: 0.3, yAxisID: 'y1' },

          { label: '⛽ Fuel (Listener)', data: p.fuel_listener, borderColor: '#ffa500', fill: false, tension: 0.3, yAxisID: 'y1' },
          { label: '⛽ Fuel (Creator)', data: p.fuel_creator, borderColor: '#ff8c00', fill: false, tension: 0.3, yAxisID: 'y1' },
          { label: '⛽ Fuel (Chain)', data: p.fuel_chain, borderColor: '#e67300', fill: false, tension: 0.3, yAxisID: 'y1' },

          { label: '🛢️ Gas (Listener)', data: p.gas_listener, borderColor: '#ff4500', fill: false, tension: 0.3, yAxisID: 'y1' },
          { label: '🛢️ Gas (Creator)', data: p.gas_creator, borderColor: '#dc143c', fill: false, tension: 0.3, yAxisID: 'y1' },
          { label: '🛢️ Gas (Chain)', data: p.gas_chain, borderColor: '#b22222', fill: false, tension: 0.3, yAxisID: 'y1' },

          { label: '📈 ROI', data: p.roi_all, borderColor: '#9400D3', fill: false, tension: 0.3, yAxisID: 'y1' }
        ]
      },
      options: {
        animation: false,
        responsive: true,
        scales: {
          y: { type: 'linear', position: 'left', beginAtZero: true },
          y1: { type: 'linear', position: 'right', beginAtZero: true, grid: { drawOnChartArea: false } }
        }
      }
    });
  });
}

document.addEventListener('DOMContentLoaded', () => {
  // Toggle Genesis Block visibility
  window.toggleGenesis = function() {
    const container = document.getElementById("genesisBlocksContainer");
    if (container) {
      container.style.display = container.style.display === "none" ? "block" : "none";
    }
  };

  // Immediate rendering if template provided precalculated chart JSON (no lazy fetch delay)
  const initialDataEl = document.getElementById("tb-initial-chart-data");
  if (initialDataEl && initialDataEl.textContent) {
    try {
      const data = JSON.parse(initialDataEl.textContent);
      if (data && data.global_chart_json && data.chain_chart_json) {
        renderBlockchainCharts(data);
        return;
      }
    } catch (e) {
      console.warn("Failed to parse inline chart data, falling back to fetch:", e);
    }
  }

  // Fallback to fetch
  fetch('/track-blockchain-data')
    .then(res => res.json())
    .then(data => renderBlockchainCharts(data))
    .catch(err => console.error("Error loading track blockchain chart data:", err));
});
