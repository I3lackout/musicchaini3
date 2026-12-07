(function () {
  'use strict';

  const root = document.getElementById('live313Root');
  if (!root) return;

  const refreshSec = parseFloat(root.dataset.refreshSec || '1') || 1;
  const trackListEl = document.getElementById('live313TrackList');
  const networkEl = document.getElementById('live313Network');
  const followSlotsEl = document.getElementById('live313FollowSlots');
  const followDetailEl = document.getElementById('live313FollowDetail');
  const myFollowsListEl = document.getElementById('live313MyFollowsList');
  const myFollowsMetaEl = document.getElementById('live313MyFollowsMeta');

  let followIds = [];
  let focusedTrackId = null;
  let focusedIndex = 0;
  let lastPayload = null;

  function escHtml(value) {
    return window.escapeHtml ? window.escapeHtml(value) : String(value ?? '');
  }

  /** Per-second display precision (testing): MCCC 13 · FUEL 18 · GAS 21 */
  var SEC_RATE_DECIMALS = { mccc: 13, fuel: 18, gas: 21 };
  /** Per-minute uses real micro-flow / ledger 60s accrual — tighter display scale */
  var MIN_RATE_DECIMALS = { mccc: 9, fuel: 12, gas: 15 };
  /** Per-hour extrapolated from /min (×60) — same ledger/rate sources */
  var HOUR_RATE_DECIMALS = { mccc: 8, fuel: 10, gas: 12 };

  function fmtSecRate(v, token) {
    var n = Number(v) || 0;
    var sign = n >= 0 ? '+' : '';
    var places = SEC_RATE_DECIMALS[token] || 13;
    return sign + n.toFixed(places);
  }

  function fmtSecRateUi(v) {
    var n = Number(v) || 0;
    var sign = n >= 0 ? '+' : '';
    return sign + n.toFixed(6);
  }

  function secRateTitle(t, token) {
    var microKey = token + '_per_sec_micro';
    var micro = t[microKey];
    var srcKey = 'rate_source_' + token;
    var parts = [];
    if (micro != null) parts.push('micro ' + fmtSecRate(micro, token));
    if (t[srcKey]) parts.push('src ' + t[srcKey]);
    if (t.active_sessions) parts.push(t.active_sessions + ' live');
    return parts.join(' · ');
  }

  function fmtMinRateUi(v, token) {
    var n = Number(v) || 0;
    var sign = n >= 0 ? '+' : '';
    var places = MIN_RATE_DECIMALS[token] || 9;
    return sign + n.toFixed(places);
  }

  function fmtHourRateUi(v, token) {
    var n = Number(v);
    if (!Number.isFinite(n)) n = 0;
    var sign = n >= 0 ? '+' : '';
    var places = HOUR_RATE_DECIMALS[token] || 8;
    return sign + n.toFixed(places);
  }

  function coalesceHourRate(obj, token) {
    if (!obj) return 0;
    var hourKey = token + '_per_hour';
    var minKey = token + '_per_min';
    var secKey = token + '_per_sec';
    if (obj[hourKey] != null && Number.isFinite(Number(obj[hourKey]))) {
      return Number(obj[hourKey]);
    }
    if (obj[minKey] != null && Number.isFinite(Number(obj[minKey]))) {
      return Number(obj[minKey]) * 60.0;
    }
    if (obj[secKey] != null && Number.isFinite(Number(obj[secKey]))) {
      return Number(obj[secKey]) * 3600.0;
    }
    return 0;
  }

  function hourRateTitle(t, token) {
    var parts = [];
    var srcKey = 'rate_source_' + token + '_hour';
    if (t[srcKey]) parts.push('src ' + t[srcKey]);
    var minKey = token + '_per_min';
    if (t[minKey] != null) parts.push('/m ' + fmtMinRateUi(t[minKey], token));
    return parts.join(' · ') || 'real flow per hour';
  }

  function minRateTitle(t, token) {
    var parts = [];
    var srcKey = 'rate_source_' + token + '_min';
    if (t[srcKey]) parts.push('src ' + t[srcKey]);
    var microKey = token + '_per_sec_micro';
    if (t[microKey] != null) parts.push('micro/s ' + fmtSecRate(t[microKey], token));
    return parts.join(' · ') || 'real flow per minute';
  }

  function fmtRate(v) {
    return fmtSecRateUi(v);
  }

  function fmtPressureDelta(v) {
    var n = Number(v) || 0;
    var sign = n >= 0 ? '+' : '';
    return sign + n.toFixed(8);
  }

  function rateClass(v) {
    return (Number(v) || 0) >= 0 ? 'live313-rate-pos' : 'live313-rate-neg';
  }

  function renderNetwork(net) {
    if (!net) return;
    function row(label, value, cls) {
      return '<li><span class="label">' + label + '</span><span class="value' + (cls ? ' ' + cls : '') + '">' + value + '</span></li>';
    }
    function section(title) {
      return '<li class="live313-kv-section">' + title + '</li>';
    }
    const rows = [
      section('Activity'),
      row('Active listeners', net.active_listeners),
      row('Listenings', net.total_listenings),
      row('Listeners', net.unique_listeners),
      row('Active tracks', net.active_tracks),
      row('Active sessions', net.active_sessions || 0),
      section('Chain leg (gross)'),
      row('Chain MCCC/s', fmtSecRateUi(net.chain_mccc_per_sec), rateClass(net.chain_mccc_per_sec)),
      row('Chain FUEL burn/s', fmtSecRateUi(net.chain_fuel_per_sec), 'live313-rate-pos'),
      row('Chain GAS/s', fmtSecRateUi(net.chain_gas_per_sec), rateClass(net.chain_gas_per_sec)),
      row('Chain MCCC/min', fmtMinRateUi(net.chain_mccc_per_min, 'mccc'), rateClass(net.chain_mccc_per_min)),
      row('Chain FUEL burn/min', fmtMinRateUi(net.chain_fuel_per_min, 'fuel'), 'live313-rate-pos'),
      row('Chain GAS/min', fmtMinRateUi(net.chain_gas_per_min, 'gas'), rateClass(net.chain_gas_per_min)),
      section('Top-313 net flow'),
      row('Net MCCC/s', fmtSecRateUi(net.top313_mccc_per_sec), rateClass(net.top313_mccc_per_sec)),
      row('Net FUEL/s', fmtSecRateUi(net.top313_fuel_per_sec), rateClass(net.top313_fuel_per_sec)),
      row('Net GAS/s', fmtSecRateUi(net.top313_gas_per_sec), rateClass(net.top313_gas_per_sec)),
      row('Net MCCC/min', fmtMinRateUi(net.top313_mccc_per_min, 'mccc'), rateClass(net.top313_mccc_per_min)),
      row('Net FUEL/min', fmtMinRateUi(net.top313_fuel_per_min, 'fuel'), rateClass(net.top313_fuel_per_min)),
      row('Net GAS/min', fmtMinRateUi(net.top313_gas_per_min, 'gas'), rateClass(net.top313_gas_per_min)),
      row('Net MCCC/h', fmtHourRateUi(coalesceHourRate(net, 'top313_mccc'), 'mccc'), rateClass(coalesceHourRate(net, 'top313_mccc'))),
      row('Net FUEL/h', fmtHourRateUi(coalesceHourRate(net, 'top313_fuel'), 'fuel'), rateClass(coalesceHourRate(net, 'top313_fuel'))),
      row('Net GAS/h', fmtHourRateUi(coalesceHourRate(net, 'top313_gas'), 'gas'), rateClass(coalesceHourRate(net, 'top313_gas'))),
      section('Top-313 micro (raw)'),
      row('Micro MCCC/s', fmtSecRate(net.top313_mccc_per_sec_micro, 'mccc')),
      row('Micro FUEL/s', fmtSecRate(net.top313_fuel_per_sec_micro, 'fuel')),
      row('Micro GAS/s', fmtSecRate(net.top313_gas_per_sec_micro, 'gas')),
      section('Top-313 totals'),
      row('Top-313 MCCC Σ', Number(net.chain_mccc_total || 0).toFixed(6)),
      row('Top-313 FUEL Σ', Number(net.chain_fuel_total || 0).toFixed(6)),
      row('Top-313 GAS Σ', Number(net.chain_gas_total || 0).toFixed(6)),
      section('Field'),
      row('Field State', net.field_state),
      row('Momentum', net.momentum),
      row('Heat State', net.heat_state),
    ];
    networkEl.innerHTML = rows.join('');
  }

  function applyRowGlow(rowEl, track) {
    if (typeof applyBoomGlow === 'function') {
      applyBoomGlow(rowEl, track.boom_glow || 0);
    }
  }

  function renderTracks(tracks) {
    if (!Array.isArray(tracks)) return;
    trackListEl.innerHTML = tracks.map(function (t) {
      const glowClass = 'live313-glow live313-glow-' + (t.glow_level || 1);
      const stateClass = 'live313-state-' + (t.state || 'quiet').toLowerCase();
      const followed = followIds.indexOf(t.track_id) >= 0 ? ' is-followed' : '';
      const focused = focusedTrackId === t.track_id ? ' is-focused' : '';
      const boomHeat = t.boom_heat && t.boom_heat !== 'dormant'
        ? '<span class="live313-boom-tag">' + escHtml(t.boom_heat) + '</span> ' : '';
      return (
        '<div class="live313-row' + followed + focused + '" data-track-id="' + t.track_id + '" data-index="' + (t.rank - 1) + '" data-boom-glow="' + (t.boom_glow || 0) + '">' +
        '<span class="live313-col-rank live313-rank">' + t.rank + '</span>' +
        '<span class="live313-col-thermo live313-thermo" title="TFPS field pressure composite">' + Number(t.thermo_combo_score || 0).toFixed(4) + '</span>' +
        '<span class="live313-col-track live313-title" title="' + escHtml(t.title || '') + '">' + boomHeat + escHtml(t.title || '') + '</span>' +
        '<span class="live313-col-glow ' + glowClass + '">' + escHtml(t.glow_bar || '') + '</span>' +
        '<span class="live313-col-state ' + stateClass + '">' + escHtml(t.state || '') + '</span>' +
        '<span class="live313-col-rate live313-sec-rate ' + rateClass(t.mccc_per_sec) + '" title="' + secRateTitle(t, 'mccc') + '">' + fmtSecRateUi(t.mccc_per_sec) + '</span>' +
        '<span class="live313-col-rate live313-sec-rate ' + rateClass(t.fuel_per_sec) + '" title="' + secRateTitle(t, 'fuel') + '">' + fmtSecRateUi(t.fuel_per_sec) + '</span>' +
        '<span class="live313-col-rate live313-sec-rate ' + rateClass(t.gas_per_sec) + '" title="' + secRateTitle(t, 'gas') + '">' + fmtSecRateUi(t.gas_per_sec) + '</span>' +
        '<span class="live313-col-rate live313-min-rate ' + rateClass(t.mccc_per_min) + '" title="' + minRateTitle(t, 'mccc') + '">' + fmtMinRateUi(t.mccc_per_min, 'mccc') + '</span>' +
        '<span class="live313-col-rate live313-min-rate ' + rateClass(t.fuel_per_min) + '" title="' + minRateTitle(t, 'fuel') + '">' + fmtMinRateUi(t.fuel_per_min, 'fuel') + '</span>' +
        '<span class="live313-col-rate live313-min-rate ' + rateClass(t.gas_per_min) + '" title="' + minRateTitle(t, 'gas') + '">' + fmtMinRateUi(t.gas_per_min, 'gas') + '</span>' +
        '<span class="live313-col-rate live313-hour-rate ' + rateClass(coalesceHourRate(t, 'mccc')) + '" title="' + hourRateTitle(t, 'mccc') + '">' + fmtHourRateUi(coalesceHourRate(t, 'mccc'), 'mccc') + '</span>' +
        '<span class="live313-col-rate live313-hour-rate ' + rateClass(coalesceHourRate(t, 'fuel')) + '" title="' + hourRateTitle(t, 'fuel') + '">' + fmtHourRateUi(coalesceHourRate(t, 'fuel'), 'fuel') + '</span>' +
        '<span class="live313-col-rate live313-hour-rate ' + rateClass(coalesceHourRate(t, 'gas')) + '" title="' + hourRateTitle(t, 'gas') + '">' + fmtHourRateUi(coalesceHourRate(t, 'gas'), 'gas') + '</span>' +
        '</div>'
      );
    }).join('');
    trackListEl.querySelectorAll('.live313-row').forEach(function (row) {
      var tid = parseInt(row.dataset.trackId, 10);
      var track = tracks.find(function (t) { return t.track_id === tid; });
      if (track) applyRowGlow(row, track);
    });
  }

  function renderFollowSlots() {
    followSlotsEl.innerHTML = [0, 1, 2, 3, 4].map(function (i) {
      const tid = followIds[i];
      const label = tid ? '[' + (i + 1) + '] #' + tid : '[' + (i + 1) + '] —';
      const cls = tid ? 'live313-slot' : 'live313-slot empty';
      return '<button type="button" class="' + cls + '" data-slot="' + i + '">' + label + '</button>';
    }).join('');
  }

  function renderFollowDetail(panel) {
    if (!panel || panel.error) {
      followDetailEl.innerHTML = '<p class="live313-muted">Select a track from the rankings.</p>';
      return;
    }
    const momClass = panel.momentum === 'BULLISH' ? 'live313-momentum-bullish' :
      panel.momentum === 'BEARISH' ? 'live313-momentum-bearish' : '';
    const events = (panel.last_events || []).map(function (e) {
      return '<li>' + escHtml(e) + '</li>';
    }).join('');
    const fc = panel.forecast || {};
    followDetailEl.innerHTML =
      '<h3>TRACK: ' + escHtml(panel.title) + '</h3>' +
      '<dl>' +
      '<dt>Rank</dt><dd>#' + (panel.rank || '—') + '</dd>' +
      '<dt>Thermo-combo</dt><dd>' + (panel.thermo_combo_score != null ? Number(panel.thermo_combo_score).toFixed(4) : '—') + '</dd>' +
      '<dt>Listenings</dt><dd>' + (panel.listenings != null ? panel.listenings : '—') + '</dd>' +
      '<dt>Listeners</dt><dd>' + (panel.listeners != null ? panel.listeners : '—') + '</dd>' +
      '<dt>Likes</dt><dd>' + panel.likes + '</dd>' +
      '<dt>Boosts</dt><dd>' + panel.boosts + '</dd>' +
      '<dt>MCCC Total</dt><dd>' + Number(panel.mccc_total).toFixed(4) + '</dd>' +
      '<dt>Fuel Total</dt><dd>' + Number(panel.fuel_total).toFixed(4) + '</dd>' +
      '<dt>Gas Total</dt><dd>' + Number(panel.gas_total).toFixed(4) + '</dd>' +
      '<dt>MCCC/min</dt><dd>' + fmtMinRateUi(panel.mccc_per_min, 'mccc') + '</dd>' +
      '<dt>Fuel/min</dt><dd>' + fmtMinRateUi(panel.fuel_per_min, 'fuel') + '</dd>' +
      '<dt>Gas/min</dt><dd>' + fmtMinRateUi(panel.gas_per_min, 'gas') + '</dd>' +
      '<dt>MCCC/h</dt><dd>' + fmtHourRateUi(coalesceHourRate(panel, 'mccc'), 'mccc') + '</dd>' +
      '<dt>Fuel/h</dt><dd>' + fmtHourRateUi(coalesceHourRate(panel, 'fuel'), 'fuel') + '</dd>' +
      '<dt>Gas/h</dt><dd>' + fmtHourRateUi(coalesceHourRate(panel, 'gas'), 'gas') + '</dd>' +
      '<dt>MCCC/s</dt><dd>' + fmtSecRateUi(panel.mccc_per_sec) + '</dd>' +
      '<dt>Fuel/s</dt><dd>' + fmtSecRateUi(panel.fuel_per_sec) + '</dd>' +
      '<dt>Gas/s</dt><dd>' + fmtSecRateUi(panel.gas_per_sec) + '</dd>' +
      '<dt>Pressure</dt><dd>' + panel.pressure + ' (Δ ' + fmtPressureDelta(panel.pressure_delta) + ')</dd>' +
      '<dt>Attraction</dt><dd>' + panel.attraction + '</dd>' +
      '<dt>Momentum</dt><dd class="' + momClass + '">' + panel.momentum + ' ' + (panel.momentum_arrows || '') + '</dd>' +
      '<dt>Heat</dt><dd>' + panel.heat_state + '</dd>' +
      '<dt>Crystals</dt><dd>' + panel.resonance_crystals + ' (' + panel.resonance_progress + '/103)</dd>' +
      '<dt>Boom Pressure</dt><dd>' + (panel.boom_pressure != null ? panel.boom_pressure : '—') + ' · ' + (panel.boom_heat || 'dormant') + '</dd>' +
      '<dt>Boom Glow</dt><dd>' + (panel.boom_glow != null ? Number(panel.boom_glow).toFixed(3) : '0') + '</dd>' +
      '</dl>' +
      (panel.hunter_pending_mccc ? (
        '<p class="live313-hunter-pending">Hunter pending: ' + Number(panel.hunter_pending_mccc).toFixed(6) + ' MCCC</p>'
      ) : '') +
      '<div class="live313-forecast"><strong>Forecast</strong><br>' +
      '5 min: ' + (fc['5_min'] || '—') + '<br>' +
      '30 min: ' + (fc['30_min'] || '—') + '<br>' +
      '1 hour: ' + (fc['1_hour'] || '—') + '</div>' +
      '<div class="live313-events"><strong>Last Events</strong><ul>' + events + '</ul></div>';
  }

  function renderMyFollowedTracks(items, count) {
    if (!myFollowsListEl || !myFollowsMetaEl) return;

    if (items === null || items === undefined) {
      myFollowsMetaEl.textContent = 'Log in to see your followed tracks here.';
      myFollowsListEl.innerHTML = '<p class="live313-my-empty">—</p>';
      return;
    }

    if (!items.length) {
      myFollowsMetaEl.textContent = 'No track follows yet — hunt emerging tracks from the rankings.';
      myFollowsListEl.innerHTML = '<p class="live313-my-empty">—</p>';
      return;
    }

    myFollowsMetaEl.textContent = items.length + ' followed track' + (items.length === 1 ? '' : 's') + ' · click to inspect';

    myFollowsListEl.innerHTML = items.map(function (t) {
      const glowClass = 'live313-glow live313-glow-' + (t.glow_level || 1);
      const focused = focusedTrackId === t.track_id ? ' is-focused' : '';
      const rankLabel = t.rank_display || (t.rank ? '#' + t.rank : 'OUT');
      const rankClass = t.rank ? 'live313-rank' : 'live313-rank-out';
      let hunter = '—';
      if (t.hunter_rank_gain && t.hunter_rank_gain > 0) {
        hunter = '<span class="live313-hunter-gain">+' + t.hunter_rank_gain + '</span>';
      } else if (t.hunter_pending_mccc > 0) {
        hunter = '<span class="live313-hunter-pending">' + t.hunter_pending_mccc.toFixed(6) + '</span>';
      } else if (t.hunter_entered_rank) {
        hunter = '#' + t.hunter_entered_rank;
      }
      return (
        '<div class="live313-my-row' + focused + '" data-track-id="' + t.track_id + '" data-source="my-follows" data-boom-glow="' + (t.boom_glow || 0) + '">' +
        '<span class="' + rankClass + '">' + rankLabel + '</span>' +
        '<span class="live313-title" title="' + escHtml(t.title || '') + '">' + escHtml(t.title || '') + '</span>' +
        '<span class="' + glowClass + '">' + escHtml(t.glow_bar || '') + '</span>' +
        '<span>' + hunter + '</span>' +
        '<span class="live313-sec-rate ' + rateClass(t.mccc_per_sec) + '" title="' + secRateTitle(t, 'mccc') + '">' + fmtSecRateUi(t.mccc_per_sec) + '</span>' +
        '</div>'
      );
    }).join('');
    myFollowsListEl.querySelectorAll('.live313-my-row').forEach(function (row) {
      var tid = parseInt(row.dataset.trackId, 10);
      var track = items.find(function (t) { return t.track_id === tid; });
      if (track) applyRowGlow(row, track);
    });
  }

  function pickDetailPanel(payload) {
    const panels = payload.follow_panels || [];
    if (focusedTrackId) {
      const match = panels.find(function (p) { return p.track_id === focusedTrackId; });
      if (match) return match;
    }
    return panels[0] || null;
  }

  function followQueryIds() {
    const ids = followIds.slice();
    if (focusedTrackId && ids.indexOf(focusedTrackId) < 0) {
      ids.push(focusedTrackId);
    }
    return ids;
  }

  async function poll() {
    try {
      const ids = followQueryIds();
      const qs = ids.length ? '?follow=' + ids.join(',') : '';
      const res = await fetch('/api/live-313/cache' + qs, { credentials: 'same-origin' });
      if (!res.ok) return;
      const payload = await res.json();
      lastPayload = payload;
      renderNetwork(payload.network);
      renderTracks(payload.tracks);
      renderMyFollowedTracks(payload.my_followed_tracks || [], payload.my_followed_count);
      renderFollowDetail(pickDetailPanel(payload));
    } catch (err) {
      console.warn('Live-313 poll failed', err);
    }
  }

  function toggleFollow(trackId) {
    const idx = followIds.indexOf(trackId);
    if (idx >= 0) {
      followIds.splice(idx, 1);
    } else if (followIds.length < 5) {
      followIds.push(trackId);
    } else {
      followIds[4] = trackId;
    }
    renderFollowSlots();
    poll();
  }

  trackListEl.addEventListener('click', function (ev) {
    const row = ev.target.closest('.live313-row');
    if (!row) return;
    focusedTrackId = parseInt(row.dataset.trackId, 10);
    focusedIndex = parseInt(row.dataset.index, 10) || 0;
    poll();
  });

  if (myFollowsListEl) {
    myFollowsListEl.addEventListener('click', function (ev) {
      const row = ev.target.closest('.live313-my-row');
      if (!row) return;
      focusedTrackId = parseInt(row.dataset.trackId, 10);
      poll();
    });
  }

  followSlotsEl.addEventListener('click', function (ev) {
    const btn = ev.target.closest('.live313-slot');
    if (!btn || btn.classList.contains('empty')) return;
    const slot = parseInt(btn.dataset.slot, 10);
    if (followIds[slot]) {
      focusedTrackId = followIds[slot];
      poll();
    }
  });

  document.addEventListener('keydown', function (ev) {
    if (!lastPayload || !lastPayload.tracks) return;
    const tracks = lastPayload.tracks;
    if (ev.key >= '1' && ev.key <= '5') {
      const slot = parseInt(ev.key, 10) - 1;
      if (followIds[slot]) {
        focusedTrackId = followIds[slot];
        poll();
      }
      return;
    }
    if (ev.key === 'v' || ev.key === 'V') {
      if (focusedTrackId) {
        window.location.href = '/live-313/matrix?track_id=' + focusedTrackId;
      }
      return;
    }
    if (ev.key === 'f' || ev.key === 'F') {
      if (focusedTrackId) toggleFollow(focusedTrackId);
      return;
    }
    if (ev.key === 'ArrowDown') {
      focusedIndex = Math.min(focusedIndex + 1, tracks.length - 1);
      focusedTrackId = tracks[focusedIndex].track_id;
      renderTracks(tracks);
      return;
    }
    if (ev.key === 'ArrowUp') {
      focusedIndex = Math.max(focusedIndex - 1, 0);
      focusedTrackId = tracks[focusedIndex].track_id;
      renderTracks(tracks);
    }
  });

  renderFollowSlots();
  poll();
  setInterval(poll, refreshSec * 1000);
})();
