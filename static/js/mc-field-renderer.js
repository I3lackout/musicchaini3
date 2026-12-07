/**
 * McCC Field Renderer — visual proof layer (derived from state, never stored).
 */
(function initMcFieldRenderer(global) {
  "use strict";

  const FUEL_PER_MCCC = 3;
  const GAS_PER_MCCC = 12;

  function clamp(v, lo = 0, hi = 1) {
    return Math.max(lo, Math.min(hi, Number(v) || 0));
  }

  function fieldDamping(fieldState, fieldLabel) {
    const blob = `${fieldState || ""} ${fieldLabel || ""}`.toLowerCase();
    if (blob.includes("memory")) return 0.35;
    if (blob.includes("balanced")) return 0.55;
    if (blob.includes("saturat")) return 0.75;
    if (blob.includes("expand")) return 0.9;
    return 0.6;
  }

  function energyBundleFromEconomy(economy) {
    const m = Math.max(0, Number(economy?.mccc ?? economy?.base_mccc ?? 0));
    const fuel = Number(economy?.fuel ?? economy?.base_fuel ?? 0);
    const gas = Number(economy?.gas ?? economy?.base_gas ?? 0);
    const fMag = Math.abs(fuel);
    const gMag = Math.abs(gas);
    const fuelEquiv = fMag / FUEL_PER_MCCC;
    const gasEquiv = gMag / GAS_PER_MCCC;
    const total = m + fuelEquiv + gasEquiv;
    return { fuel, gas, mccc: m, fuel_equiv: fuelEquiv, gas_equiv: gasEquiv, total_equivalent_mccc: total };
  }

  function computePhysics(bundle, opts) {
    const total = Math.max(bundle.total_equivalent_mccc, 1e-12);
    const fShare = bundle.fuel_equiv / total;
    const gShare = bundle.gas_equiv / total;
    const mShare = bundle.mccc / total;
    const stab = clamp(opts.stabilizer ?? 0.75);
    const repeat = clamp(opts.repeat_ratio ?? 0);
    const instability = (1 - stab) * (1 + repeat * 0.5);
    const imbalance = gShare - fShare;
    const damping = fieldDamping(opts.field_state, opts.field_state_label);
    let rotation = imbalance * instability * 120 * damping;
    rotation = Math.max(-90, Math.min(90, rotation));
    const mcccOutput = clamp(mShare);
    const stability = clamp(stab * mcccOutput + (1 - instability) * 0.25);
    const glow = clamp(stability * (0.4 + mcccOutput * 0.6));
    return {
      fuel_pressure: -clamp(fShare),
      gas_pressure: -clamp(gShare),
      mccc_output: mcccOutput,
      stability,
      rotation_deg_per_sec: rotation,
      glow_intensity: glow,
      fuel_width_pct: fShare * 100,
      gas_width_pct: gShare * 100,
      mccc_glow_pct: mShare * 100,
      field_damping: damping,
    };
  }

  function buildEnergyProof(payload) {
    const economy = payload?.economy || payload || {};
    const tfps = payload?.tfps || {};
    const triad = payload?.triad_metrics || payload?.triad || {};
    const unified = payload?.unified_labels || {};
    const bundle = energyBundleFromEconomy(economy);
    const physics = computePhysics(bundle, {
      stabilizer: unified.stabilizer ?? triad.avg_stabilizer ?? 0.75,
      repeat_ratio: triad.repeat_ratio ?? 0,
      field_state: tfps.field_state,
      field_state_label: tfps.field_state_label,
    });
    return {
      schema: "energy_proof_v1",
      bundle,
      physics,
      interpretation: {
        net_chain_value_mccc: bundle.total_equivalent_mccc,
        fuel_contribution_eq: bundle.fuel_equiv,
        gas_contribution_eq: bundle.gas_equiv,
        base_mccc: bundle.mccc,
      },
      css_vars: {
        "--mc-fuel-width": `${physics.fuel_width_pct}%`,
        "--mc-gas-width": `${physics.gas_width_pct}%`,
        "--mc-mccc-glow": String(physics.glow_intensity),
        "--mc-rotation-deg": `${physics.rotation_deg_per_sec}deg`,
        "--mc-stability": String(physics.stability),
      },
    };
  }

  function formatNum(n, digits = 4) {
    const v = Number(n) || 0;
    if (Math.abs(v) >= 1000) return v.toExponential(2);
    return v.toFixed(digits);
  }

  function renderEnergyField(container, proof) {
    if (!container || !proof) return;
    const b = proof.bundle || {};
    const p = proof.physics || {};
    const i = proof.interpretation || {};
    const css = proof.css_vars || {};
    Object.entries(css).forEach(([k, v]) => container.style.setProperty(k, v));
    const damped = (p.field_damping || 0.6) < 0.5;
    container.dataset.damped = damped ? "true" : "false";

    container.innerHTML = `
      <div class="mc-energy-field__title">McCC Field · Visual Proof</div>
      <div class="mc-energy-field__net">🧱 Net Chain Value: +${formatNum(i.net_chain_value_mccc)} MCCC eq</div>
      <div class="mc-field" role="img" aria-label="Triadic energy field">
        <div class="mc-field__leg mc-fuel">
          <span>⛽ Fuel</span>
          <span>${formatNum(b.fuel)}</span>
          <small>eq +${formatNum(i.fuel_contribution_eq)}</small>
        </div>
        <div class="mc-mccc-core">
          <div class="mc-mccc-core__diamond"><div class="mc-mccc-core__diamond-inner"></div></div>
          <div class="mc-mccc-core__label">MCCC ${formatNum(b.mccc)}</div>
        </div>
        <div class="mc-field__leg mc-gas">
          <span>🛢️ Gas</span>
          <span>${formatNum(b.gas)}</span>
          <small>eq +${formatNum(i.gas_contribution_eq)}</small>
        </div>
      </div>
      <div class="mc-energy-field__breakdown">
        <span class="eq-fuel">Fuel → +${formatNum(i.fuel_contribution_eq)} eq</span> ·
        <span class="eq-gas">Gas → +${formatNum(i.gas_contribution_eq)} eq</span> ·
        <span class="eq-mccc">Base MCCC +${formatNum(i.base_mccc)}</span><br>
        Stability ${formatNum(p.stability, 2)} · rotation ${formatNum(p.rotation_deg_per_sec, 1)}°/s
      </div>
    `;
  }

  function mountEnergyFields(root) {
    const scope = root || document;
    scope.querySelectorAll("[data-mc-energy-proof]").forEach((el) => {
      try {
        const raw = el.getAttribute("data-mc-energy-proof");
        const proof = raw ? JSON.parse(raw) : null;
        if (proof) renderEnergyField(el, proof);
      } catch (err) {
        console.warn("[McFieldRenderer]", err);
      }
    });
  }

  global.McFieldRenderer = {
    FUEL_PER_MCCC,
    GAS_PER_MCCC,
    buildEnergyProof,
    renderEnergyField,
    mountEnergyFields,
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => mountEnergyFields());
  } else {
    mountEnergyFields();
  }
})(typeof window !== "undefined" ? window : globalThis);
