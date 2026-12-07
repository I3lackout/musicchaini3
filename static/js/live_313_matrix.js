(function () {
  'use strict';

  const root = document.getElementById('matrix313Root');
  if (!root) return;

  const refreshSec = parseFloat(root.dataset.refreshSec || '1') || 1;
  let trackId = root.dataset.trackId ? parseInt(root.dataset.trackId, 10) : null;
  const seenEventIds = new Set();

  const selectEl = document.getElementById('matrix313TrackSelect');
  const headerEl = document.getElementById('matrix313TrackHeader');
  const barsEl = document.getElementById('matrix313Bars');
  const diagramEl = document.getElementById('matrix313Diagram');
  const ratesEl = document.getElementById('matrix313FlowRates');
  const streamEl = document.getElementById('matrix313Stream');
  const neuralEl = document.getElementById('matrix313Neural');
  const statusEl = document.getElementById('matrix313StatusBar');
  const rankingsEl = document.getElementById('matrix313Rankings');
  const rankMetaEl = document.getElementById('matrix313RankMeta');

  function fmtFlow(v) {
    if (v == null || v === '' || !Number.isFinite(Number(v))) return '—';
    const n = Number(v);
    const sign = n >= 0 ? '+' : '';
    return sign + n.toFixed(6);
  }

  function fmtTotal(v) {
    if (v == null || v === '' || !Number.isFinite(Number(v))) return '—';
    const n = Number(v);
    const sign = n >= 0 ? '+' : '';
    return sign + n.toFixed(4);
  }

  var HOUR_RATE_DECIMALS = { mccc: 8, fuel: 10, gas: 12 };

  function fmtHourRate(v, token) {
    if (v == null || v === '' || !Number.isFinite(Number(v))) return '—';
    const n = Number(v);
    const val = Number.isFinite(n) ? n : 0;
    const sign = val >= 0 ? '+' : '';
    const places = HOUR_RATE_DECIMALS[token] || 8;
    return sign + val.toFixed(places);
  }

  function coalesceHourRate(obj, token) {
    if (!obj) return 0;
    const hourKey = token + '_per_hour';
    const minKey = token + '_per_min';
    const secKey = token + '_per_sec';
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
    const hourKey = token + '_per_hour';
    const minKey = token + '_per_min';
    const srcKey = 'rate_source_' + token + '_hour';
    const parts = [];
    if (t[hourKey] != null) parts.push('/h ' + fmtHourRate(t[hourKey], token));
    if (t[minKey] != null) parts.push('/m ' + fmtHourRate(Number(t[minKey]) / 60, token));
    if (t[srcKey]) parts.push('src ' + t[srcKey]);
    return parts.join(' · ') || 'real flow per hour';
  }

  function flowRateTitle(t, token) {
    const secKey = token + '_per_sec';
    const microKey = token + '_per_sec_micro';
    const srcKey = 'rate_source_' + token;
    const parts = [];
    if (t[secKey] != null) parts.push('/s ' + fmtFlow(t[secKey]));
    if (t[microKey] != null) parts.push('micro ' + fmtFlow(t[microKey]));
    if (t[srcKey]) parts.push('src ' + t[srcKey]);
    return parts.join(' · ') || 'lifetime total';
  }

  function rateClass(v) {
    if (v == null || v === '' || !Number.isFinite(Number(v))) return '';
    const n = Number(v);
    if (n === 0) return '';
    return n > 0 ? 'matrix313-rate-pos' : 'matrix313-rate-neg';
  }

  function fmtModel(v, places) {
    return v != null && v !== '' && Number.isFinite(Number(v)) ? Number(v).toFixed(places) : '—';
  }

  function thermoScore(t) {
    if (t && t.thermo_combo_score != null && t.thermo_combo_score !== '' && Number.isFinite(Number(t.thermo_combo_score))) {
      return Number(t.thermo_combo_score);
    }
    const contributions = t && t.thermo_combo_components && t.thermo_combo_components.contributions;
    if (contributions) {
      const sum = Object.keys(contributions).reduce(function (acc, key) {
        return acc + (Number(contributions[key]) || 0);
      }, 0);
      if (Number.isFinite(sum)) return sum;
    }
    return null;
  }

  function fmtCount(v) {
    return v != null && v !== '' && Number.isFinite(Number(v)) ? String(Number(v)) : '—';
  }

  function escapeHtml(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, function (ch) {
      return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch];
    });
  }

  function stateClass(state) {
    return 'matrix313-state-' + String(state || 'quiet').toLowerCase();
  }

  function renderStatus(net) {
    if (!statusEl || !net) return;
    statusEl.innerHTML =
      '<span>ACTIVE <b>' + fmtCount(net.active_listeners) + '</b></span>' +
      '<span>LISTENINGS <b>' + fmtCount(net.total_listenings) + '</b></span>' +
      '<span>LISTENERS <b>' + fmtCount(net.unique_listeners) + '</b></span>' +
      '<span>SESSIONS <b>' + fmtCount(net.active_sessions) + '</b></span>' +
      '<span>TRACKS <b>' + fmtCount(net.active_tracks) + '</b></span>' +
      '<span>CHAIN MCCC/hr <b class="' + rateClass(net.chain_mccc_per_hour) + '" title="/s ' + fmtFlow(net.chain_mccc_per_sec) + '">' + fmtHourRate(net.chain_mccc_per_hour, 'mccc') + '</b></span>' +
      '<span>FUEL/hr <b class="' + rateClass(net.chain_fuel_per_hour) + '" title="/s ' + fmtFlow(net.chain_fuel_per_sec) + '">' + fmtHourRate(net.chain_fuel_per_hour, 'fuel') + '</b></span>' +
      '<span>GAS/hr <b class="' + rateClass(net.chain_gas_per_hour) + '" title="/s ' + fmtFlow(net.chain_gas_per_sec) + '">' + fmtHourRate(net.chain_gas_per_hour, 'gas') + '</b></span>' +
      '<span>FIELD <b>' + (net.field_state || '—') + '</b></span>' +
      '<span>MOMENTUM <b>' + (net.momentum || '—') + '</b></span>';
  }

  function renderRankings(tracks) {
    if (!rankingsEl) return;
    if (!Array.isArray(tracks) || !tracks.length) {
      rankingsEl.innerHTML = '<p class="matrix313-stream-hint">No track flow yet — play a track to seed the field.</p>';
      if (rankMetaEl) rankMetaEl.textContent = '';
      return;
    }
    if (rankMetaEl) {
      rankMetaEl.textContent = 'Metathermodynamic thermo-combo ranking (model score, not a wallet balance) · top ' + Math.min(tracks.length, 40) + ' · hover for rate source';
    }
    rankingsEl.innerHTML = tracks.slice(0, 40).map(function (t) {
      const sel = t.track_id === trackId ? ' is-selected' : '';
      return (
        '<button type="button" class="matrix313-rank-row' + sel + '" data-track-id="' + t.track_id + '">' +
        '<span class="matrix313-col-rank matrix313-rank-num">' + fmtCount(t.rank) + '</span>' +
        '<span class="matrix313-col-thermo" title="Metathermodynamic thermo-combo model score; not a resource balance">' + fmtModel(thermoScore(t), 3) + '</span>' +
        '<span class="matrix313-col-track matrix313-rank-title">' + escapeHtml(t.title || '') + '</span>' +
        '<span class="matrix313-col-glow matrix313-glow">' + (t.glow_bar || '') + '</span>' +
        '<span class="matrix313-col-state ' + stateClass(t.state) + '">' + (t.state || '') + '</span>' +
        '<span class="matrix313-col-rate ' + rateClass(coalesceHourRate(t, 'mccc')) + '" title="' + hourRateTitle(t, 'mccc') + '">' + fmtHourRate(coalesceHourRate(t, 'mccc'), 'mccc') + '</span>' +
        '<span class="matrix313-col-rate ' + rateClass(coalesceHourRate(t, 'fuel')) + '" title="' + hourRateTitle(t, 'fuel') + '">' + fmtHourRate(coalesceHourRate(t, 'fuel'), 'fuel') + '</span>' +
        '<span class="matrix313-col-rate ' + rateClass(coalesceHourRate(t, 'gas')) + '" title="' + hourRateTitle(t, 'gas') + '">' + fmtHourRate(coalesceHourRate(t, 'gas'), 'gas') + '</span>' +
        '<span class="matrix313-col-lstn matrix313-listeners" title="Total listenings">' + fmtCount(t.listenings) + '</span>' +
        '<span class="matrix313-col-lnr matrix313-listeners" title="Unique listeners">' + fmtCount(t.listeners) + '</span>' +
        '</button>'
      );
    }).join('');

    rankingsEl.querySelectorAll('.matrix313-rank-row').forEach(function (btn) {
      btn.addEventListener('click', function () {
        trackId = parseInt(btn.dataset.trackId, 10);
        if (selectEl) selectEl.value = String(trackId);
        const url = new URL(window.location.href);
        url.searchParams.set('track_id', trackId);
        window.history.replaceState({}, '', url);
        poll();
      });
    });
  }

  function renderPicker(tracks) {
    if (!Array.isArray(tracks) || !tracks.length) {
      selectEl.innerHTML = '<option value="">No tracks available</option>';
      return;
    }
    const current = trackId;
    selectEl.innerHTML = tracks.map(function (t) {
      const sel = t.track_id === current ? ' selected' : '';
      return '<option value="' + Number(t.track_id) + '"' + sel + '>#' + escapeHtml(t.rank) + ' ' + escapeHtml(t.title) + '</option>';
    }).join('');
    if (!trackId && tracks[0]) {
      trackId = tracks[0].track_id;
    }
  }

  function renderFlow(flow) {
    if (!flow || flow.error) {
      headerEl.textContent = flow && flow.error ? flow.error : 'No track selected';
      return;
    }
    headerEl.textContent = 'TRACK ' + (flow.rank != null ? '#' + fmtCount(flow.rank) : 'OUT') + ' · thermo ' + fmtModel(thermoScore(flow), 3) + ' (model score) — ' + (flow.title || '');

    const bars = flow.bars || {};
    barsEl.innerHTML = ['mccc', 'fuel', 'gas'].map(function (key) {
      const b = bars[key];
      if (!b) return '';
      return (
        '<div class="matrix313-bar-row">' +
        '<span class="matrix313-bar-label">' + b.label + '</span>' +
        '<span class="matrix313-bar-chars">' + b.bar + '</span>' +
        '<span class="matrix313-bar-value">' + fmtModel(b.value, 4) + '</span>' +
        '</div>'
      );
    }).join('');

    if (flow.diagram) {
      diagramEl.textContent = 'RESOURCE FLOW\n\n' + flow.diagram;
    }

    const fr = flow.flow_rates || {};
    const l = fr.listener_to_track || {};
    const c = fr.track_to_creator || {};
    const ch = fr.track_to_chain || {};
    ratesEl.innerHTML =
      '<div class="rate-line"><span>EST. LISTENER SHARE (35%)</span><span>' +
      fmtFlow(l.mccc_s) + ' MCCC/s · ' + fmtFlow(l.fuel_s) + ' FUEL/s</span></div>' +
      '<div class="rate-line"><span>EST. CREATOR SHARE (40%)</span><span>' +
      fmtFlow(c.mccc_s) + ' MCCC/s · ' + fmtFlow(c.fuel_s) + ' FUEL/s</span></div>' +
      '<div class="rate-line"><span>EST. CHAIN SHARE (25%)</span><span>' +
      fmtFlow(ch.mccc_s) + ' MCCC/s · ' + fmtFlow(ch.gas_s) + ' GAS/s</span></div>';
    const components = flow.thermo_combo_components || {};
    const contributions = components.contributions || {};
    const factorNames = {
      tfps_final: 'TFPS final', tfps_current: 'TFPS current', tfps_resonance: 'TFPS resonance',
      velocity: 'Live velocity', boom: 'Boom pressure', glow: 'Glow', neural: 'Neural activation'
    };
    const factorRows = Object.keys(factorNames).filter(function (key) {
      return Object.prototype.hasOwnProperty.call(contributions, key);
    }).map(function (key) {
      return '<div class="rate-line"><span>' + factorNames[key] + ' · ' + fmtModel(components.weights && components.weights[key], 2) + '×</span><span>' + fmtModel(contributions[key], 4) + '</span></div>';
    }).join('');
    if (factorRows) {
      ratesEl.innerHTML += '<div class="matrix313-model-note">Metathermodynamic ranking model · weighted contributions</div>' + factorRows;
    }
  }

  function appendEvents(events) {
    if (!Array.isArray(events)) return;
    const frag = document.createDocumentFragment();
    let added = 0;

    events.forEach(function (ev) {
      if (!ev.id || seenEventIds.has(ev.id)) return;
      seenEventIds.add(ev.id);
      if (seenEventIds.size > 300) {
        const iter = seenEventIds.values();
        seenEventIds.delete(iter.next().value);
      }

      const lines = ev.matrix_lines && ev.matrix_lines.length ? ev.matrix_lines : [ev.matrix_line || ev.line || '+ event'];
      lines.forEach(function (line, idx) {
        const micro = document.createElement('div');
        micro.className = 'matrix313-event is-micro is-new' + (idx === 0 ? '' : ' is-resource');
        micro.textContent = line;
        frag.appendChild(micro);
      });

      if (ev.line && (!ev.matrix_lines || ev.line.indexOf(ev.matrix_line) < 0)) {
        const detail = document.createElement('div');
        detail.className = 'matrix313-event is-detail';
        detail.textContent = ev.line;
        frag.appendChild(detail);
      }
      added += 1;
    });

    if (added) {
      streamEl.insertBefore(frag, streamEl.firstChild);
      while (streamEl.childElementCount > 160) {
        streamEl.removeChild(streamEl.lastElementChild);
      }
    }
  }

  function renderNeural(neural) {
    if (!neuralEl) return;
    if (!neural || !neural.track) {
      neuralEl.innerHTML = '<p class="matrix313-stream-hint">Neural field idle</p>';
      return;
    }
    const t = neural.track;
    const net = neural.network || {};
    const hot = (net.hot_nodes || []).slice(0, 5).map(function (n) {
      return '<li>' + n.regime + ' · ' + n.title + ' · ' + n.activation + '</li>';
    }).join('');
    neuralEl.innerHTML =
      '<dl class="matrix313-neural-dl">' +
      '<dt>Regime</dt><dd class="neural-regime-' + escapeHtml(t.regime || 'unknown') + '">' + escapeHtml(t.regime || '—') + '</dd>' +
      '<dt>Activation</dt><dd>' + fmtModel(t.activation, 4) + '</dd>' +
      '<dt>Latent P</dt><dd>' + fmtModel(t.latent_pressure, 4) + '</dd>' +
      '<dt>Ghost echo</dt><dd>' + fmtModel(t.ghost_echo, 4) + '</dd>' +
      '<dt>Phantom</dt><dd>' + fmtModel(t.phantom_pressure, 4) + '</dd>' +
      '<dt>Influence</dt><dd>in ' + fmtModel(t.influence_in, 0) + ' / out ' + (Array.isArray(t.outbound) ? t.outbound.length : '—') + '</dd>' +
      '</dl>' +
      (hot ? '<ul class="matrix313-neural-hot">' + hot + '</ul>' : '');
  }

  async function poll() {
    try {
      const qs = trackId ? '?track_id=' + trackId : '';
      const res = await fetch('/api/live-313/matrix' + qs, { credentials: 'same-origin' });
      if (!res.ok) throw new Error('Matrix request failed (' + res.status + ')');
      const payload = await res.json();
      if ((trackId ? '?track_id=' + trackId : '') !== qs) return;
      renderPicker(payload.track_picker || []);
      renderStatus(payload.network || {});
      renderRankings(payload.tracks || []);
      if (payload.track_id && !trackId) {
        trackId = payload.track_id;
      }
      renderFlow(payload.flow);
      renderNeural(payload.neural_economy);
      appendEvents(payload.events);
      root.dispatchEvent(new CustomEvent('matrix-track-loaded', { detail: payload.track_id }));
    } catch (err) {
      statusEl.textContent = 'Matrix data could not be loaded. Retrying…';
      console.warn('Matrix flow poll failed', err);
    }
  }

  selectEl.addEventListener('change', function () {
    trackId = parseInt(selectEl.value, 10);
    const url = new URL(window.location.href);
    url.searchParams.set('track_id', trackId);
    window.history.replaceState({}, '', url);
    poll();
  });

  poll();
  setInterval(poll, refreshSec * 1000);
})();
