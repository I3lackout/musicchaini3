(function () {
  "use strict";

  function mountNetworkTerminalSection(section, host) {
    if (!section || !host) {
      return;
    }
    const wasActive = host.classList.contains("active");
    host.replaceWith(section);
    section.dataset.loaded = "1";
    if (wasActive) {
      section.classList.add("active");
    }
    document.dispatchEvent(new CustomEvent("dashboard:network-terminal-loaded"));

    if (window.McSiteI18n && typeof window.McSiteI18n.applyDataI18n === "function") {
      window.McSiteI18n.applyDataI18n(window.McSiteI18n.catalog, section);
    }

    if (typeof Chart !== "undefined") {
      const existing = document.querySelector('script[src*="economic_efficiency.js"]');
      if (!existing) {
        const chartSrc = document.querySelector('script[src*="chart.umd"]');
        const s = document.createElement("script");
        s.src = "/static/js/economic_efficiency.js";
        s.defer = true;
        (chartSrc && chartSrc.parentNode ? chartSrc.parentNode : document.body).appendChild(s);
      }
    }
  }

  function loadNetworkTerminal() {
    const host =
      document.getElementById("network-terminal") ||
      document.querySelector("#network-terminal-host [data-lazy='1']") ||
      document.querySelector("[data-lazy='1']");
    if (!host || host.dataset.loaded === "1") {
      return;
    }

    fetch("/api/dashboard/network-terminal/html", {
      credentials: "same-origin",
      headers: { Accept: "text/html" },
    })
      .then((res) => {
        if (!res.ok) {
          throw new Error("HTTP " + res.status);
        }
        return res.text();
      })
      .then((html) => {
        const wrap = document.createElement("div");
        wrap.innerHTML = html.trim();
        const section = wrap.querySelector("#network-terminal") || wrap.firstElementChild;
        if (!section) {
          throw new Error("empty network terminal response");
        }
        mountNetworkTerminalSection(section, host);
      })
      .catch(() => {
        const msg =
          (window.McSiteI18n &&
            window.McSiteI18n.t(
              "dashboard.nt.loading_error",
              "Network terminal stats are temporarily unavailable.",
            )) ||
          "Network terminal stats are temporarily unavailable.";
        const refresh =
          (window.McSiteI18n && window.McSiteI18n.t("dashboard.nt.refresh", "Refresh")) ||
          "Refresh";
        host.innerHTML =
          '<p class="section-subtitle">' +
          msg +
          ' <a href="/dashboard">' +
          refresh +
          "</a></p>";
      });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", loadNetworkTerminal);
  } else {
    loadNetworkTerminal();
  }
})();
