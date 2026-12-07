"""
Deterministic Track Field Pressure State (TFPS).

Pure replayable functions — no datetime.now(), no randomness, no cumulative mutation.
All pressure derives from explicit day-bucketed event vectors + versioned constants.

field_pressure_version = 1
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from musicchain.core.thermal_status_labels import STATUS

FIELD_PRESSURE_VERSION = 1

# Stabilization for norm(x) = x / (x + k)
NORM_K = 100.0

# Activity weights (intent hierarchy)
W_PLAYS = 1.00
W_LIKES = 1.25
W_BOOSTS = 1.50
W_COMMENTS = 0.75
W_FOLLOWS = 1.10
W_DOWNLOADS = 1.20
W_TRIAD = 0.40  # listen_triad commits feed TFPS (bridge-bound plays)

# tanh scaling for bounded pressure
TANH_SCALE = 2.5

# Resonance blend: P_final = tanh(α·P_current + β·P_resonance) internally via weighted sum then tanh
ALPHA_CURRENT = 0.68
BETA_RESONANCE = 0.32

# Thermodynamic resource coupling
ALPHA_MCCC = 0.35
BETA_FUEL = 0.25
GAMMA_GAS = 0.25

# 13-day discrete decay kernel (index 0 = today, 12 = oldest)
RESONANCE_WEIGHTS: Tuple[float, ...] = (
    1.00, 0.82, 0.67, 0.55, 0.45,
    0.37, 0.30, 0.24, 0.20, 0.16,
    0.13, 0.10, 0.08,
)

MEMORY_DAYS = len(RESONANCE_WEIGHTS)

# Heat-state bands (P_final)
HEAT_DORMANT_MAX = 0.10
HEAT_EMERGING_MAX = 0.35
HEAT_RESONATING_MAX = 0.75

# Below this P_current, momentum ratio is misleading (divide-by-near-zero)
MOMENTUM_ACTIVITY_FLOOR = 0.01

# Public thermal labels used by library cards and profile XP views.
HEAT_TO_THERMAL_STATE = {
    "saturated": "hot",
    "resonating": "neutral",
    "emerging": "rising",
    "dormant": "cold",
    "frozen": "frozen",
}

THERMAL_STATE_LEVEL = {
    "hot": 3,
    "neutral": 0,
    "rising": 1,
    "cold": -2,
    "frozen": -3,
}

THERMAL_STATE_DISPLAY = {
    state: (STATUS[level][1], f"{STATUS[level][0]} {STATUS[level][1]}")
    for state, level in THERMAL_STATE_LEVEL.items()
}

_THERMAL_TERMS = {
    state: (STATUS[level][2], STATUS[level][3], STATUS[level][4])
    for state, level in THERMAL_STATE_LEVEL.items()
}


def thermal_state_from_heat_state(heat_state: str) -> str:
    """Map a TFPS heat state to the public five-state thermal label."""
    return HEAT_TO_THERMAL_STATE.get(str(heat_state or "").strip().lower(), "cold")


def thermal_badge_fields(thermal_state: str) -> Dict[str, str]:
    """Template-ready label, badge and CSS state for one thermal state."""
    key = thermal_state if thermal_state in THERMAL_STATE_DISPLAY else "cold"
    label, badge = THERMAL_STATE_DISPLAY[key]
    pressure, velocity, direction = _THERMAL_TERMS[key]
    return {
        "thermal_state": key,
        "thermal_label": label,
        "thermal_badge": badge,
        "thermal_pressure_name": pressure,
        "thermal_velocity_name": velocity,
        "thermal_direction": direction,
    }


def heat_state_from_pressure(pressure_final: float) -> Tuple[str, str]:
    p = float(pressure_final)
    if p < HEAT_DORMANT_MAX:
        return "dormant", "❄ Dormant"
    if p < HEAT_EMERGING_MAX:
        return "emerging", "🌱 Emerging"
    if p < HEAT_RESONATING_MAX:
        return "resonating", "🔥 Resonating"
    return "saturated", "☀ Saturated"


def momentum_display_fields(pressure_current: float, pressure_final: float) -> Dict[str, Any]:
    """
    Human-readable momentum — avoids misleading 100000× when today's activity ≈ 0.
    """
    p_cur = float(pressure_current)
    p_fin = float(pressure_final)
    denom = p_cur if p_cur > 1e-6 else 1e-6
    ratio = p_fin / denom

    if p_cur < MOMENTUM_ACTIVITY_FLOOR:
        if p_fin < 0.01:
            mode = "dormant"
            label = "❄ Completely Dormant"
        else:
            mode = "memory_driven"
            label = "🫧 History Dominated"
    else:
        mode = "activity_driven"
        label = f"{ratio:.2f}×"

    return {
        "momentum_mode": mode,
        "momentum_label": label,
        "momentum_display": label,
        "pressure_ratio": round(ratio, 6),
    }


def field_state_fields(pressure_current: float, pressure_resonance: float) -> Dict[str, str]:
    """Whether the field is driven by today's activity or historical memory."""
    p_cur = float(pressure_current)
    p_res = float(pressure_resonance)
    if p_cur < 0.01 and p_res < 0.01:
        return {"field_state": "dormant", "field_state_label": "❄ Completely Dormant"}
    if p_res > p_cur:
        return {"field_state": "memory_dominated", "field_state_label": "🫧 Memory Dominated"}
    if p_cur > p_res:
        return {"field_state": "activity_driven", "field_state_label": "⚡ Activity Driven"}
    return {"field_state": "balanced", "field_state_label": "⚖️ Balanced"}


