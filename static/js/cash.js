// static/js/cash.js

// Exchange form
document.addEventListener("DOMContentLoaded", () => {
    const exchangeForm = document.getElementById("exchange-form");
    if (exchangeForm) {
        exchangeForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const csrfToken = exchangeForm.querySelector('input[name="csrf_token"]').value;

            const data = {
                amount: exchangeForm.amount.value,
                from_currency: exchangeForm.from_currency.value,
                to_currency: exchangeForm.to_currency.value
            };

            try {
                const res = await fetch("/cash/exchange", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        "X-CSRFToken": csrfToken
                    },
                    body: JSON.stringify(data)
                });
                const json = await res.json();

                document.getElementById("exchange-result").textContent =
                    json.success
                        ? `✅ Converted ${data.amount} ${data.from_currency.toUpperCase()} to ${json.converted_amount} ${data.to_currency.toUpperCase()} (Fee: ${json.fee})`
                        : `❌ ${json.error}`;
            } catch (err) {
                console.error("Exchange request failed:", err);
                document.getElementById("exchange-result").textContent = "❌ Request failed.";
            }
        });
    }
});

let cashChartStartupAttempts = 0;
const initializeCashCharts = () => {
  const el = document.getElementById("cash-data");
  if (!el || typeof Chart === "undefined") {
    if (cashChartStartupAttempts++ < 50) {
      window.setTimeout(initializeCashCharts, 100);
    } else {
      console.warn("[Cash] Chart.js or cash data did not become available.");
    }
    return;
  }

  const destroyChart = (target) => {
    try {
      const existing = Chart.getChart(target);
      if (existing) existing.destroy();
    } catch (_e) {}
  };

  const balances = JSON.parse(el.dataset.balances || "{}");
  const claims = JSON.parse(el.dataset.claims || "{}");

  Chart.defaults.color = "#ffcc80";
  Chart.defaults.borderColor = "rgba(255,140,0,0.25)";
  Chart.defaults.font.family = "'Share Tech Mono', monospace";

  const glowShadow = {
    id: "glowShadow",
    beforeDraw: c => {
      const x = c.ctx;
      x.save();
      x.shadowColor = "rgba(255,140,0,0.6)";
      x.shadowBlur = 15;
      x.shadowOffsetX = 0;
      x.shadowOffsetY = 0;
    },
    afterDraw: c => c.ctx.restore(),
  };

  // === Chart 1: Resource Balances ===
  const balEl = document.getElementById("cashBalanceChart");
  if (balEl) {
    destroyChart(balEl);
    const balCtx = balEl.getContext("2d");
    const gradientBal = balCtx.createLinearGradient(0, 0, 0, 400);
    gradientBal.addColorStop(0, "rgba(255,193,7,0.9)");
    gradientBal.addColorStop(1, "rgba(255,87,34,0.6)");

    new Chart(balCtx, {
      type: "bar",
      data: {
        labels: Object.keys(balances).map(x => x.toUpperCase()),
        datasets: [{
          label: "Available Balance",
          data: Object.values(balances),
          backgroundColor: gradientBal,
          borderColor: "rgba(255,200,0,0.9)",
          borderWidth: 1.5,
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: "#ffcc80" } } },
        scales: {
          x: { ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,140,0,0.1)" } },
          y: { beginAtZero: true, ticks: { color: "#ffcc80" }, grid: { color: "rgba(255,140,0,0.1)" } },
        },
        animation: { duration: 1000, easing: "easeOutQuart" },
      },
      plugins: [glowShadow],
    });
  }

  // === Chart 2: Daily vs 3-Day Claims ===
  const claimEl = document.getElementById("cashClaimChart");
  if (claimEl) {
    destroyChart(claimEl);
    const claimCtx = claimEl.getContext("2d");
    new Chart(claimCtx, {
      type: "radar",
      data: {
        labels: ["McCC", "Fuel", "Gas"],
        datasets: [
          {
            label: "Daily Claim",
            data: [claims.daily_mccc || 0, claims.daily_fuel || 0, claims.daily_gas || 0],
            backgroundColor: "rgba(255,140,0,0.3)",
            borderColor: "rgba(255,180,0,0.9)",
            pointBackgroundColor: "#ffcc80"
          },
          {
            label: "3-Day Claim",
            data: [claims.three_mccc || 0, claims.three_fuel || 0, claims.three_gas || 0],
            backgroundColor: "rgba(255,87,34,0.3)",
            borderColor: "rgba(255,87,34,0.8)",
            pointBackgroundColor: "#ffa726"
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { labels: { color: "#ffcc80" } } },
        scales: {
          r: {
            angleLines: { color: "rgba(255,140,0,0.2)" },
            grid: { color: "rgba(255,140,0,0.2)" },
            pointLabels: { color: "#ffcc80" },
            ticks: { color: "#ffcc80", backdropColor: "transparent" }
          }
        }
      },
      plugins: [glowShadow],
    });
  }

  // === Chart 3: Conversion Ratios ===
  const convEl = document.getElementById("cashConversionChart");
  if (convEl) {
    destroyChart(convEl);
    const convCtx = convEl.getContext("2d");
    new Chart(convCtx, {
      type: "doughnut",
      data: {
        labels: [
          "1 McCC → 3 FUEL",
          "1 McCC → 12 GAS",
          "1 FUEL → 0.33 McCC",
          "1 GAS → 0.0825 McCC",
          "1 FUEL → 4 GAS",
          "1 GAS → 0.25 FUEL"
        ],
        datasets: [{
          data: [3, 12, 0.33, 0.0825, 4, 0.25],
          backgroundColor: [
            "rgba(255,140,0,0.7)",
            "rgba(255,193,7,0.7)",
            "rgba(255,87,34,0.7)",
            "rgba(255,152,0,0.7)",
            "rgba(255,204,128,0.7)",
            "rgba(255,111,0,0.7)"
          ],
          borderColor: "#ffcc80",
          borderWidth: 1,
        }]
      },
      options: {
        responsive: true,
        plugins: { legend: { labels: { color: "#ffcc80" } } },
      },
      plugins: [glowShadow],
    });
  }
};

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", initializeCashCharts, { once: true });
} else {
  initializeCashCharts();
}