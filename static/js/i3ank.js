(function () {
  'use strict';

  function parseJsonAttr(el, name) {
    if (!el) {
      return null;
    }
    var raw = el.getAttribute(name);
    if (!raw) {
      return null;
    }
    try {
      return JSON.parse(raw);
    } catch (e) {
      return null;
    }
  }

  function fmtPct(n) {
    if (n == null || isNaN(n)) {
      return '—';
    }
    var sign = n > 0 ? '+' : '';
    return sign + Number(n).toFixed(2) + '%';
  }

  function fmtNum(n) {
    if (n == null || isNaN(n)) {
      return '—';
    }
    return Number(n).toLocaleString(undefined, { maximumFractionDigits: 2 });
  }

  function renderRadio(feed) {
    var container = document.getElementById('i3ank-radio-feed');
    if (!container || !Array.isArray(feed)) {
      return;
    }
    if (!feed.length) {
      container.innerHTML = '<p class="i3ank-muted">Listening to the chain…</p>';
      return;
    }
    container.innerHTML = feed
      .map(function (item) {
        var conf =
          item.confidence != null
            ? '<span class="i3ank-confidence">Confidence ' +
              Math.round(item.confidence * 100) +
              '%</span>'
            : '';
        return (
          '<article class="i3ank-radio-item i3ank-radio-' +
          (item.channel || 'observe') +
          '">' +
          '<h3>' +
          (item.headline || '') +
          '</h3>' +
          '<p>' +
          (item.body || '') +
          '</p>' +
          conf +
          '</article>'
        );
      })
      .join('');
  }

  function tickPipeline(pipeline) {
    if (!pipeline) {
      return;
    }
    ['observe', 'learn', 'balance'].forEach(function (key) {
      var el = document.querySelector('[data-pipeline="' + key + '"]');
      if (el && pipeline[key] && pipeline[key].label) {
        el.textContent = pipeline[key].label;
      }
    });
  }

  function updateActivePolicy(policy) {
    if (!policy || !policy.multipliers) {
      return;
    }
    var el = document.querySelector('.i3ank-active-policy');
    var m = policy.multipliers;
    var text =
      'Active knobs: McCC ×' +
      Number(m.MCCC_PER_SEC || 1).toFixed(3) +
      ', Fuel ×' +
      Number(m.FUEL_PER_SEC || 1).toFixed(3) +
      ', Gas ×' +
      Number(m.GAS_PER_SEC || 1).toFixed(3);
    if (el) {
      el.textContent = text;
    }
  }

  function renderSimulation(sim) {
    var box = document.getElementById('i3ank-sim-result');
    if (!box || !sim) {
      return;
    }
    var cur = sim.current || {};
    var proj = sim.projected || {};
    var delta = sim.delta || {};
    box.innerHTML =
      '<h3>🔮 Digital Twin — memory only (' +
      (sim.horizon_days || 31) +
      ' days)</h3>' +
      '<p class="i3ank-sim-badge">🧪 Cloned in RAM · nothing saved</p>' +
      '<p class="i3ank-sim-note">Applied ' +
      fmtPct(sim.delta_pct_applied) +
      ' on <code>' +
      (sim.knob || '') +
      '</code> · mode ' +
      (sim.mode || '') +
      '</p>' +
      '<div class="i3ank-sim-grid">' +
      '<div><span>McCC horizon</span><strong>' +
      fmtNum(cur.mccc_horizon) +
      ' → ' +
      fmtNum(proj.mccc_horizon) +
      '</strong><em>' +
      fmtPct(delta.mccc_horizon_pct) +
      '</em></div>' +
      '<div><span>Fuel horizon</span><strong>' +
      fmtNum(cur.fuel_horizon) +
      ' → ' +
      fmtNum(proj.fuel_horizon) +
      '</strong><em>' +
      fmtPct(delta.fuel_horizon_pct) +
      '</em></div>' +
      '<div><span>Gas horizon</span><strong>' +
      fmtNum(cur.gas_horizon) +
      ' → ' +
      fmtNum(proj.gas_horizon) +
      '</strong><em>' +
      fmtPct(delta.gas_horizon_pct) +
      '</em></div>' +
      '<div><span>ITC horizon</span><strong>' +
      fmtNum(cur.itc_horizon) +
      ' → ' +
      fmtNum(proj.itc_horizon) +
      '</strong><em>' +
      fmtPct(delta.itc_horizon_pct) +
      '</em></div>' +
      '</div>' +
      '<p class="i3ank-muted">' +
      (sim.explain && sim.explain.note ? sim.explain.note : '') +
      '</p>';
    box.hidden = false;
  }

  function csrfToken() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    if (meta && meta.getAttribute('content')) {
      return meta.getAttribute('content');
    }
    var input = document.querySelector('input[name="csrf_token"]');
    return input ? input.value : '';
  }

  function postJson(url, body) {
    var headers = {
      Accept: 'application/json',
      'Content-Type': 'application/json',
    };
    var token = csrfToken();
    if (token) {
      headers['X-CSRFToken'] = token;
    }
    return fetch(url, {
      method: 'POST',
      credentials: 'same-origin',
      headers: headers,
      body: JSON.stringify(body || {}),
    }).then(function (r) {
      return r.text().then(function (text) {
        var data = null;
        try {
          data = text ? JSON.parse(text) : null;
        } catch (e) {
          data = { ok: false, error: r.ok ? 'Invalid JSON response' : text.slice(0, 200) || 'Request failed' };
        }
        return { ok: r.ok, status: r.status, data: data };
      });
    });
  }

  function fetchTwinPreview(root, ctrl) {
    var embedded = parseJsonAttr(root, 'data-twin-preview');
    var simUrl = root.getAttribute('data-simulate-url');
    var defaultMode = ctrl.mode || 'adaptive';
    var defaultTrigger = ctrl.trigger || 'recommendation';
    if (embedded && embedded.mode === defaultMode && embedded.trigger === defaultTrigger) {
      return Promise.resolve({ ok: true, data: { simulation: embedded, memory_only: true } });
    }
    if (!simUrl) {
      return Promise.resolve({ ok: false, data: { error: 'Twin preview unavailable.' } });
    }
    var qs =
      '?mode=' +
      encodeURIComponent(defaultMode) +
      '&trigger=' +
      encodeURIComponent(defaultTrigger) +
      '&horizon_days=31';
    return fetch(simUrl + qs, { credentials: 'same-origin', headers: { Accept: 'application/json' } })
      .then(function (r) {
        return r.json().then(function (data) {
          return { ok: r.ok, status: r.status, data: data };
        });
      });
  }

  function updateLedger(eq) {
    if (!eq || !eq.ledger) {
      return;
    }
    (eq.ledger.rows || []).forEach(function (row) {
      var g = document.querySelector('[data-ledger-global="' + row.resource + '"]');
      var u = document.querySelector('[data-ledger-users="' + row.resource + '"]');
      var d = document.querySelector('[data-ledger-diff="' + row.resource + '"]');
      if (g && row.global_fmt) {
        g.textContent = row.global_fmt;
      }
      if (u && row.all_users_fmt) {
        u.textContent = row.all_users_fmt;
      }
      if (d && row.difference_fmt) {
        d.textContent = row.difference_fmt;
      }
    });
    var integrity = eq.economy_integrity;
    if (integrity && integrity.highlight) {
      var diffEl = document.getElementById('i3ank-integrity-diff');
      var statusEl = document.getElementById('i3ank-integrity-status');
      if (diffEl) {
        diffEl.textContent = integrity.highlight.difference_fmt + ' McCC';
      }
      if (statusEl) {
        statusEl.textContent = (integrity.emoji || '') + ' ' + (integrity.label || '');
      }
    }
  }

  function getControls(root) {
    return {
      mode: (document.getElementById('i3ank-mode-select') || {}).value || 'adaptive',
      trigger: (document.getElementById('i3ank-trigger-select') || {}).value || 'recommendation',
      recommendation: parseJsonAttr(root, 'data-recommendation'),
    };
  }

  function bindActions(root) {
    var simBtn = document.getElementById('i3ank-simulate-btn');
    var applyBtn = document.getElementById('i3ank-apply-btn');
    var simUrl = root.getAttribute('data-simulate-url');
    var applyUrl = root.getAttribute('data-apply-url');
    var isAdmin = root.getAttribute('data-is-admin') === 'true';

    if (simBtn) {
      simBtn.addEventListener('click', function () {
        var ctrl = getControls(root);
        simBtn.disabled = true;
        simBtn.textContent = 'Cloning twin…';
        fetchTwinPreview(root, ctrl)
          .then(function (res) {
            if (res.ok && res.data && res.data.simulation) {
              renderSimulation(res.data.simulation);
              root.setAttribute('data-twin-preview', JSON.stringify(res.data.simulation));
            } else {
              var err =
                (res.data && (res.data.error || res.data.message)) ||
                ('Twin preview failed (HTTP ' + (res.status || '?') + ').');
              var box = document.getElementById('i3ank-sim-result');
              if (box) {
                box.innerHTML = '<p class="i3ank-error">' + err + '</p>';
                box.hidden = false;
              }
            }
          })
          .catch(function () {
            var box = document.getElementById('i3ank-sim-result');
            if (box) {
              box.innerHTML = '<p class="i3ank-error">Network error during twin preview.</p>';
              box.hidden = false;
            }
          })
          .finally(function () {
            simBtn.disabled = false;
            simBtn.textContent = 'Digital Twin (memory only)';
          });
      });
    }

    if (applyBtn && applyUrl && isAdmin) {
      applyBtn.addEventListener('click', function () {
        if (!window.confirm('Apply this policy to global SEC rate parameters? User balances are not modified.')) {
          return;
        }
        var ctrl = getControls(root);
        applyBtn.disabled = true;
        var status = document.getElementById('i3ank-apply-status');
        postJson(applyUrl, {
          recommendation: ctrl.recommendation,
          mode: ctrl.mode,
          trigger: ctrl.trigger,
        })
          .then(function (res) {
            if (status) {
              status.hidden = false;
              if (res.ok && res.data && res.data.ok) {
                status.className = 'i3ank-apply-status i3ank-apply-ok';
                status.textContent = res.data.message || 'Policy applied.';
                if (res.data.policy && res.data.policy.multipliers) {
                  updateActivePolicy({ multipliers: res.data.policy.multipliers });
                }
                window.setTimeout(function () {
                  window.location.reload();
                }, 1200);
              } else {
                status.className = 'i3ank-apply-status i3ank-apply-err';
                status.textContent = (res.data && res.data.error) || 'Apply failed.';
              }
            }
          })
          .catch(function () {
            if (status) {
              status.hidden = false;
              status.className = 'i3ank-apply-status i3ank-apply-err';
              status.textContent = 'Network error during apply.';
            }
          })
          .finally(function () {
            applyBtn.disabled = false;
          });
      });
    }

    document.querySelectorAll('.i3ank-approve-btn').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var id = btn.getAttribute('data-policy-id');
        if (!id) {
          return;
        }
        postJson('/api/i3ank/policies/' + id + '/approve', {})
          .then(function (res) {
            if (res.ok && res.data && res.data.ok) {
              window.location.reload();
            } else {
              window.alert((res.data && res.data.error) || 'Approve failed.');
            }
          })
          .catch(function () {
            window.alert('Network error during approve.');
          });
      });
    });
  }

  function poll(root) {
    var url = root.getAttribute('data-poll-url');
    if (!url) {
      return;
    }
    fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' } })
      .then(function (r) {
        return r.ok ? r.json() : null;
      })
      .then(function (data) {
        if (!data) {
          return;
        }
        renderRadio(data.radio);
        tickPipeline(data.pipeline);
        if (data.active_policy) {
          updateActivePolicy(data.active_policy);
        }
        if (data.balance_equivalence) {
          updateLedger(data.balance_equivalence);
        }
        if (data.twin_preview) {
          root.setAttribute('data-twin-preview', JSON.stringify(data.twin_preview));
        }
      })
      .catch(function () {});
  }

  document.addEventListener('DOMContentLoaded', function () {
    var root = document.getElementById('i3ank-root');
    if (!root) {
      return;
    }
    bindActions(root);
    var preview = parseJsonAttr(root, 'data-twin-preview');
    if (preview) {
      renderSimulation(preview);
    }
    poll(root);
    window.setInterval(function () {
      poll(root);
    }, 45000);
  });
})();