@dataclass(frozen=True, slots=True)
class TrackDayEvents:
    """Per-day event counts for one track (bucketed, deterministic)."""

    day_label: str  # YYYY-MM-DD
    plays: int = 0
    likes: int = 0
    boosts: int = 0
    comments: int = 0
    follows: int = 0
    downloads: int = 0
    triad_commits: int = 0
    triad_stabilizer_sum: float = 0.0

    def as_dict(self) -> Dict[str, Any]:
        return {
            "day_label": self.day_label,
            "plays": self.plays,
            "likes": self.likes,
            "boosts": self.boosts,
            "comments": self.comments,
            "follows": self.follows,
            "downloads": self.downloads,
            "triad_commits": self.triad_commits,
            "triad_stabilizer_avg": round(
                self.triad_stabilizer_sum / self.triad_commits, 6
            ) if self.triad_commits else 0.0,
        }


@dataclass(frozen=True, slots=True)
class TrackFieldPressureState:
    """Replayable TFPS snapshot for one track at one day_index."""

    version: int
    track_id: int
    day_index: int
    day_label: str
    activity_current: float
    pressure_current: float
    pressure_resonance: float
    pressure_final: float
    activity_series: Tuple[float, ...] = field(default_factory=tuple)

    def as_dict(self) -> Dict[str, Any]:
        heat_state, heat_badge = heat_state_from_pressure(self.pressure_final)
        momentum = momentum_display_fields(self.pressure_current, self.pressure_final)
        field_state = field_state_fields(self.pressure_current, self.pressure_resonance)

        return {
            "field_pressure_version": self.version,
            "track_id": self.track_id,
            "day_index": self.day_index,
            "day_label": self.day_label,
            "activity_current": round(self.activity_current, 8),
            "pressure_current": round(self.pressure_current, 8),
            "pressure_resonance": round(self.pressure_resonance, 8),
            "pressure_final": round(self.pressure_final, 8),
            "heat_state": heat_state,
            "heat_badge": heat_badge,
            "activity_series": [round(a, 8) for a in self.activity_series],
            "resonance_weights": list(RESONANCE_WEIGHTS),
            "alpha_current": ALPHA_CURRENT,
            "beta_resonance": BETA_RESONANCE,
            **momentum,
            **field_state,
        }


def norm_count(value: float, k: float = NORM_K) -> float:
    x = max(0.0, float(value))
    return x / (x + float(k))


def activity_energy(events: TrackDayEvents) -> float:
    """Deterministic weighted activity energy for one day bucket."""
    triad_avg = (
        float(events.triad_stabilizer_sum) / float(events.triad_commits)
        if events.triad_commits
        else 0.0
    )
    return (
        W_PLAYS * norm_count(events.plays)
        + W_LIKES * norm_count(events.likes)
        + W_BOOSTS * norm_count(events.boosts)
        + W_COMMENTS * norm_count(events.comments)
        + W_FOLLOWS * norm_count(events.follows)
        + W_DOWNLOADS * norm_count(events.downloads)
        + W_TRIAD * norm_count(events.triad_commits)
        + 0.08 * triad_avg * norm_count(events.triad_commits)
    )


def field_pressure_from_activity(activity: float) -> float:
    """Bounded pressure P ∈ (0, 1) via tanh."""
    a = max(0.0, float(activity))
    return math.tanh(a * TANH_SCALE)


def build_activity_series(
    day_events: Sequence[TrackDayEvents],
    day_index: int,
) -> Tuple[float, ...]:
    """
    Map ordered day_events (oldest→newest) to activity energies aligned with day_index.

    day_index is the index of "today" in the 13-day window (typically 12).
    """
    n = len(day_events)
    if n == 0:
        return tuple()
    energies = tuple(activity_energy(d) for d in day_events)
    return energies


def resonance_pressure(activity_series: Sequence[float], day_index: int) -> float:
    """
    Discrete memory kernel: P_resonance(t) = Σ A[t-i] * weight[i]

    day_index points at the current day in the series (last element when series length matches).
    """
    if not activity_series:
        return 0.0
    idx = min(max(0, int(day_index)), len(activity_series) - 1)
    total = 0.0
    for lag, weight in enumerate(RESONANCE_WEIGHTS):
        src = idx - lag
        if src < 0:
            break
        total += float(activity_series[src]) * float(weight)
    return total


