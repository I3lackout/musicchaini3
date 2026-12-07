(function () {
  'use strict';

  function fmt(v, digits) {
    return Number(v || 0).toFixed(digits == null ? 9 : digits);
  }

  function tickEmbedPipeline(pipeline) {
    if (!pipeline) {
      return;
    }
    ['observe', 'learn', 'balance'].forEach(function (key) {
      var el = document.querySelector('[data-embed-pipeline="' + key + '"]');
      if (el && pipeline[key] && pipeline[key].label) {
        el.textContent = pipeline[key].label;
      }
    });
  }

  function updateEmbedFromI3ank(data) {
    if (!data) {
      return;
    }
    tickEmbedPipeline(data.pipeline);

    var ehi = document.getElementById('i3ank-embed-ehi');
    if (ehi && data.observe) {
      ehi.textContent = Math.round(data.observe.ecosystem_health_index || 0) + '%';
    }

    var patterns = document.getElementById('i3ank-embed-patterns');
    if (patterns && data.learn && Array.isArray(data.learn.patterns)) {
      patterns.textContent = String(data.learn.patterns.length);
    }

    if (data.active_policy && data.active_policy.multipliers) {
      var m = data.active_policy.multipliers;
      document.querySelectorAll('.i3ank-embed-knob').forEach(function (el) {
        var cell = el.closest('.i3ank-embed-cell');
        if (!cell) {
          return;
        }
        if (cell.classList.contains('i3ank-embed-mccc')) {
          el.textContent = 'SEC ×' + Number(m.MCCC_PER_SEC || 1).toFixed(3);
        } else if (cell.classList.contains('i3ank-embed-fuel')) {
          el.textContent = 'SEC ×' + Number(m.FUEL_PER_SEC || 1).toFixed(3);
        } else if (cell.classList.contains('i3ank-embed-gas')) {
          el.textContent = 'SEC ×' + Number(m.GAS_PER_SEC || 1).toFixed(3);
        }
      });
    }

    var recBox = document.getElementById('i3ank-embed-rec');
    var recText = document.getElementById('i3ank-embed-rec-text');
    var primary = data.balance && data.balance.primary;
    if (recBox && primary) {
      recBox.hidden = false;
      if (recText) {
        recText.innerHTML =
          (primary.action || '') +
          ' <strong>' +
          Number(primary.delta_pct || 0).toFixed(1) +
          '%</strong> on <code>' +
          (primary.target_knob || '') +
          '</code>';
      }
    } else if (recBox) {
      recBox.hidden = true;
    }
  }

  function syncTreasuryFromApi() {
    fetch('/api/musicchain/treasury-balances', { credentials: 'same-origin' })
      .then(function (r) {
        return r.ok ? r.json() : null;
      })
      .then(function (data) {
        if (!data || !data.ok) {
          return;
        }
        var itc = document.getElementById('i3ank-embed-itc');
        var mccc = document.getElementById('i3ank-embed-mccc');
        var fuel = document.getElementById('i3ank-embed-fuel');
        var gas = document.getElementById('i3ank-embed-gas');
        if (itc && data.itc != null) {
          itc.textContent = fmt(data.itc, 9);
        }
        if (mccc) {
          mccc.textContent = fmt(data.mccc);
        }
        if (fuel) {
          fuel.textContent = fmt(data.fuel);
        }
        if (gas) {
          gas.textContent = fmt(data.gas);
        }
      })
      .catch(function () {});
  }

  function pollI3ank(root) {
    var url = root.getAttribute('data-poll-url');
    if (!url) {
      return;
    }
    fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' } })
      .then(function (r) {
        return r.ok ? r.json() : null;
      })
      .then(updateEmbedFromI3ank)
      .catch(function () {});
  }

  document.addEventListener('DOMContentLoaded', function () {
    var root = document.getElementById('i3ank-balance-embed');
    if (!root) {
      return;
    }
    pollI3ank(root);
    syncTreasuryFromApi();
    window.setInterval(function () {
      pollI3ank(root);
      syncTreasuryFromApi();
    }, 45000);
  });
})();
