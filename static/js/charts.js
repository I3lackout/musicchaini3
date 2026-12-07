async function fetchData(url) {
    try {
        const res = await fetch(url);
        if (!res.ok) throw new Error('Failed to fetch ' + url);
        return await res.json();
    } catch (err) {
        console.error(err);
        return [];
    }
}

// === Orange Glow Config ===
Chart.defaults.color = "#ffcc80";
Chart.defaults.borderColor = "rgba(255,140,0,0.25)";
Chart.defaults.font.family = "'Share Tech Mono', monospace";
Chart.defaults.plugins.legend.labels.color = "#ffcc80";
Chart.defaults.plugins.tooltip.backgroundColor = "rgba(0,0,0,0.85)";
Chart.defaults.plugins.tooltip.titleColor = "#ffb74d";
Chart.defaults.plugins.tooltip.bodyColor = "#ffe0b2";

const glowShadow = {
    id: "glowShadow",
    beforeDraw: chart => {
        const ctx = chart.ctx;
        ctx.save();
        ctx.shadowColor = "rgba(255,140,0,0.6)";
        ctx.shadowBlur = 15;
        ctx.shadowOffsetX = 0;
        ctx.shadowOffsetY = 0;
    },
    afterDraw: chart => chart.ctx.restore()
};

// === Reusable Builder ===
function buildChart(canvasId, data, label, valueField, usernameField = 'artistname', genreField = 'genre', redirect = false) {
    const ctx = document.getElementById(canvasId)?.getContext('2d');
    if (!ctx || !data?.length) return;

    const titles = data.map(track => track.title || track.track_title || 'Unknown');
    const values = data.map(track => track[valueField] || 0);
    const usernames = data.map(track => track[usernameField] || 'Anonymous');
    const genres = data.map(track => track[genreField] || track.genre || track.track_genre || 'None');
    const ids = data.map(track => track.id || null);

    const gradient = ctx.createLinearGradient(0, 0, 0, 400);
    gradient.addColorStop(0, "rgba(255, 170, 0, 0.9)");
    gradient.addColorStop(0.5, "rgba(255, 120, 0, 0.7)");
    gradient.addColorStop(1, "rgba(255, 80, 0, 0.4)");

    const chart = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: titles,
            datasets: [{
                label,
                data: values,
                backgroundColor: gradient,
                borderColor: 'rgba(255,180,0,0.9)',
                borderWidth: 1.5,
                hoverBackgroundColor: "rgba(255,180,0,1)",
                hoverBorderColor: "#fff",
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: {
                        label: ctx => {
                            const i = ctx.dataIndex;
                            return `${titles[i]} by ${usernames[i]} — ${ctx.raw.toFixed(2)}\nGenre: ${genres[i]}`;
                        }
                    }
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    ticks: { color: '#ffcc80', font: { size: 12 } },
                    grid: { color: 'rgba(255,140,0,0.1)' }
                },
                x: {
                    ticks: { color: '#ffcc80', font: { size: 11 } },
                    grid: { color: 'rgba(255,140,0,0.05)' }
                }
            },
            onHover: (e, el) => {
                e.native.target.style.cursor = el.length ? 'pointer' : 'default';
            },
            onClick: e => {
                if (!redirect) return;
                const point = chart.getElementsAtEventForMode(e, 'nearest', { intersect: true }, true);
                if (point.length > 0) {
                    const index = point[0].index;
                    if (ids[index]) window.location.href = `/track/${ids[index]}`;
                }
            },
            animation: {
                duration: 1000,
                easing: 'easeOutQuart'
            }
        },
        plugins: [glowShadow]
    });
}

// === Run All Charts ===
async function renderAllCharts() {
    const topScores = await fetchData('/top_tracks');
    const topPlaytime = await fetchData('/top_tracks_playtime');
    const topEngagement = await fetchData('/top_tracks_engagement');
    const topMccc = await fetchData('/top_tracks_mccc_value');

    buildChart('topTracksChart', topScores, 'Top Track Scores', 'score', 'username', 'genre', true);
    buildChart('topPlaytimeChart', topPlaytime, 'Top Playtime', 'playtime', 'artistname', 'genre', true);
    buildChart('topInteractionChart', topEngagement, 'Top Interactions', 'engagement_score', 'artistname', 'genre', true);
    buildChart('topMcccChart', topMccc, 'Top McCC~Value', 'mccc_value', 'artistname', 'genre', true);
}

renderAllCharts();