def final_field_pressure(
    activity_current: float,
    activity_series: Sequence[float],
    day_index: int,
) -> Tuple[float, float, float]:
    """
    P_final = tanh(α·P_current + β·P_resonance_mapped)

    Resonance is activity-weighted memory; both paths are bounded before tanh.
    """
    p_current = field_pressure_from_activity(activity_current)
    p_res_raw = resonance_pressure(activity_series, day_index)
    # Map resonance activity sum into same pressure scale as current
    p_resonance = field_pressure_from_activity(p_res_raw)
    blended = ALPHA_CURRENT * p_current + BETA_RESONANCE * p_resonance
    p_final = math.tanh(blended * TANH_SCALE)
    return p_current, p_resonance, p_final


def apply_pressure_to_resources(
    base_mccc: float,
    base_fuel: float,
    base_gas: float,
    pressure: float,
) -> Tuple[float, float, float]:
    """Thermodynamic transform — deterministic, bounded."""
    p = max(0.0, min(1.0, float(pressure)))
    mccc = float(base_mccc) * (1.0 + ALPHA_MCCC * p)
    fuel = max(0.0, float(base_fuel) * (1.0 - BETA_FUEL * p))
    gas = max(0.0, float(base_gas) * (1.0 - GAMMA_GAS * p))
    return mccc, fuel, gas


def compute_track_field_pressure_state(
    track_id: int,
    day_events: Sequence[TrackDayEvents],
    day_index: Optional[int] = None,
) -> TrackFieldPressureState:
    """
    Full TFPS from an ordered day_events series (oldest → newest).

    Rule C: caller must pass events sorted by (day_label, track_id).
    """
    if not day_events:
        return TrackFieldPressureState(
            version=FIELD_PRESSURE_VERSION,
            track_id=int(track_id),
            day_index=0,
            day_label="",
            activity_current=0.0,
            pressure_current=0.0,
            pressure_resonance=0.0,
            pressure_final=0.0,
            activity_series=tuple(),
        )

    idx = int(day_index) if day_index is not None else len(day_events) - 1
    idx = min(max(0, idx), len(day_events) - 1)
    series = build_activity_series(day_events, idx)
    activity_current = series[idx] if series else 0.0
    p_cur, p_res, p_fin = final_field_pressure(activity_current, series, idx)

    return TrackFieldPressureState(
        version=FIELD_PRESSURE_VERSION,
        track_id=int(track_id),
        day_index=idx,
        day_label=day_events[idx].day_label,
        activity_current=activity_current,
        pressure_current=p_cur,
        pressure_resonance=p_res,
        pressure_final=p_fin,
        activity_series=series,
    )


def apply_field_pressure_to_role_bundle(
    roles: Mapping[str, Mapping[str, float]],
    pressure: float,
) -> Dict[str, Dict[str, float]]:
    """Apply pressure transform to listener/creator/chain role dicts."""
    out: Dict[str, Dict[str, float]] = {}
    for role, vals in roles.items():
        m, f, g = apply_pressure_to_resources(
            vals.get("mccc", 0.0),
            vals.get("fuel", 0.0),
            vals.get("gas", 0.0),
            pressure,
        )
        out[role] = {"mccc": m, "fuel": f, "gas": g}
    return out


def apply_field_pressure_to_metrics(
    metrics: Dict[str, Any],
    tfps: TrackFieldPressureState,
) -> Dict[str, Any]:
    """
    Return a copy of track metrics with field pressure applied to roles + totals.

    Preserves base resources under metrics['base_totals'] and metrics['roles_base'].
    """
    result = dict(metrics)
    roles = metrics.get("roles") or {}
    totals = metrics.get("totals") or {}

    result["roles_base"] = {
        role: dict(vals) for role, vals in roles.items()
    }
    result["base_totals"] = dict(totals)

    pressured_roles = apply_field_pressure_to_role_bundle(roles, tfps.pressure_final)
    result["roles"] = pressured_roles

    m, f, g = apply_pressure_to_resources(
        totals.get("mccc", 0.0),
        totals.get("fuel", 0.0),
        totals.get("gas", 0.0),
        tfps.pressure_final,
    )
    result["totals"] = {"mccc": m, "fuel": f, "gas": g}

    mccc_sum = sum(v["mccc"] for v in pressured_roles.values())
    fuel_sum = sum(v["fuel"] for v in pressured_roles.values())
    gas_sum = sum(v["gas"] for v in pressured_roles.values())
    result["roi"] = float(mccc_sum * 3 - (fuel_sum + gas_sum))

    result["field_pressure"] = tfps.as_dict()
    return result
