/**
 * McCC Analytics Engine — visualization layer (consumes TAF / charts API only).
 */
(function initMcAnalyticsEngine(global) {
  "use strict";

  const ROLES = {
    output: { color: "rgb(0, 255, 255)", fill: "rgba(0, 255, 255, 0.25)" },
    pressure: { color: "rgb(255, 165, 0)", fill: "rgba(255, 165, 0, 0.2)" },
    total: { color: "rgb(201, 179, 255)", fill: "rgba(201, 179, 255, 0.15)" },
  };

  const GAS = { color: "rgb(255, 72, 0)", fill: "rgba(255, 72, 0, 0.2)" };

  const CHART_IDS = [
    "listener_flow",
    "creator_flow",
    "chaini3_burn",
    "energy_flow",
    "field_energy_index",
    "tfps_field",
    "interaction_growth",
    "triad_structure",
    "soul_evolution",
    "mccc_gas_correlation",
    "listener_creator_efficiency",
    "boost_volatility",
    "reward_bifurcation",
    "reward_imbalance_index",
    "consumption_split",
  ];

  const REWARD_FLOW_COLORS = {
    listener: { border: "#7df9ff", fill: "rgba(125, 249, 255, 0.2)" },
    creator: { border: "#ffb347", fill: "rgba(255, 179, 71, 0.18)" },
    chain: { border: "#c9b3ff", fill: "rgba(201, 179, 255, 0.18)" },
  };

  const ROLE_FLOW_COLORS = {
    mccc: { border: "#00ffff", fill: "rgba(0, 255, 255, 0.2)" },
    fuel: { border: "#ffa500", fill: "rgba(255, 165, 0, 0.18)" },
    gas: { border: "#ff4800", fill: "rgba(255, 72, 0, 0.18)" },
  };

  function share(value, total) {
    const t = Math.max(Number(total) || 0, 1e-12);
    return Math.max(0, Math.min(1, Number(value) / t));
  }

  function renderEnergyBar(frame) {
    const total =
      Number(frame?.net_equivalent_mccc) ||
      Number(frame?.mccc) + Number(frame?.fuel_equiv) + Number(frame?.gas_equiv);
    const mShare = share(frame?.mccc, total);
    const fShare = share(frame?.fuel_equiv, total);
    const gShare = share(frame?.gas_equiv, total);
    const stability = Math.max(0, Math.min(1, Number(frame?.stability) || 0));
    const imbalance = gShare - fShare;
    const rotation = imbalance * (1 - stability) * 90;

    return {
      fuel: { widthPct: fShare * 100, color: ROLES.pressure.color },
      gas: { widthPct: gShare * 100, color: GAS.color },
      mccc: {
        glow: stability * (0.4 + mShare * 0.6),
        color: mShare > 0.09 ? "cyan" : "gray",
        intensity: stability,
      },
      css_vars: {
        "--mc-fuel-width": `${fShare * 100}%`,
        "--mc-gas-width": `${gShare * 100}%`,
        "--mc-mccc-glow": String(stability * (0.4 + mShare * 0.6)),
        "--mc-rotation-deg": `${rotation}deg`,
        "--mc-stability": String(stability),
      },
    };
  }

  function sanitizeSeries(data, length) {
    const n = length != null ? length : (Array.isArray(data) ? data.length : 0);
    const out = [];
    for (let i = 0; i < n; i += 1) {
      const raw = Array.isArray(data) ? data[i] : undefined;
      if (raw == null || Number.isNaN(Number(raw))) out.push(0);
      else out.push(Number(raw));
    }
    return out;
  }

  function chartJsConfig(chartsPayload, chartId) {
    const chart = chartsPayload?.charts?.[chartId];
    if (!chart || typeof global.Chart === "undefined") return null;

    const labels = chart.x?.labels || ["now"];
    const labelCount = labels.length;
    const chartType = chart.type || "line";

    const seriesData = (series) =>
      (series || []).map((s) => ({
        ...s,
        data: sanitizeSeries(s.data, labelCount),
      }));

    if (chartId === "energy_flow" || chartId === "chaini3_burn") {
      const isBurn = chartId === "chaini3_burn";
      return {
        type: "line",
        data: {
          labels,
          datasets: seriesData(chart.series).map((s) => {
            const key = String(s.key || "");
            const style =
              key.includes("mccc") || s.role === "output"
                ? ROLES.output
                : key.includes("gas")
                  ? GAS
                  : ROLES.pressure;
            return {
              label: s.label,
              data: s.data,
              borderColor: isBurn ? style.color : style.color,
              backgroundColor: style.fill,
              fill: true,
              tension: 0.3,
              stack: isBurn ? "chaini3" : "energy",
            };
          }),
        },
        options: {
          responsive: true,
          plugins: { title: { display: true, text: chart.title } },
          scales: { y: { stacked: true, beginAtZero: true } },
        },
      };
    }

    if (chartId === "listener_flow" || chartId === "creator_flow") {
      const palette = ["mccc", "fuel", "gas"];
      return {
        type: "line",
        data: {
          labels,
          datasets: seriesData(chart.series).map((s, i) => {
            const token = palette[i] || "mccc";
            const style = ROLE_FLOW_COLORS[token];
            return {
              label: s.label,
              data: s.data,
              borderColor: style.border,
              backgroundColor: style.fill,
              fill: false,
              tension: 0.28,
            };
          }),
        },
        options: {
          responsive: true,
          plugins: { title: { display: true, text: chart.title } },
          scales: { y: { beginAtZero: false } },
        },
      };
    }

    if (chartId === "field_energy_index") {
      return {
        type: "line",
        data: {
          labels,
          datasets: seriesData(chart.series).map((s) => ({
            label: s.label,
            data: s.data,
            borderColor: "#00ffff",
            backgroundColor: "rgba(0, 255, 255, 0.12)",
            fill: true,
            tension: 0.35,
          })),
        },
        options: {
          responsive: true,
          plugins: { title: { display: true, text: chart.title } },
          scales: { y: { min: 0, max: 1 } },
        },
      };
    }

    if (chartId === "mccc_gas_correlation") {
      const pts = (chart.points || [])
        .map((p) => ({
          x: p?.x == null || Number.isNaN(Number(p.x)) ? 0 : Number(p.x),
          y: p?.y == null || Number.isNaN(Number(p.y)) ? 0 : Number(p.y),
        }))
        .filter((p) => Number.isFinite(p.x) && Number.isFinite(p.y));
      return {
        type: "scatter",
        data: {
          datasets: [
            {
              label: "MCCC ↔ Gas",
              data: pts,
              borderColor: "#c9b3ff",
              backgroundColor: "rgba(201, 179, 255, 0.45)",
              pointRadius: 4,
            },
          ],
        },
        options: {
          responsive: true,
          plugins: { title: { display: true, text: chart.title } },
          scales: {
            x: { title: { display: true, text: chart.x?.label || "MCCC" } },
            y: { title: { display: true, text: chart.y?.label || "Gas" } },
          },
        },
      };
    }

    if (chartId === "listener_creator_efficiency" || chartId === "boost_volatility") {
      const colors =
        chartId === "boost_volatility" ? ["#ff6384", "#7df9ff"] : ["#ffb347"];
      return {
        type: "line",
        data: {
          labels,
          datasets: seriesData(chart.series).map((s, i) => ({
            label: s.label,
            data: s.data,
            borderColor: colors[i] || "#ccc",
            fill: false,
            tension: 0.25,
            yAxisID: i === 1 && chartId === "boost_volatility" ? "y1" : "y",
          })),
        },
        options: {
          responsive: true,
          plugins: { title: { display: true, text: chart.title } },
          scales: {
            y: { beginAtZero: true, position: "left" },
            ...(chartId === "boost_volatility"
              ? { y1: { beginAtZero: true, position: "right", grid: { drawOnChartArea: false } } }
              : {}),
          },
        },
      };
    }

    if (chartId === "tfps_field" || chartId === "soul_evolution") {
      const colors =
        chartId === "soul_evolution"
          ? ["#c9b3ff", "#ff6384", "#7df9ff"]
          : ["#ffffff", "#b19cd9", "#7df9ff"];
      return {
        type: "line",
        data: {
          labels,
          datasets: seriesData(chart.series).map((s, i) => ({
            label: s.label,
            data: s.data,
            borderColor: colors[i] || "#ccc",
            fill: chartId === "soul_evolution",
            backgroundColor:
              chartId === "soul_evolution" ? "rgba(201, 179, 255, 0.08)" : undefined,
            tension: 0.3,
          })),
        },
        options: {
          responsive: true,
          plugins: {
            title: { display: true, text: chart.title },
            subtitle: {
              display: Boolean(chart.meta?.field_state_label),
              text: chart.meta?.field_state_label || "",
            },
          },
          scales: { y: { min: 0, max: chartId === "tfps_field" ? 1 : 1 } },
        },
      };
    }

    if (chartId === "reward_bifurcation") {
      const roleOrder = ["listener", "creator", "chain"];
      return {
        type: "line",
        data: {
          labels,
          datasets: seriesData(chart.series).map((s, i) => {
            const role = s.role || roleOrder[i] || "listener";
            const style = REWARD_FLOW_COLORS[role] || REWARD_FLOW_COLORS.listener;
            return {
              label: s.label,
              data: s.data,
              borderColor: style.border,
              backgroundColor: style.fill,
              fill: false,
              tension: 0.3,
            };
          }),
        },
        options: {
          responsive: true,
          plugins: { title: { display: true, text: chart.title } },
          scales: { y: { beginAtZero: false } },
        },
      };
    }

    if (chartId === "reward_imbalance_index") {
      return {
        type: "line",
        data: {
          labels,
          datasets: seriesData(chart.series).map((s) => ({
            label: s.label,
            data: s.data,
            borderColor: "#e8d5ff",
            backgroundColor: "rgba(232, 213, 255, 0.12)",
            fill: true,
            tension: 0.28,
          })),
        },
        options: {
          responsive: true,
          plugins: { title: { display: true, text: chart.title } },
          scales: { y: { beginAtZero: false } },
        },
      };
    }

    if (chartId === "consumption_split") {
      const splitLabels = chart.x?.labels || ["Activist", "Creator", "Chain"];
      const splitColors = ["#7df9ff", "#ffb347", "#c9b3ff"];
      const raw = chart.series?.[0]?.data || [];
      return {
        type: "bar",
        data: {
          labels: splitLabels,
          datasets: [
            {
              label: chart.series?.[0]?.label || "Share of flow",
              data: sanitizeSeries(raw, splitLabels.length),
              backgroundColor: splitColors,
            },
          ],
        },
        options: {
          responsive: true,
          plugins: { title: { display: true, text: chart.title } },
          scales: {
            y: { beginAtZero: true, max: 1, ticks: { callback: (v) => `${(v * 100).toFixed(0)}%` } },
          },
        },
      };
    }

    if (chartId === "interaction_growth") {
      if (chartType === "line") {
        const palette = ["#1e90ff", "#ff6384", "#c9b3ff"];
        return {
          type: "line",
          data: {
            labels,
            datasets: seriesData(chart.series).map((s, i) => ({
              label: s.label,
              data: s.data,
              borderColor: palette[i] || "#ccc",
              fill: false,
              tension: 0.25,
            })),
          },
          options: {
            responsive: true,
            plugins: { title: { display: true, text: chart.title } },
            scales: { y: { beginAtZero: true } },
          },
        };
      }
      return {
        type: "bar",
        data: {
          labels: chart.x?.labels || [],
          datasets: [
            {
              label: chart.series?.[0]?.label || "Count",
              data: sanitizeSeries(chart.series?.[0]?.data, (chart.x?.labels || []).length),
              backgroundColor: ["#1e90ff", "#ff6384", "#c9b3ff"],
            },
          ],
        },
        options: {
          responsive: true,
          plugins: { title: { display: true, text: chart.title } },
          scales: { y: { beginAtZero: true } },
        },
      };
    }

    if (chartId === "triad_structure") {
      const s = chart.series?.[0] || {};
      const axisLabels = s.axis_labels || [];
      return {
        type: "radar",
        data: {
          labels: axisLabels,
          datasets: [
            {
              label: s.label || "Triad",
              data: sanitizeSeries(s.data, axisLabels.length),
              borderColor: "#c9b3ff",
              backgroundColor: "rgba(201, 179, 255, 0.2)",
            },
          ],
        },
        options: {
          responsive: true,
          plugins: { title: { display: true, text: chart.title } },
          scales: { r: { min: 0, max: 1 } },
        },
      };
    }

    return null;
  }

  function mountChart(canvas, chartsPayload, chartId) {
    if (!canvas || !chartsPayload) return null;
    let cfg;
    try {
      cfg = chartJsConfig(chartsPayload, chartId);
    } catch (err) {
      console.warn("[McAnalytics] chart config failed", chartId, err);
      return null;
    }
    if (!cfg) return null;
    cfg.options = cfg.options || {};
    cfg.options.responsive = true;
    cfg.options.maintainAspectRatio = false;
    const key = `mc_${chartId}_${chartsPayload.track_id || "x"}`;
    global.charts = global.charts || {};
    if (global.charts[key]) global.charts[key].destroy();
    try {
      global.charts[key] = new global.Chart(canvas, cfg);
      return global.charts[key];
    } catch (err) {
      console.warn("[McAnalytics] chart mount failed", chartId, err);
      return null;
    }
  }

  function applyEmphasis(root, chartsPayload) {
    const w = Number(chartsPayload?.field_weight) || 1;
    root.style.setProperty("--mc-field-emphasis", String(w));
    root.setAttribute("data-mc-emphasis", w > 1 ? "high" : "normal");
    const borderBoost = 1 + (w - 1) * 0.6;
    root.querySelectorAll(".mc-analytics-cell canvas").forEach((canvas) => {
      canvas.style.opacity = String(Math.min(1, 0.75 + w * 0.08));
    });
    return borderBoost;
  }

  function renderFieldMeta(root, chartsPayload) {
    const meta = root.querySelector("[data-mc-field-meta]");
    if (!meta) return;
    const roles = chartsPayload?.field_roles || {};
    const cls = roles.field_class || "";
    const score = chartsPayload?.field_energy_score;
    const classEl = meta.querySelector("[data-field-class]");
    const scoreEl = meta.querySelector("[data-field-score]");
    const anomEl = meta.querySelector("[data-anomalies]");
    if (classEl && cls) {
      classEl.textContent = cls.replace(/_/g, " ");
    }
    if (scoreEl != null && score != null) {
      scoreEl.textContent = "Field energy " + (Number(score) * 100).toFixed(1) + "%";
    }
    if (anomEl) {
      anomEl.innerHTML = "";
      (chartsPayload?.anomalies || []).forEach((a) => {
        const li = document.createElement("li");
        li.textContent = a.label || a.id;
        li.dataset.severity = a.severity || "low";
        anomEl.appendChild(li);
      });
    }
    meta.hidden = !cls && score == null;
  }

  function renderRewardInsight(root, chartsPayload) {
    const panel = root.querySelector("[data-mc-reward-insight]");
    if (!panel) return;
    const insight = chartsPayload?.reward_insight;
    if (!insight || !insight.headline) {
      panel.hidden = true;
      return;
    }
    const headline = panel.querySelector("[data-reward-headline]");
    const story = panel.querySelector("[data-equilibrium-story]");
    const delta = panel.querySelector("[data-equilibrium-delta]");
    const stateEl = panel.querySelector("[data-equilibrium-state]");
    const scoreEl = panel.querySelector("[data-equilibrium-score]");
    const eqActivist = panel.querySelector("[data-eq-activist-pct]");
    const eqCreator = panel.querySelector("[data-eq-creator-pct]");
    const eqChain = panel.querySelector("[data-eq-chain-pct]");
    const activist = panel.querySelector("[data-share-activist]");
    const creator = panel.querySelector("[data-share-creator]");
    const chain = panel.querySelector("[data-share-chain]");
    const signLegend = panel.querySelector("[data-sign-legend]");
    if (headline) headline.textContent = insight.headline;
    if (story) story.textContent = insight.story || "";
    const pct = (v) => `${(Number(v) * 100).toFixed(1)}%`;
    const fmtLeg = (value, flow) => {
      const n = Number(value);
      if (!Number.isFinite(n)) return "0 MCCC-eq";
      const signed = (n >= 0 ? "+" : "") + n.toFixed(6);
      const tag = flow?.label || (n < 0 ? "outlay" : "yield");
      return `${signed} MCCC-eq · ${tag}`;
    };
    if (stateEl) {
      const st = insight.equilibrium_state || "ASYNC";
      stateEl.textContent = st.replace(/_/g, " ");
      stateEl.dataset.state = st;
    }
    if (scoreEl && insight.balance_score != null) {
      scoreEl.textContent = `${Number(insight.balance_score).toFixed(1)}%`;
    }
    if (eqActivist) eqActivist.textContent = pct(insight.activist_share);
    if (eqCreator) eqCreator.textContent = pct(insight.creator_share);
    if (eqChain) eqChain.textContent = pct(insight.chain_share);
    if (delta && insight.activist_creator_delta_pct != null) {
      const d = Number(insight.activist_creator_delta_pct);
      delta.textContent = `Activist ↔ Creator Δ ${d >= 0 ? "+" : ""}${d.toFixed(1)} pp`;
    }
    if (activist) {
      activist.textContent = `🎧 Activist ${pct(insight.activist_share)} (${fmtLeg(insight.activist_yield, insight.activist_flow)})`;
      activist.title = insight.activist_flow?.hint || "";
    }
    if (creator) {
      creator.textContent = `🎨 Creator ${pct(insight.creator_share)} (${fmtLeg(insight.creator_yield, insight.creator_flow)})`;
      creator.title = insight.creator_flow?.hint || "";
    }
    if (chain) {
      chain.textContent = `⛓️ Chain ${pct(insight.chain_share)} (${fmtLeg(insight.chain_ecosystem_yield, insight.chain_flow)})`;
      chain.title = insight.chain_flow?.hint || "";
    }
    if (signLegend && insight.sign_legend) {
      signLegend.textContent = insight.sign_legend;
    }
    const fieldTitle = panel.querySelector("[data-field-layer-title]");
    if (fieldTitle && insight.field_layer_label) {
      fieldTitle.textContent = `⚖️ ${insight.field_layer_label}`;
    }

    const fmtAbs = (v) => {
      const n = Math.abs(Number(v));
      return Number.isFinite(n) ? n.toFixed(6) : "0";
    };

    const conversion = insight.attention_conversion;
    const convPanel = panel.querySelector("[data-attention-conversion]");
    if (convPanel && conversion?.conversion_class) {
      const classEl = convPanel.querySelector("[data-conversion-class]");
      const convHead = convPanel.querySelector("[data-conversion-headline]");
      const attnGen = convPanel.querySelector("[data-attention-generated]");
      const creatorConv = convPanel.querySelector("[data-creator-converted]");
      const convEff = convPanel.querySelector("[data-conversion-efficiency]");
      const ccrPt = convPanel.querySelector("[data-ccr-playtime]");
      const ccrAct = convPanel.querySelector("[data-ccr-actual]");
      const lift = convPanel.querySelector("[data-creator-lift]");
      const selfNote = convPanel.querySelector("[data-self-listen-note]");
      const cls = conversion.conversion_class;
      if (classEl) {
        classEl.textContent = cls.replace(/_/g, " ");
        classEl.dataset.class = cls;
      }
      if (attnGen && conversion.attention_generated != null) {
        attnGen.textContent = `🎧 Attention ${fmtAbs(conversion.attention_generated)} MCCC-eq`;
      }
      if (creatorConv && conversion.creator_converted != null) {
        creatorConv.textContent = `🎨 Creator ${fmtAbs(conversion.creator_converted)} MCCC-eq`;
      }
      if (convEff && conversion.conversion_efficiency_pct != null) {
        convEff.textContent = `⚖️ Efficiency ${Number(conversion.conversion_efficiency_pct).toFixed(1)}%`;
      }
      if (convHead) convHead.textContent = conversion.headline || "";
      if (ccrPt && conversion.ccr_playtime != null) {
        ccrPt.textContent = `CCR playtime ≈ ${Number(conversion.ccr_playtime).toFixed(2)}`;
      }
      if (ccrAct && conversion.ccr_actual != null) {
        ccrAct.textContent = `CCR field ≈ ${Number(conversion.ccr_actual).toFixed(2)}`;
      }
      if (lift && conversion.creator_lift_pp != null) {
        const d = Number(conversion.creator_lift_pp);
        lift.textContent = `Creator lift ${d >= 0 ? "+" : ""}${d.toFixed(1)} pp`;
      }
      if (selfNote) {
        if (conversion.self_listen_ratio != null && conversion.self_listen_ratio > 0.05) {
          selfNote.textContent = `Self-listen ${(Number(conversion.self_listen_ratio) * 100).toFixed(0)}% of triad seconds (creator wallet not credited on self-plays)`;
          selfNote.hidden = false;
        } else {
          selfNote.hidden = true;
        }
      }
      convPanel.hidden = false;
    } else if (convPanel) {
      convPanel.hidden = true;
    }

    const settlement = insight.settlement;
    const settlePanel = panel.querySelector("[data-settlement-balance]");
    if (settlePanel && settlement?.activist_share != null) {
      const eff = settlePanel.querySelector("[data-payout-efficiency]");
      const sAct = settlePanel.querySelector("[data-settle-activist]");
      const sCre = settlePanel.querySelector("[data-settle-creator]");
      const sChain = settlePanel.querySelector("[data-settle-chain]");
      const payout = settlePanel.querySelector("[data-settlement-payout]");
      const note = settlePanel.querySelector("[data-settlement-note]");
      if (eff && settlement.payout_efficiency_pct != null) {
        eff.textContent = `Payout ${Number(settlement.payout_efficiency_pct).toFixed(1)}%`;
      }
      if (sAct) sAct.textContent = `🎧 ${pct(settlement.activist_share)}`;
      if (sCre) sCre.textContent = `🎨 ${pct(settlement.creator_share)}`;
      if (sChain) sChain.textContent = `⛓️ ${pct(settlement.chain_share)}`;
      if (payout && settlement.generated_creator_yield != null) {
        payout.textContent = `Generated ${fmtAbs(settlement.generated_creator_yield)} → Settled ${fmtAbs(settlement.settled_creator_yield)} MCCC-eq (creator)`;
      }
      if (note) note.textContent = settlement.note || "";
      settlePanel.hidden = false;
    } else if (settlePanel) {
      settlePanel.hidden = true;
    }

    const attnSrc = insight.attention_source;
    const srcPanel = panel.querySelector("[data-attention-source]");
    if (srcPanel && attnSrc?.state && attnSrc.state !== "UNKNOWN") {
      const stEl = srcPanel.querySelector("[data-attention-source-state]");
      const organic = srcPanel.querySelector("[data-organic-listen-pct]");
      const creatorListen = srcPanel.querySelector("[data-creator-listen-pct]");
      const srcHead = srcPanel.querySelector("[data-attention-source-headline]");
      if (stEl) {
        stEl.textContent = attnSrc.state.replace(/_/g, " ");
        stEl.dataset.state = attnSrc.state;
      }
      if (organic && attnSrc.organic_listen_pct != null) {
        organic.textContent = `Organic ${Number(attnSrc.organic_listen_pct).toFixed(0)}%`;
      }
      if (creatorListen && attnSrc.creator_listen_pct != null) {
        creatorListen.textContent = `Creator listens ${Number(attnSrc.creator_listen_pct).toFixed(0)}%`;
      }
      if (srcHead) srcHead.textContent = attnSrc.headline || "";
      srcPanel.hidden = false;
    } else if (srcPanel) {
      srcPanel.hidden = true;
    }

    panel.hidden = false;
  }

  async function fetchCharts(trackId, options) {
    const opts = options || {};
    const days = opts.days != null ? opts.days : 39;
    const history = opts.history === false ? "0" : "1";
    const fw = opts.field_weight != null ? opts.field_weight : 1;
    const res = await fetch(
      `/api/track/${trackId}/charts?history=${history}&days=${days}&field_weight=${encodeURIComponent(fw)}`,
    );
    if (!res.ok) throw new Error(`charts ${res.status}`);
    return res.json();
  }

  async function fetchFrame(trackId) {
    const res = await fetch(`/api/track/${trackId}/analytics`);
    if (!res.ok) throw new Error(`analytics ${res.status}`);
    return res.json();
  }

  async function fetchHistory(trackId, days) {
    const d = days != null ? days : 39;
    const res = await fetch(`/api/track/${trackId}/analytics/history?days=${d}`);
    if (!res.ok) throw new Error(`history ${res.status}`);
    return res.json();
  }

  /**
   * Mount all analytics charts into a container with data-mc-analytics-dashboard.
   * Expects child canvas elements: data-chart="energy_flow" etc.
   */
  async function mountTrackDashboard(container, trackId, options) {
    const root = container || document.querySelector("[data-mc-analytics-dashboard]");
    if (!root) return null;
    const chartsPayload = await fetchCharts(trackId, options);
    const emphasis = applyEmphasis(root, chartsPayload);
    renderFieldMeta(root, chartsPayload);
    renderRewardInsight(root, chartsPayload);
    const mounted = {};
    const chartIds = Object.keys(chartsPayload.charts || {});
    const toMount = chartIds.length ? chartIds : CHART_IDS;
    toMount.forEach((id) => {
      const canvas = root.querySelector(`[data-chart="${id}"]`);
      if (canvas) {
        const inst = mountChart(canvas, chartsPayload, id);
        if (inst && inst.options) {
          const ds = inst.data?.datasets || [];
          ds.forEach((d) => {
            if (d.borderWidth != null) d.borderWidth *= emphasis;
            else d.borderWidth = 1.5 * emphasis;
          });
          inst.update();
        }
        mounted[id] = inst;
      }
    });
    root.dataset.mcAnalyticsPoints = String(chartsPayload.point_count || 1);
    root.dataset.mcAnalyticsHistory = chartsPayload.has_history ? "true" : "false";
    return { chartsPayload, mounted };
  }

  function mountAllTrackDashboards() {
    const nodes = document.querySelectorAll(
      "[data-mc-analytics-dashboard][data-track-id]",
    );
    const jobs = [];
    nodes.forEach((root) => {
      if (root.dataset.mcAnalyticsMounted === "true") return;
      const tid = parseInt(root.getAttribute("data-track-id"), 10);
      if (!tid) return;
      const w = parseFloat(root.getAttribute("data-field-weight") || "1") || 1;
      root.dataset.mcAnalyticsMounted = "true";
      jobs.push(
        mountTrackDashboard(root, tid, { days: 39, field_weight: w }).catch((e) => {
          console.warn("[McAnalytics]", e);
        }),
      );
    });
    return Promise.all(jobs);
  }

  if (typeof document !== "undefined") {
    document.addEventListener("DOMContentLoaded", () => {
      void mountAllTrackDashboards();
    });
  }

  global.McAnalytics = {
    CHART_IDS,
    renderEnergyBar,
    chartJsConfig,
    mountChart,
    mountTrackDashboard,
    mountAllTrackDashboards,
    applyEmphasis,
    renderFieldMeta,
    renderRewardInsight,
    fetchCharts,
    fetchFrame,
    fetchHistory,
  };
})(typeof window !== "undefined" ? window : globalThis);
