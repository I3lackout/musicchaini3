/**
 * Session economics panel for /live_session/ hub (no viewer join required).
 */
(function () {
  "use strict";

  function formatNum(value, digits = 6) {
    const n = Number(value);
    if (!Number.isFinite(n)) return "0.000000";
    return n.toFixed(digits);
  }

  function formatDuration(totalSeconds) {
    const secs = Math.max(0, Math.floor(Number(totalSeconds) || 0));
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${m}:${String(s).padStart(2, "0")}`;
  }

  function applyEconomicsPayload(data) {
    const economics = data.economics || {};
    const userResources = data.user_resources || null;

    const activeViewersEl = document.getElementById("active-viewers-count");
    const totalGeneratedEl = document.getElementById("total-generated");
    const fuelRateEl = document.getElementById("fuel-rate");
    const gasRateEl = document.getElementById("gas-rate");
    const statusIndicator = document.getElementById("status-indicator");
    const statusText = document.getElementById("status-text");

    if (activeViewersEl) {
      activeViewersEl.textContent = String(economics.current_viewers ?? 0);
    }

    if (totalGeneratedEl) {
      const mccc = Number(economics.total_mccc_generated || 0);
      const fuel = Number(economics.total_fuel_generated || 0);
      const gas = Number(economics.total_gas_generated || 0);
      totalGeneratedEl.textContent = `💎 ${formatNum(mccc)} · ⛽ ${formatNum(fuel)} · 🛢️ ${formatNum(gas)}`;
    }

    const rates = economics.viewer_rates_per_min || {};
    if (fuelRateEl) {
      fuelRateEl.textContent = `⛽ ${formatNum(rates.fuel ?? economics.avg_fuel_rate)}/min`;
    }
    if (gasRateEl) {
      gasRateEl.textContent = `🛢️ ${formatNum(rates.gas ?? economics.avg_gas_rate)}/min`;
    }

    const siaEl = document.getElementById("sia-interactions-count");
    if (siaEl) {
      siaEl.textContent = String(economics.total_sia_interactions ?? 0);
    }

    const watchEl = document.getElementById("session-watch-time");
    if (watchEl) {
      watchEl.textContent = formatDuration(economics.total_watch_time_seconds || 0);
    }

    if (userResources && (userResources.is_active || userResources.total_watch_time > 0)) {
      const section = document.getElementById("user-resources-section");
      if (section) section.style.display = "block";

      const mcccEl = document.getElementById("user-mccc-spent");
      const fuelEl = document.getElementById("user-fuel-used");
      const gasEl = document.getElementById("user-gas-used");
      const timeEl = document.getElementById("user-session-time");

      const mccc = userResources.total_mccc_consumed ?? userResources.accumulated_mccc ?? 0;
      const fuel = userResources.total_fuel_consumed ?? Math.abs(userResources.accumulated_fuel || 0);
      const gas = userResources.total_gas_consumed ?? userResources.accumulated_gas ?? 0;
      const duration =
        userResources.session_duration_seconds ?? userResources.total_watch_time ?? 0;

      if (mcccEl) mcccEl.textContent = `💎 ${formatNum(mccc)}`;
      if (fuelEl) fuelEl.textContent = `⛽ ${formatNum(fuel)}`;
      if (gasEl) gasEl.textContent = `🛢️ ${formatNum(gas)}`;
      if (timeEl) timeEl.textContent = `⏱️ ${formatDuration(duration)}`;
    }

    if (statusIndicator && statusText) {
      statusIndicator.className = "status-indicator active";
      const label = economics.session_active ? "Live economics tracking" : "Session economics (ended)";
      statusText.textContent = data.degraded ? `${label} (partial data)` : label;
    }
  }

  function initHubEconomics() {
    const tracker = document.getElementById("economics-tracker");
    if (!tracker) return;

    const sessionId = Number(tracker.dataset.sessionId);
    if (!sessionId) return;

    let pollTimer = null;

    const fetchEconomics = () => {
      fetch(`/api/live_session/${sessionId}/economics`, {
        method: "GET",
        credentials: "same-origin",
        headers: { Accept: "application/json" },
      })
        .then((res) => res.json())
        .then((data) => {
          if (data && data.success) {
            applyEconomicsPayload(data);
          } else {
            const statusText = document.getElementById("status-text");
            if (statusText) statusText.textContent = data.error || "Economics unavailable";
          }
        })
        .catch(() => {
          const statusText = document.getElementById("status-text");
          if (statusText) statusText.textContent = "Economics data unavailable";
        });
    };

    fetchEconomics();
    pollTimer = setInterval(fetchEconomics, 5000);

    window.addEventListener("beforeunload", () => {
      if (pollTimer) clearInterval(pollTimer);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initHubEconomics);
  } else {
    initHubEconomics();
  }
})();
