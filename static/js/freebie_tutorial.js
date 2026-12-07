(function () {
  "use strict";

  var SESSION_SKIP_KEY = "mc_freebie_tutorial_skipped";
  var state = {
    step: 0,
    freebies: null,
    transferring: false,
    active: false,
  };

  function csrfToken() {
    return (
      document.querySelector('meta[name="csrf-token"]')?.content ||
      document.querySelector('input[name="csrf_token"]')?.value ||
      ""
    );
  }

  function overlayEl() {
    return document.getElementById("freebie-tutorial-overlay");
  }

  function dispatchClosed() {
    if (state.active) return;
    document.dispatchEvent(new CustomEvent("freebie-tutorial-closed"));
  }

  function hideOverlay() {
    var overlay = overlayEl();
    if (overlay) overlay.hidden = true;
    state.active = false;
    document.dispatchEvent(new CustomEvent("freebie-tutorial-closed"));
  }

  function sessionSkipped() {
    try {
      return sessionStorage.getItem(SESSION_SKIP_KEY) === "1";
    } catch (e) {
      return false;
    }
  }

  function markSessionSkipped() {
    try {
      sessionStorage.setItem(SESSION_SKIP_KEY, "1");
    } catch (e) {
      /* ignore */
    }
  }

  function formatFreebieLines(freebies) {
    var lines = [];
    if (!freebies) return lines;
    var mccc = parseFloat(freebies.free_mccc || 0);
    if (mccc > 0) lines.push("💎 McCC — " + mccc.toLocaleString());
    if (parseInt(freebies.free_fuel, 10) > 0) {
      lines.push("⛽ Fuel — " + parseInt(freebies.free_fuel, 10));
    }
    if (parseInt(freebies.free_gas, 10) > 0) {
      lines.push("🛢️ Gas — " + parseInt(freebies.free_gas, 10));
    }
    if (parseInt(freebies.free_pinteractions, 10) > 0) {
      lines.push("⚡ Profile interactions — " + parseInt(freebies.free_pinteractions, 10));
    }
    if (parseInt(freebies.free_tinteractions, 10) > 0) {
      lines.push("📼 Track interactions — " + parseInt(freebies.free_tinteractions, 10));
    }
    return lines;
  }

  function setProgress(step) {
    var dots = document.querySelectorAll(".freebie-tutorial-dot");
    dots.forEach(function (dot, idx) {
      dot.classList.toggle("is-active", idx === step);
    });
  }

  function clearActions() {
    var actions = document.getElementById("freebie-tutorial-actions");
    if (actions) actions.innerHTML = "";
    return actions;
  }

  function addButton(actions, label, className, onClick, disabled) {
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "freebie-tutorial-btn " + className;
    btn.textContent = label;
    btn.disabled = !!disabled;
    btn.addEventListener("click", onClick);
    actions.appendChild(btn);
    return btn;
  }

  function renderStep() {
    var overlay = overlayEl();
    if (!overlay || overlay.hidden) return;

    var title = document.getElementById("freebie-tutorial-title");
    var body = document.getElementById("freebie-tutorial-body");
    var list = document.getElementById("freebie-tutorial-list");
    var actions = clearActions();
    var lines = formatFreebieLines(state.freebies);
    var onCashPage = (window.location.pathname || "").replace(/\/+$/, "") === "/cash";

    setProgress(state.step);

    if (list) {
      list.hidden = true;
      list.innerHTML = "";
    }

    if (state.step === 0) {
      if (title) title.textContent = "🎁 Welcome — claim your free Cash!";
      if (body) {
        body.textContent =
          "Your signup pack is ready. Transfer it once from Cash into spendable McCC, Fuel, Gas, and interactions.";
      }
      addButton(actions, "Next →", "freebie-tutorial-btn-primary", function () {
        state.step = 1;
        renderStep();
      });
      addButton(actions, "Later", "freebie-tutorial-btn-ghost", function () {
        markSessionSkipped();
        hideOverlay();
      });
      return;
    }

    if (state.step === 1) {
      if (title) title.textContent = "Your signup pack";
      if (body) {
        body.textContent = "Here is what is waiting for you:";
      }
      if (list && lines.length) {
        list.hidden = false;
        lines.forEach(function (line) {
          var li = document.createElement("li");
          li.textContent = line;
          list.appendChild(li);
        });
      } else if (body) {
        body.textContent =
          "Your freebies are on Cash — transfer them into your balances with one tap.";
      }
      addButton(actions, "Next →", "freebie-tutorial-btn-primary", function () {
        state.step = 2;
        renderStep();
      });
      addButton(actions, "← Back", "freebie-tutorial-btn-ghost", function () {
        state.step = 0;
        renderStep();
      });
      return;
    }

    if (title) title.textContent = onCashPage ? "Transfer your freebies" : "Head to Cash";
    if (body) {
      body.textContent = onCashPage
        ? 'Use "Transfer My Freebies" on this page, or the button below.'
        : "Open Cash and transfer your signup pack — it only takes a moment.";
    }

    if (!onCashPage) {
      addButton(actions, "Open Cash 💰", "freebie-tutorial-btn-primary", function () {
        var cashUrl = overlay.getAttribute("data-cash-url") || "/cash/";
        window.location.href = cashUrl;
      });
    }

    addButton(
      actions,
      state.transferring ? "Transferring…" : "Transfer now 🎁",
      "freebie-tutorial-btn-secondary",
      transferNow,
      state.transferring
    );

    addButton(actions, "← Back", "freebie-tutorial-btn-ghost", function () {
      state.step = 1;
      renderStep();
    });
  }

  function openPanel() {
    var overlay = overlayEl();
    if (!overlay || sessionSkipped()) return;
    state.step = 0;
    state.active = true;
    overlay.hidden = false;
    renderStep();
  }

  function shouldShowFromPayload(data) {
    return !!(data && (data.show_tutorial || data.freebies_available));
  }

  function applyPayload(data) {
    if (!shouldShowFromPayload(data)) {
      dispatchClosed();
      return;
    }
    state.freebies = data.freebies || state.freebies || {};
    if (!sessionSkipped()) {
      openPanel();
    }
  }

  function transferNow() {
    var overlay = overlayEl();
    if (!overlay || state.transferring) return;

    var transferUrl = overlay.getAttribute("data-transfer-url");
    if (!transferUrl) return;

    state.transferring = true;
    renderStep();

    fetch(transferUrl, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrfToken(),
      },
      credentials: "same-origin",
      body: "{}",
    })
      .then(function (res) {
        return res.json().then(function (data) {
          return { ok: res.ok, data: data };
        });
      })
      .then(function (result) {
        state.transferring = false;
        if (result.ok && result.data && result.data.success) {
          var title = document.getElementById("freebie-tutorial-title");
          var body = document.getElementById("freebie-tutorial-body");
          var list = document.getElementById("freebie-tutorial-list");
          var actions = clearActions();
          if (title) title.textContent = "🎉 Freebies transferred!";
          if (body) {
            body.textContent =
              result.data.message || "Your balances are updated. Enjoy MusicChain!";
          }
          if (list) list.hidden = true;
          addButton(actions, "Done", "freebie-tutorial-btn-primary", hideOverlay);
          setTimeout(hideOverlay, 2500);
          return;
        }
        var err =
          (result.data && (result.data.error || result.data.message)) ||
          "Transfer failed. Try from Cash.";
        window.alert(err);
        renderStep();
      })
      .catch(function () {
        state.transferring = false;
        window.alert("Could not transfer freebies. Open Cash and try again.");
        renderStep();
      });
  }

  function parseInitialFreebies(overlay) {
    var raw = overlay.getAttribute("data-initial-freebies");
    if (!raw) return null;
    try {
      return JSON.parse(raw);
    } catch (e) {
      return null;
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    function boot() {
      var overlay = overlayEl();
      if (!overlay) {
        dispatchClosed();
        return;
      }

      var statusUrl = overlay.getAttribute("data-status-url");
      var showOnLoad = overlay.getAttribute("data-show-on-load") === "true";
      var initialFreebies = parseInitialFreebies(overlay);
      if (initialFreebies) {
        state.freebies = initialFreebies;
      }

      if (showOnLoad && !sessionSkipped()) {
        setTimeout(openPanel, 350);
      }

      if (!statusUrl) {
        if (!showOnLoad) dispatchClosed();
        return;
      }

      fetch(statusUrl, {
        credentials: "same-origin",
        headers: { Accept: "application/json" },
      })
        .then(function (res) {
          if (!res.ok) throw new Error("status " + res.status);
          return res.json();
        })
        .then(function (data) {
          if (shouldShowFromPayload(data)) {
            state.freebies = data.freebies || state.freebies || {};
            if (!sessionSkipped() && !state.active) {
              openPanel();
            }
            return;
          }
          if (!state.active) dispatchClosed();
        })
        .catch(function () {
          if (!state.active && !showOnLoad) dispatchClosed();
        });
    }

    document.addEventListener("continuity-restore-closed", boot, { once: true });
  });
})();
