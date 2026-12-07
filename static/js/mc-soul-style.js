/**
 * Soul Presentation — client-side renderer (raw → view → present).
 * Mirrors musicchain/presentation/soul_style.py; never mutates raw state.
 */
(function initMcSoulStyle(global) {
  "use strict";

  const GENOME_ICONS = {
    love: "❤️",
    energy: "⚡",
    flow: "🌊",
    hype: "🔥",
    community: "🌐",
  };

  const EVOLUTION_EMOJI = {
    Seed: "🌱 Seed",
    Rising: "📈 Rising",
    Stable: "⚖️ Stable",
    Falling: "📉 Falling",
    Transcendent: "✨ Transcendent",
  };

  const FIELD_BADGES = {
    memory_dominated: "🧠 Memory Heavy",
    expanding: "🌌 Expanding",
    saturated: "🔥 Saturated",
    balanced: "⚖️ Balanced",
    default: "🌐 Field",
  };

  function clamp01(v) {
    return Math.max(0, Math.min(1, Number(v) || 0));
  }

  function fieldThemeHints(tfps) {
    const field = String(tfps?.field_state || "").toLowerCase().replace(/\s+/g, "_");
    const label = String(tfps?.field_state_label || "");
    if (field.includes("memory") || label.toLowerCase().includes("memory")) {
      return { badge_key: "memory_dominated", glow: "cyan", intensity: 0.9, field_state: field || "memory_dominated" };
    }
    if (field.includes("expand") || label.toLowerCase().includes("expand")) {
      return { badge_key: "expanding", glow: "purple", intensity: 0.6, field_state: field || "expanding" };
    }
    if (field.includes("saturat") || label.toLowerCase().includes("saturat")) {
      return { badge_key: "saturated", glow: "orange", intensity: 0.75, field_state: field || "saturated" };
    }
    if (field.includes("balanced") || label.toLowerCase().includes("balanced")) {
      return { badge_key: "balanced", glow: "green", intensity: 0.5, field_state: field || "balanced" };
    }
    return { badge_key: "default", glow: "neutral", intensity: 0.4, field_state: field || "unknown" };
  }

  function buildSoulViewModel(raw) {
    const tfps = raw?.tfps || {};
    const unified = raw?.unified_labels || {};
    const metrics = raw?.triad_metrics || {};
    const genome = raw?.genome || {};
    const stabilizer = Number(unified.stabilizer ?? metrics.avg_stabilizer ?? 0);
    const densityPct = Number(raw?.triad_density_pct ?? 0);

    return {
      schema: "soul_view_v1",
      track_id: raw?.track_id,
      track_code: raw?.track_code || raw?.identity?.code || "",
      display_title: raw?.display_title || raw?.identity?.title || "",
      creator: raw?.creator || raw?.identity?.creator || "",
      reducer_version: raw?.reducer_version,
      as_of: raw?.as_of,
      label: unified.field || tfps.field_state_label || "",
      heat: unified.heat || tfps.heat_badge || "",
      evolution: raw?.evolution || unified.evolution || "Seed",
      bars: {
        triad_density: clamp01(densityPct / 100),
        triad_density_pct: densityPct,
        stabilizer: clamp01(stabilizer),
        genome_axes: { ...genome },
      },
      fragments: [...(raw?.fragments || [])],
      genome: { ...genome },
      tfps: {
        field_state: tfps.field_state,
        field_state_label: tfps.field_state_label,
        heat_badge: tfps.heat_badge,
        momentum_display: tfps.momentum_display,
        pressure_final: tfps.pressure_final,
      },
      metrics: { ...metrics },
      theme_hints: fieldThemeHints(tfps),
      recent_triads: [...(raw?.recent_triads || [])],
    };
  }

  const themes = {
    emoji(view) {
      const genome = view.genome || {};
      const bars = view.bars || {};
      const hints = view.theme_hints || {};
      const stabilizer = Number(bars.stabilizer || 0);
      const densityPct = Number(bars.triad_density_pct || 0);
      const filled = Math.min(10, Math.max(0, Math.floor(densityPct / 10)));
      return {
        schema: "soul_present_v1",
        theme: "emoji",
        title: "🔺 Track Soul",
        label: view.label || "",
        heat: view.heat || "",
        evolution: EVOLUTION_EMOJI[view.evolution] || view.evolution,
        genome: Object.fromEntries(
          Object.entries(genome).map(([k, v]) => [k, `${GENOME_ICONS[k] || "•"} ${v}`]),
        ),
        fragments: (view.fragments || []).map((f) => `✨ ${String(f).replace(/_/g, " ")}`),
        stabilizer: `🧱 Stabilizer ${(stabilizer * 100).toFixed(0)}%`,
        triad_density: `${densityPct}% ${"█".repeat(filled)}${"░".repeat(10 - filled)}`,
        field: {
          badge: FIELD_BADGES[hints.badge_key] || FIELD_BADGES.default,
          glow: hints.glow || "neutral",
          intensity: hints.intensity ?? 0.4,
        },
        metrics_line: `Triads ${view.metrics?.triad_count ?? 0} · listeners ${view.metrics?.unique_listeners ?? 0}`,
      };
    },
    minimal(view) {
      const bars = view.bars || {};
      const stabilizer = Number(bars.stabilizer || 0);
      return {
        schema: "soul_present_v1",
        theme: "minimal",
        title: "Track Soul",
        label: view.label || "",
        heat: view.heat || "",
        evolution: String(view.evolution || ""),
        genome: Object.fromEntries(Object.entries(view.genome || {}).map(([k, v]) => [k, String(v)])),
        fragments: [...(view.fragments || [])].map(String),
        stabilizer: stabilizer.toFixed(2),
        triad_density: `${Number(bars.triad_density_pct || 0)}%`,
        field: {
          badge: view.label || "",
          glow: view.theme_hints?.glow || "neutral",
          intensity: view.theme_hints?.intensity ?? 0.4,
        },
      };
    },
    terminal(view) {
      const bars = view.bars || {};
      const hints = view.theme_hints || {};
      const stabilizer = Number(bars.stabilizer || 0);
      const prefix = { love: "LOV", energy: "NRG", flow: "FLW", hype: "HYP", community: "COM" };
      return {
        schema: "soul_present_v1",
        theme: "terminal",
        title: "[SOUL]",
        label: `FIELD::${view.label || "NULL"}`,
        heat: `HEAT::${view.heat || "NULL"}`,
        evolution: `EVO::${view.evolution || "Seed"}`,
        genome: Object.fromEntries(
          Object.entries(view.genome || {}).map(([k, v]) => [k, `${prefix[k] || k.slice(0, 3).toUpperCase()} ${v}`]),
        ),
        fragments: (view.fragments || []).map((f) => `FRAG::${f}`),
        stabilizer: `STAB::${stabilizer.toFixed(4)}`,
        triad_density: `DEN::${Number(bars.triad_density_pct || 0)}%`,
        field: {
          badge: `TFPS::${hints.field_state || "unknown"}`,
          glow: hints.glow || "neutral",
          intensity: hints.intensity ?? 0.4,
        },
      };
    },
  };

  function presentSoul(raw, theme = "emoji", view) {
    const vm = view || buildSoulViewModel(raw);
    const fn = themes[theme] || themes.emoji;
    const out = fn(vm);
    out.track_id = vm.track_id;
    out.track_code = vm.track_code || "";
    out.display_title = vm.display_title || "";
    out.track_title = vm.track_code || "";
    return out;
  }

  function presentSoulBundle(raw, theme = "emoji") {
    const view = buildSoulViewModel(raw);
    return {
      schema: "soul_bundle_v1",
      theme,
      raw,
      view,
      present: presentSoul(raw, theme, view),
    };
  }

  function applyFieldGlow(el, present) {
    if (!el || !present?.field) return;
    const glow = present.field.glow || "neutral";
    el.dataset.soulGlow = glow;
    el.style.setProperty("--soul-glow-intensity", String(present.field.intensity ?? 0.4));
    el.classList.add("soul-field-glow");
  }

  global.McSoulStyle = {
    buildSoulViewModel,
    presentSoul,
    presentSoulBundle,
    applyFieldGlow,
    themes: Object.keys(themes),
  };
})(typeof window !== "undefined" ? window : globalThis);
