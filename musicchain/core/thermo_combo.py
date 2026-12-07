"""
Thermo-combo ranking — dynamic composite from TFPS field pressure stack.

Combines field pressure (final / current / resonance), live velocity weight,
boom pressure/glow, and neural activation into a single sort score for Live-313.
"""

from __future__ import annotations

import math
from typing import Any, Dict, Mapping, Sequence

# Composite weights (field-pressure stack dominates)
W_TFPS_FINAL = 0.40
W_TFPS_CURRENT = 0.15
W_TFPS_RESONANCE = 0.10
W_VELOCITY = 0.15
W_BOOM = 0.12
W_GLOW = 0.05
W_NEURAL = 0.03

VELOCITY_SCALE = 150.0
BOOM_PRESSURE_SCALE = 80.0


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value or 0)))


def _norm_tanh(value: float, scale: float) -> float:
    if scale <= 0:
        return 0.0
    return math.tanh(max(0.0, float(value)) / float(scale))


def compute_thermo_combo_score(
    *,
    pressure_final: float = 0.0,
    pressure_current: float = 0.0,
    pressure_resonance: float = 0.0,
    weight_score: float = 0.0,
    boom_pressure: float = 0.0,
    boom_glow: float = 0.0,
    neural_activation: float = 0.0,
) -> float:
    """
    Thermo-combo ∈ roughly [0, 1] — higher = hotter field + stronger live motion.

    TFPS pressures are already bounded [0, 1]; velocity and boom use tanh scaling.
    """
    return round(sum(compute_thermo_combo_components(
        pressure_final=pressure_final,
        pressure_current=pressure_current,
        pressure_resonance=pressure_resonance,
        weight_score=weight_score,
        boom_pressure=boom_pressure,
        boom_glow=boom_glow,
        neural_activation=neural_activation,
    )["contributions"].values()), 6)


def compute_thermo_combo_components(
    *,
    pressure_final: float = 0.0,
    pressure_current: float = 0.0,
    pressure_resonance: float = 0.0,
    weight_score: float = 0.0,
    boom_pressure: float = 0.0,
    boom_glow: float = 0.0,
    neural_activation: float = 0.0,
) -> Dict[str, Any]:
    """Return normalized inputs and weighted contributions for audit/display."""
    normalized = {
        "tfps_final": _clamp01(pressure_final),
        "tfps_current": _clamp01(pressure_current),
        "tfps_resonance": _clamp01(pressure_resonance),
        "velocity": _norm_tanh(weight_score, VELOCITY_SCALE),
        "boom": _norm_tanh(boom_pressure, BOOM_PRESSURE_SCALE),
        "glow": _clamp01(boom_glow),
        "neural": _clamp01(neural_activation),
    }
    weights = {
        "tfps_final": W_TFPS_FINAL,
        "tfps_current": W_TFPS_CURRENT,
        "tfps_resonance": W_TFPS_RESONANCE,
        "velocity": W_VELOCITY,
        "boom": W_BOOM,
        "glow": W_GLOW,
        "neural": W_NEURAL,
    }
    return {
        "normalized": normalized,
        "weights": weights,
        "contributions": {key: normalized[key] * weights[key] for key in weights},
        "weight_sum": round(sum(weights.values()), 12),
        "scale": {"velocity": VELOCITY_SCALE, "boom": BOOM_PRESSURE_SCALE},
    }


def thermo_rank_sort_key(entry: Mapping[str, Any]) -> tuple:
    """Descending thermo-combo; tie-break weight → pressure → track_id (stable, not id-primary)."""
    return (
        -float(entry.get('thermo_combo_score') or 0),
        -float(entry.get('weight_score') or 0),
        -float(entry.get('pressure_final') or 0),
        int(entry.get('track_id') or 0),
    )


def enrich_entry_with_thermo_combo(
    entry: Dict[str, Any],
    *,
    tfps_dict: Mapping[str, Any],
    boom_pressure: float = 0.0,
    boom_glow: float = 0.0,
    neural_activation: float = 0.0,
) -> Dict[str, Any]:
    """Attach TFPS snapshot fields + thermo_combo_score to a live-313 row."""
    p_fin = float(tfps_dict.get('pressure_final') or 0)
    p_cur = float(tfps_dict.get('pressure_current') or 0)
    p_res = float(tfps_dict.get('pressure_resonance') or 0)

    entry['pressure_final'] = round(p_fin, 6)
    entry['pressure_current'] = round(p_cur, 6)
    entry['pressure_resonance'] = round(p_res, 6)
    entry['heat_state'] = tfps_dict.get('heat_state', 'emerging')
    entry['field_state'] = tfps_dict.get('field_state', 'balanced')
    entry['thermo_combo_score'] = compute_thermo_combo_score(
        pressure_final=p_fin,
        pressure_current=p_cur,
        pressure_resonance=p_res,
        weight_score=float(entry.get('weight_score') or 0),
        boom_pressure=boom_pressure,
        boom_glow=boom_glow,
        neural_activation=neural_activation,
    )
    entry['thermo_combo_components'] = compute_thermo_combo_components(
        pressure_final=p_fin,
        pressure_current=p_cur,
        pressure_resonance=p_res,
        weight_score=float(entry.get('weight_score') or 0),
        boom_pressure=boom_pressure,
        boom_glow=boom_glow,
        neural_activation=neural_activation,
    )
    return entry
