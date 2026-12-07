"""
EnergyBundle — conversion layer + visual proof physics (presentation only).

Never stored in reducer or snapshots. Always derived from TrackState at render time.

Exchange (from CONVERSION_RATES):
    3 fuel  → 1 MCCC equivalent
    12 gas  → 1 MCCC equivalent

Fuel/gas remain physically negative (consumptive pressure) but are economically convertible.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, Mapping, Optional

FUEL_PER_MCCC = 3.0
GAS_PER_MCCC = 12.0


def net_mccc_equivalent(*, mccc: float = 0.0, fuel: float = 0.0, gas: float = 0.0) -> float:
    """Signed net McCC-equivalent for ledger totals: mccc + fuel/3 + gas/12."""
    return (
        float(mccc or 0)
        + float(fuel or 0) / FUEL_PER_MCCC
        + float(gas or 0) / GAS_PER_MCCC
    )


def resolve_economy_display(economy: Mapping[str, Any]) -> Dict[str, float]:
    """
    Canonical fuel/gas/mccc for Economy panels and EnergyBundle.

    When TFPS pressure zeros pressured fuel/gas, fall back to base values
    (same rule as Visual Proof) so Track-Blockchain Economy is not blank.
    """
    mccc = float(economy.get("mccc") or economy.get("base_mccc") or 0)
    fuel = float(economy.get("fuel") or economy.get("base_fuel") or 0)
    gas = float(economy.get("gas") or economy.get("base_gas") or 0)
    base_mccc = float(economy.get("base_mccc") or economy.get("mccc") or 0)
    roi = (mccc / fuel) if fuel else float(economy.get("roi") or 0)
    return {
        "mccc": mccc,
        "fuel": fuel,
        "gas": gas,
        "base_mccc": base_mccc,
        "base_fuel": float(economy.get("base_fuel") or 0),
        "base_gas": float(economy.get("base_gas") or 0),
        "roi": roi,
    }


def _clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(value)))


@dataclass(frozen=True)
class EnergyBundle:
    """Raw forces + MCCC-equivalent valuation (no UI colors)."""

    fuel: float
    gas: float
    mccc: float
    fuel_equiv: float
    gas_equiv: float
    total_equivalent_mccc: float

    @classmethod
    def from_economy(
        cls,
        *,
        mccc: float = 0.0,
        fuel: float = 0.0,
        gas: float = 0.0,
    ) -> EnergyBundle:
        m = max(0.0, float(mccc or 0))
        f_mag = abs(float(fuel or 0))
        g_mag = abs(float(gas or 0))
        f_eq = f_mag / FUEL_PER_MCCC
        g_eq = g_mag / GAS_PER_MCCC
        total = m + f_eq + g_eq
        return cls(
            fuel=float(fuel or 0),
            gas=float(gas or 0),
            mccc=m,
            fuel_equiv=f_eq,
            gas_equiv=g_eq,
            total_equivalent_mccc=total,
        )

    def to_dict(self) -> Dict[str, float]:
        return asdict(self)


@dataclass(frozen=True)
class EnergyPhysics:
    """Deterministic UI physics — derived, never persisted."""

    fuel_pressure: float
    gas_pressure: float
    mccc_output: float
    stability: float
    rotation_deg_per_sec: float
    glow_intensity: float
    fuel_width_pct: float
    gas_width_pct: float
    mccc_glow_pct: float
    field_damping: float

    def to_dict(self) -> Dict[str, float]:
        return asdict(self)


def _field_damping(field_state: str, field_label: str) -> float:
    blob = f"{field_state} {field_label}".lower()
    if "memory" in blob:
        return 0.35
    if "balanced" in blob:
        return 0.55
    if "saturat" in blob:
        return 0.75
    if "expand" in blob:
        return 0.9
    return 0.6


def compute_energy_physics(
    bundle: EnergyBundle,
    *,
    stabilizer: float = 0.75,
    repeat_ratio: float = 0.0,
    field_state: str = "",
    field_state_label: str = "",
) -> EnergyPhysics:
    """
    Map bundle + triad/TFPS hints → UI physics.

    fuel/gas pressures are negative (consumptive); mccc_output is positive anchor.
  rotation = (gas_eq - fuel_eq) imbalance × instability, damped by field state.
    """
    total = max(bundle.total_equivalent_mccc, 1e-12)
    f_share = bundle.fuel_equiv / total
    g_share = bundle.gas_equiv / total
    m_share = bundle.mccc / total

    fuel_pressure = -_clamp(f_share)
    gas_pressure = -_clamp(g_share)
    mccc_output = _clamp(m_share)

    stab = _clamp(stabilizer)
    instability = (1.0 - stab) * (1.0 + _clamp(repeat_ratio) * 0.5)
    imbalance = g_share - f_share
    damping = _field_damping(field_state, field_state_label)

    rotation = imbalance * instability * 120.0 * damping
    rotation = max(-90.0, min(90.0, rotation))

    stability = _clamp(stab * mccc_output + (1.0 - instability) * 0.25)
    glow = _clamp(stability * (0.4 + mccc_output * 0.6))

    return EnergyPhysics(
        fuel_pressure=round(fuel_pressure, 4),
        gas_pressure=round(gas_pressure, 4),
        mccc_output=round(mccc_output, 4),
        stability=round(stability, 4),
        rotation_deg_per_sec=round(rotation, 2),
        glow_intensity=round(glow, 4),
        fuel_width_pct=round(f_share * 100.0, 2),
        gas_width_pct=round(g_share * 100.0, 2),
        mccc_glow_pct=round(m_share * 100.0, 2),
        field_damping=round(damping, 3),
    )


def build_energy_visual_proof(
    *,
    economy: Mapping[str, Any],
    tfps: Optional[Mapping[str, Any]] = None,
    triad: Optional[Mapping[str, Any]] = None,
    soul: Optional[Mapping[str, Any]] = None,
    unified_labels: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Visual proof layer payload for API + DOM renderer.

    schema: energy_proof_v1
    """
    tfps = dict(tfps or {})
    triad = dict(triad or {})
    soul = dict(soul or {})
    unified = dict(unified_labels or {})

    display = resolve_economy_display(economy)
    bundle = EnergyBundle.from_economy(
        mccc=display["mccc"],
        fuel=display["fuel"],
        gas=display["gas"],
    )

    stabilizer = float(
        unified.get("stabilizer")
        or triad.get("avg_stabilizer")
        or soul.get("avg_stabilizer")
        or 0.75
    )
    repeat_ratio = float(triad.get("repeat_ratio") or 0)

    physics = compute_energy_physics(
        bundle,
        stabilizer=stabilizer,
        repeat_ratio=repeat_ratio,
        field_state=str(tfps.get("field_state") or ""),
        field_state_label=str(tfps.get("field_state_label") or ""),
    )

    return {
        "schema": "energy_proof_v1",
        "bundle": bundle.to_dict(),
        "physics": physics.to_dict(),
        "interpretation": {
            "net_chain_value_mccc": round(bundle.total_equivalent_mccc, 6),
            "fuel_contribution_eq": round(bundle.fuel_equiv, 6),
            "gas_contribution_eq": round(bundle.gas_equiv, 6),
            "base_mccc": round(bundle.mccc, 6),
            "note": (
                "Fuel and gas are consumptive pressures (negative physics) but contribute "
                "to net chain value via conversion (3 fuel = 1 MCCC, 12 gas = 1 MCCC)."
            ),
        },
        "css_vars": {
            "--mc-fuel-width": f"{physics.fuel_width_pct}%",
            "--mc-gas-width": f"{physics.gas_width_pct}%",
            "--mc-mccc-glow": str(physics.glow_intensity),
            "--mc-rotation-deg": f"{physics.rotation_deg_per_sec}deg",
            "--mc-stability": str(physics.stability),
        },
    }


def build_energy_visual_proof_from_state(state) -> Dict[str, Any]:
    """TrackState → visual proof (presentation helper)."""
    return build_energy_visual_proof(
        economy=state.economy.to_dict(),
        tfps=state.tfps.to_dict(),
        triad=dict(state.triad or {}),
        soul=state.soul.to_dict(),
        unified_labels=state.unified_labels(),
    )
