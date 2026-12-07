(function () {
  'use strict';

  const root = document.getElementById('chronicleRoot');
  if (!root) return;

  const pagesEl = document.getElementById('chroniclePages');
  const eventsEl = document.getElementById('chronicleEvents');
  const passportEl = document.getElementById('chroniclePassport');
  const historyEl = document.getElementById('chronicleTrackHistory');
  const monthlyEl = document.getElementById('chronicleMonthly');
  const formulaEl = document.getElementById('chronicleMonthlyFormula');
  const trackInput = document.getElementById('chronicleTrackInput');
  const trackBtn = document.getElementById('chronicleTrackBtn');

  function esc(s) {
    return String(s ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');
  }

  function fmtTime(iso) {
    if (!iso) return '—';
    try {
      return new Date(iso).toLocaleString();
    } catch (_) {
      return iso;
    }
  }

  async function fetchJson(url) {
    const res = await fetch(url, { credentials: 'same-origin' });
    if (!res.ok) throw new Error('HTTP ' + res.status);
    return res.json();
  }

  function renderEvent(ev) {
    const type = ev.event_type || 'event';
    const cls = 'chronicle-event-' + type;
    let body = '';
    if (type === 'enter') {
      body = 'Track #' + ev.track_id + ' (' + esc(ev.title) + ') entered Matrix at rank #' + ev.rank;
    } else if (type === 'leave') {
      body = 'Track #' + ev.track_id + ' (' + esc(ev.title) + ') left Matrix (was #' + (ev.prev_rank || '?') + ')';
    } else if (type === 'rank_change') {
      const d = ev.rank_delta > 0 ? '↑ +' + ev.rank_delta : '↓ ' + ev.rank_delta;
      body = 'Track #' + ev.track_id + ' ' + d + ' → #' + ev.rank + ' (was #' + ev.prev_rank + ')';
    } else {
      body = type + ' #' + ev.track_id;
    }
    const reasons = ev.payload && ev.payload.reasons;
    let reasonHtml = '';
    if (reasons && Object.keys(reasons).length) {
      reasonHtml = '<div class="chronicle-event-reasons">' +
        Object.entries(reasons).map(function (kv) {
          return '+' + kv[1] + ' ' + esc(kv[0]);
        }).join(' · ') + '</div>';
    }
    return '<div class="chronicle-event ' + cls + '" data-track-id="' + ev.track_id + '">' +
      '<div class="chronicle-event-time">' + esc(fmtTime(ev.event_at)) + '</div>' +
      '<div>' + body + '</div>' + reasonHtml + '</div>';
  }

  function renderPassport(p, title) {
    if (!p) {
      passportEl.textContent = 'No passport data yet — Chronicle captures on membership change or hourly.';
      return;
    }
    passportEl.textContent =
      '─────────────────────\n' +
      'Track Passport\n' +
      '─────────────────────\n' +
      (title || 'Track #' + p.track_id) + '\n\n' +
      'Highest Rank: #' + (p.highest_rank ?? '—') + '\n' +
      'Lowest Rank: #' + (p.lowest_rank ?? '—') + '\n' +
      'Days inside Matrix: ' + (p.days_in_matrix ?? 0) + '\n' +
      'Entries: ' + (p.entry_count ?? 0) + '\n' +
      'Longest streak: ' + (p.longest_streak_days ?? 0) + ' pages\n' +
      'Fastest climb: +' + (p.fastest_climb ?? 0) + ' places\n' +
      'Largest drop: -' + (p.largest_drop ?? 0) + ' places\n' +
      'Current trend: ' + (p.trend_arrow || '→') + ' ' + (p.current_trend || 'flat') + '\n' +
      (p.in_matrix ? 'Currently in Matrix at #' + p.current_rank : 'Currently outside Matrix');
  }

  function renderHistory(history) {
    if (!history || !history.length) {
      historyEl.innerHTML = '<p class="chronicle-muted">No page history yet.</p>';
      return;
    }
    historyEl.innerHTML = history.map(function (step) {
      let delta = '';
      if (step.rank_delta != null && step.rank_delta !== 0) {
        const cls = step.rank_delta > 0 ? 'chronicle-history-up' : 'chronicle-history-down';
        const sign = step.rank_delta > 0 ? '↑ +' + step.rank_delta : '↓ ' + step.rank_delta;
        delta = ' <span class="' + cls + '">' + sign + '</span>';
      }
      return '<div class="chronicle-history-step">Page #' + step.page_number +
        ' · Rank #' + step.rank + delta + '</div>';
    }).join('');
  }

  async function loadPages() {
    const data = await fetchJson('/api/live-313/chronicle/pages?limit=30');
    const pages = data.pages || [];
    if (!pages.length) {
      pagesEl.textContent = 'No Chronicle pages yet. First capture runs on next Matrix membership change or hourly tick.';
      return;
    }
    pagesEl.innerHTML = pages.map(function (p) {
      return '<div class="chronicle-page-row" data-page="' + p.page_number + '">' +
        '<span>Page #' + p.page_number + '</span>' +
        '<span>' + esc(fmtTime(p.captured_at)) + '</span>' +
        '</div>';
    }).join('');
    pagesEl.querySelectorAll('.chronicle-page-row').forEach(function (row) {
      row.addEventListener('click', function () {
        loadPageDetail(row.getAttribute('data-page'));
      });
    });
  }

  async function loadPageDetail(pageNumber) {
    const detail = await fetchJson('/api/live-313/chronicle/page/' + pageNumber);
    const top = (detail.entries || []).slice(0, 8);
  pagesEl.innerHTML = '<div class="chronicle-page-detail">' +
      '<strong>Page #' + detail.page_number + '</strong> · ' + esc(fmtTime(detail.captured_at)) +
      '<div>' + top.map(function (e) {
        return '#' + e.rank + ' ' + esc(e.title);
      }).join('<br>') + ((detail.entries || []).length > 8 ? '<br>…' : '') + '</div>' +
      '<button type="button" id="chronicleBackPages">← All pages</button></div>';
    document.getElementById('chronicleBackPages').addEventListener('click', loadPages);
  }

  async function loadEvents() {
    const data = await fetchJson('/api/live-313/chronicle/events?limit=40');
    const events = data.events || [];
    if (!events.length) {
      eventsEl.textContent = 'No events logged yet.';
      return;
    }
    eventsEl.innerHTML = events.map(renderEvent).join('');
    eventsEl.querySelectorAll('.chronicle-event').forEach(function (el) {
      el.addEventListener('click', function () {
        loadTrack(el.getAttribute('data-track-id'));
      });
    });
  }

  async function loadTrack(trackId) {
    if (!trackId) return;
    trackInput.value = trackId;
    const data = await fetchJson('/api/live-313/chronicle/track/' + trackId);
    renderPassport(data.passport, data.title);
    renderHistory(data.history);
  }

  async function loadMonthly() {
    const data = await fetchJson('/api/live-313/chronicle/monthly');
    formulaEl.textContent = data.formula || '';
    const tracks = data.tracks || [];
    if (!tracks.length) {
      monthlyEl.textContent = 'Monthly Matrix needs Chronicle pages in this month.';
      return;
    }
    monthlyEl.innerHTML = '<div class="chronicle-monthly-row chronicle-monthly-head">' +
      '<span>#</span><span>Track</span><span>Score</span><span>Avg</span></div>' +
      tracks.slice(0, 25).map(function (t) {
        return '<div class="chronicle-monthly-row">' +
          '<span>' + t.rank + '</span>' +
          '<span>' + esc(t.title) + '</span>' +
          '<span>' + (t.monthly_score != null ? t.monthly_score.toFixed(4) : '—') + '</span>' +
          '<span>#' + (t.avg_rank != null ? t.avg_rank.toFixed(1) : '—') + '</span>' +
          '</div>';
      }).join('');
  }

  if (trackBtn) {
    trackBtn.addEventListener('click', function () {
      loadTrack(trackInput.value);
    });
  }

  const initialTrack = root.getAttribute('data-track-id');
  if (initialTrack) loadTrack(initialTrack);

  Promise.all([loadPages(), loadEvents(), loadMonthly()]).catch(function (err) {
    console.error(err);
    pagesEl.textContent = 'Chronicle load failed.';
  });
})();
