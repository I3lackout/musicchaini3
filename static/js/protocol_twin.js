(function () {
  const baseline = window.PROTOCOL_TWIN_BASELINE || {};
  const presets = window.PROTOCOL_TWIN_PRESETS || { scenarios: [] };

  const slUsers = document.getElementById('slUsers');
  const slListen = document.getElementById('slListen');
  const slInteract = document.getElementById('slInteract');
  const slHorizon = document.getElementById('slHorizon');
  const slHolder = document.getElementById('slHolder');
  const btnSimulate = document.getElementById('btnSimulate');
  const twinResults = document.getElementById('twinResults');
  const twinMetrics = document.getElementById('twinMetrics');
  const twinChartStatus = document.getElementById('twinChartStatus');
  const twinChartEl = document.getElementById('twinChart');
  const twinLineChartEl = document.getElementById('twinLineChart');

  let barChart;
  let lineChart;

  function bindSlider(slider, output) {
    if (!slider || !output) return;
    const sync = () => { output.textContent = slider.value; };
    slider.addEventListener('input', sync);
    sync();
  }

  bindSlider(slUsers, document.getElementById('outUsers'));
  bindSlider(slListen, document.getElementById('outListen'));
  bindSlider(slInteract, document.getElementById('outInteract'));
  bindSlider(slHorizon, document.getElementById('outHorizon'));
  bindSlider(slHolder, document.getElementById('outHolder'));

  function readScenario() {
    return {
      users: parseInt(slUsers.value, 10),
      listening_minutes_per_day: parseFloat(slListen.value),
      interactions_per_user_per_day: parseFloat(slInteract.value),
      horizon_days: parseInt(slHorizon.value, 10),
      holder_itc: parseFloat(slHolder.value),
    };
  }

  function chartOptions(yLabel) {
    return {
      responsive: true,
      interaction: { mode: 'index', intersect: false },
      plugins: {
        legend: { labels: { color: '#c8cdd3' } },
      },
      scales: {
        y: {
          beginAtZero: true,
          title: { display: !!yLabel, text: yLabel || '', color: '#9aa0a6' },
          ticks: { color: '#9aa0a6' },
          grid: { color: 'rgba(255,255,255,0.06)' },
        },
        x: {
          ticks: { color: '#9aa0a6', maxRotation: 0, autoSkip: true, maxTicksLimit: 12 },
          grid: { display: false },
        },
      },
    };
  }

  function renderScenario(result) {
    if (!result || !twinResults) return;
    twinResults.hidden = false;
    const h = result.horizon || {};
    const d = result.daily || {};
    const g = result.governance || {};
    const series = result.series || {};

    twinMetrics.innerHTML = [
      { label: 'Events / day', value: Math.round(d.events || 0).toLocaleString() },
      { label: 'I3 blocks / day', value: (d.i3_blocks || 0).toFixed(3) },
      { label: 'Main blocks / horizon', value: (h.main_blocks || 0).toFixed(2) },
      { label: 'ITC minted', value: (h.itc_minted || 0).toFixed(2) },
      { label: 'Network energy', value: (result.network_energy_index || 0).toFixed(2) },
      { label: 'ITC inflation %', value: (g.inflation_percent || 0).toFixed(1) + '%' },
      { label: 'Your share after', value: (g.share_percent_after || 0).toFixed(2) + '%' },
      { label: 'Dilution', value: (g.dilution_points || 0).toFixed(2) + ' pp' },
    ].map(function (m) {
      return '<div class="twin-metric"><strong>' + m.value + '</strong><span>' + m.label + '</span></div>';
    }).join('');

    if (typeof Chart === 'undefined') {
      if (twinChartStatus) {
        twinChartStatus.hidden = false;
        twinChartStatus.textContent = 'Charts could not load (Chart.js unavailable). Metrics above are still live.';
      }
      return;
    }
    if (twinChartStatus) twinChartStatus.hidden = true;

    if (twinChartEl) {
      const labels = ['McCC', 'FUEL', 'GAS', 'ITC'];
      const values = [h.mccc || 0, h.fuel || 0, h.gas || 0, h.itc_minted || 0];
      if (barChart) barChart.destroy();
      barChart = new Chart(twinChartEl, {
        type: 'bar',
        data: {
          labels: labels,
          datasets: [{
            label: 'Horizon throughput',
            data: values,
            backgroundColor: ['#f5d76e', '#7ee8fa', '#b19cd9', '#f5a76e'],
          }],
        },
        options: chartOptions('Horizon total'),
      });
    }

    if (twinLineChartEl) {
      const lineLabels = series.labels || [];
      const itcSeries = series.itc_cumulative || [];
      const mainSeries = series.main_blocks_cumulative || [];
      if (lineChart) lineChart.destroy();
      lineChart = new Chart(twinLineChartEl, {
        type: 'line',
        data: {
          labels: lineLabels,
          datasets: [
            {
              label: 'ITC minted (cumulative)',
              data: itcSeries,
              borderColor: '#f5a76e',
              backgroundColor: 'rgba(245, 167, 110, 0.12)',
              fill: true,
              tension: 0.25,
              yAxisID: 'y',
            },
            {
              label: 'Main blocks (cumulative)',
              data: mainSeries,
              borderColor: '#7ee8fa',
              backgroundColor: 'rgba(126, 232, 250, 0.08)',
              fill: false,
              tension: 0.25,
              yAxisID: 'y1',
            },
          ],
        },
        options: {
          responsive: true,
          interaction: { mode: 'index', intersect: false },
          plugins: {
            legend: { labels: { color: '#c8cdd3' } },
          },
          scales: {
            y: {
              type: 'linear',
              position: 'left',
              beginAtZero: true,
              title: { display: true, text: 'ITC', color: '#9aa0a6' },
              ticks: { color: '#9aa0a6' },
              grid: { color: 'rgba(255,255,255,0.06)' },
            },
            y1: {
              type: 'linear',
              position: 'right',
              beginAtZero: true,
              title: { display: true, text: 'Main blocks', color: '#9aa0a6' },
              ticks: { color: '#9aa0a6' },
              grid: { drawOnChartArea: false },
            },
            x: {
              ticks: { color: '#9aa0a6', maxRotation: 0, autoSkip: true, maxTicksLimit: 12 },
              grid: { display: false },
            },
          },
        },
      });
    }
  }

  async function runSimulate(body) {
    const res = await fetch('/api/economic-history/protocol-twin/simulate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    return res.json();
  }

  function applyPresetInputs(inputs) {
    if (!inputs) return;
    slUsers.value = inputs.users;
    slListen.value = inputs.listening_minutes_per_day;
    slInteract.value = inputs.interactions_per_user_per_day;
    slHorizon.value = inputs.horizon_days;
    slHolder.value = inputs.holder_itc || 0;
    ['outUsers', 'outListen', 'outInteract', 'outHorizon', 'outHolder'].forEach(function (id, i) {
      const el = document.getElementById(id);
      const sl = [slUsers, slListen, slInteract, slHorizon, slHolder][i];
      if (el && sl) el.textContent = sl.value;
    });
  }

  if (btnSimulate) {
    btnSimulate.addEventListener('click', async function () {
      btnSimulate.disabled = true;
      btnSimulate.textContent = 'Simulating…';
      try {
        const data = await runSimulate(readScenario());
        renderScenario(data.scenario);
      } catch (err) {
        console.error(err);
      }
      btnSimulate.disabled = false;
      btnSimulate.textContent = 'Run simulation';
    });
  }

  document.querySelectorAll('.twin-preset-card').forEach(function (card) {
    card.addEventListener('click', function () {
      document.querySelectorAll('.twin-preset-card').forEach(function (c) {
        c.classList.remove('is-selected');
      });
      card.classList.add('is-selected');
      const idx = parseInt(card.getAttribute('data-preset-index'), 10);
      const row = (presets.scenarios || [])[idx];
      if (!row || !row.inputs) return;
      applyPresetInputs(row.inputs);
      renderScenario(row);
    });
  });

  const nextEpochEl = document.getElementById('nextSettlementEpoch');
  if (nextEpochEl) {
    fetch('/api/economic-history/protocol-twin/next-settlement')
      .then(function (res) { return res.json(); })
      .then(function (data) {
        const w = data.protocol_window || {};
        const e = data.expected || {};
        const g = data.governance || {};
        nextEpochEl.innerHTML =
          '<h3>Next 31-day settlement epoch #' + (data.epoch_index || '—') + '</h3>' +
          '<p>Protocol: <strong>' + (w.start || '—') + '</strong> → <strong>' + (w.end_inclusive || '—') + '</strong> · closes in ' + (data.closes_in_days || '—') + ' days</p>' +
          '<ul>' +
          '<li>Birth Certificates: ~' + (e.birth_certificates || 0) + '</li>' +
          '<li>Main Blocks: ~' + (e.main_blocks || 0) + '</li>' +
          '<li>Merkle leaves: ~' + (e.merkle_leaves || 0) + '</li>' +
          '<li>ITC minting: ~' + (e.itc_minting || 0) + '</li>' +
          '<li>Ethereum gas estimate: ' + (e.ethereum_gas_estimate || '—') + '</li>' +
          '<li>Treasury ITC growth: ~' + (g.treasury_itc_growth || e.treasury_itc_growth || 0) + '</li>' +
          '</ul>';
      })
      .catch(function () {
        nextEpochEl.querySelector('p').textContent = 'Could not load settlement projection.';
      });
  }

  async function initTwin() {
    const firstPreset = (presets.scenarios || [])[0];
    const firstCard = document.querySelector('.twin-preset-card[data-preset-index="0"]');
    if (firstPreset && firstCard) {
      firstCard.classList.add('is-selected');
      if (firstPreset.inputs) applyPresetInputs(firstPreset.inputs);
      renderScenario(firstPreset);
      return;
    }
    try {
      const data = await runSimulate(readScenario());
      if (data && data.scenario) renderScenario(data.scenario);
    } catch (err) {
      console.error(err);
      renderScenario({
        horizon: { days: 31, main_blocks: 0, itc_minted: 0, mccc: 0, fuel: 0, gas: 0 },
        daily: { events: baseline.daily_events || 0, i3_blocks: 0 },
        governance: { inflation_percent: 0, share_percent_after: 0, dilution_points: 0 },
        network_energy_index: 0,
        series: { labels: ['Day 31'], itc_cumulative: [0], main_blocks_cumulative: [0] },
      });
    }
  }

  initTwin();
})();
