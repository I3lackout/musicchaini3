(function () {
  'use strict';

  const chartConfigs = {
    progressChart: {
      url: '/effectificienty/data',
      fullUrl: '/effectificienty/data/full',
      label: 'Effectificienty (composite / day)',
      yTitle: 'Composite score',
      borderColor: 'rgb(0, 255, 255)',
      pointColor: 'cyan',
      legendColor: 'cyan',
      emoji: '⚡',
      period: 'Last 31 days',
    },
    effectivCanvas: {
      url: '/effectivity/data',
      fullUrl: '/effectivity/data/full',
      label: 'Effectivity (engagement / day)',
      yTitle: 'Engagement index',
      borderColor: 'rgb(255, 170, 0)',
      pointColor: 'orange',
      legendColor: 'orange',
      emoji: '🎯',
      period: 'Last 31 days',
    },
    efficientCanvas: {
      url: '/efficienz/data',
      fullUrl: '/efficienz/data/full',
      label: 'Efficienz (resources / hour)',
      yTitle: 'Yield per hour',
      borderColor: 'rgb(144, 238, 144)',
      pointColor: 'lightgreen',
      legendColor: 'lightgreen',
      emoji: '🔋',
      period: 'Last 31 days',
    },
  };

  // Track chart instances so we can destroy + rebuild on expand
  const chartInstances = {};

  function showCanvasMessage(canvas, message) {
    if (!canvas) return;
    // Remove any previous status message
    const prev = canvas.parentElement.querySelector('.effectificienty-chart-status');
    if (prev) prev.remove();
    const p = document.createElement('p');
    p.className = 'metric effectificienty-chart-status';
    p.textContent = message;
    canvas.insertAdjacentElement('afterend', p);
  }

  function buildChart(canvas, config, data) {
    // Destroy old instance if any
    if (chartInstances[canvas.id]) {
      chartInstances[canvas.id].destroy();
    }
    chartInstances[canvas.id] = new Chart(canvas, {
      type: 'line',
      data: {
        labels: data.map((item) => item.timestamp),
        datasets: [
          {
            label: `${config.emoji} ${config.label}`,
            data: data.map((item) => item.score),
            fill: false,
            borderColor: config.borderColor,
            tension: 0.1,
            pointRadius: 4,
            pointHoverRadius: 7,
            pointBackgroundColor: config.pointColor,
            pointBorderColor: config.pointColor,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: true,
        plugins: {
          legend: {
            labels: {
              color: config.legendColor,
              font: { size: 15 },
            },
          },
          tooltip: {
            callbacks: {
              label(context) {
                const value = context.parsed.y ?? 0;
                return `${config.emoji} ${Number(value).toFixed(6)}`;
              },
            },
          },
        },
        scales: {
          x: {
            title: {
              display: true,
              text: 'Date',
              color: config.legendColor,
              font: { size: 14 },
            },
            ticks: { color: config.legendColor, font: { size: 12 }, maxRotation: 45 },
          },
          y: {
            title: {
              display: true,
              text: config.yTitle,
              color: config.legendColor,
              font: { size: 14 },
            },
            ticks: { color: config.legendColor, font: { size: 12 } },
          },
        },
      },
    });
  }

  function injectExpandButton(canvas, config) {
    // Avoid duplicate buttons
    if (canvas.parentElement.querySelector('.effectificienty-expand-btn')) return;

    const btn = document.createElement('button');
    btn.className = 'effectificienty-expand-btn';
    btn.textContent = `${config.emoji} Show full history`;
    btn.setAttribute('type', 'button');
    btn.dataset.expanded = 'false';
    btn.style.cssText =
      'display:block;margin:.6rem auto 0;padding:.35rem .9rem;' +
      'background:transparent;border:1px solid ' + config.borderColor + ';' +
      'color:' + config.legendColor + ';border-radius:6px;cursor:pointer;font-size:.85rem;';

    btn.addEventListener('click', function () {
      const isExpanded = btn.dataset.expanded === 'true';
      if (isExpanded) {
        // Collapse back to 31-day view
        btn.textContent = `${config.emoji} Show full history`;
        btn.dataset.expanded = 'false';
        renderChart(canvas.id, config, false);
      } else {
        // Expand to full history
        btn.textContent = `${config.emoji} Show last 31 days`;
        btn.dataset.expanded = 'true';
        renderChart(canvas.id, config, true);
      }
    });

    canvas.insertAdjacentElement('afterend', btn);
  }

  function applyChartData(canvas, config, data, useFull) {
    const prev = canvas.parentElement.querySelector('.effectificienty-chart-status');
    if (prev) prev.remove();

    if (!Array.isArray(data) || data.length === 0) {
      showCanvasMessage(
        canvas,
        `${config.emoji} No ${config.label.toLowerCase()} history yet — check back after your first active day.`,
      );
      return;
    }

    buildChart(canvas, config, data);

    // Inject expand button only on first (non-full) render
    if (!useFull) {
      injectExpandButton(canvas, config);
    }
  }

  function renderChart(canvasId, config, useFull) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;

    if (typeof Chart === 'undefined') {
      showCanvasMessage(canvas, '⚠️ Chart library failed to load. Refresh the page.');
      return;
    }

    const bootstrap =
      typeof window !== 'undefined' &&
      window.__EFFECTIFICIENTY_BOOTSTRAP__ &&
      window.__EFFECTIFICIENTY_BOOTSTRAP__[canvasId];
    const bootstrapSeries = bootstrap
      ? bootstrap[useFull ? 'full' : 'days31']
      : null;
    if (Array.isArray(bootstrapSeries) && bootstrapSeries.length > 0) {
      applyChartData(canvas, config, bootstrapSeries, useFull);
      return;
    }

    const url = useFull ? config.fullUrl : config.url;

    fetch(url, {
      credentials: 'same-origin',
      headers: { Accept: 'application/json' },
    })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((data) => {
        applyChartData(canvas, config, data, useFull);
      })
      .catch((err) => {
        console.error(`[effectificienty] ${canvasId}:`, err);
        if (Array.isArray(bootstrapSeries)) {
          applyChartData(canvas, config, bootstrapSeries, useFull);
          return;
        }
        showCanvasMessage(
          canvas,
          `${config.emoji} Could not load chart data — please try again later.`,
        );
      });
  }

  function initCharts() {
    Object.entries(chartConfigs).forEach(([canvasId, config]) => {
      renderChart(canvasId, config, false);
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initCharts);
  } else {
    initCharts();
  }
})();
