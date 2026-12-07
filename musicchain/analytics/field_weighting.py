"""
Field weighting — energy index, anomalies, correlations, role classification.

Consumes TAF + optional history only (no raw soul/view JSON).
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Mapping, Optional, Sequence


def _num(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _int(value: Any, default: int = 0) -> int:
    try:
        if value is None:
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def compute_field_energy_score(frame: Mapping[str, Any]) -> float:
    """
    Single normalized field energy score (0–1) for cross-track comparison.

    Compresses net MCCC equivalent, TFPS pressure, stability, and triad density.
    """
    net = _num(frame.get("net_equivalent_mccc"))
    pressure = _num(frame.get("tfps_pressure"))
    stability = _num(frame.get("stability"))
    density = _num(frame.get("triad_density"))
    momentum = abs(_num(frame.get("momentum")))

    net_norm = _clamp01(math.log1p(max(net, 0.0)) / math.log1p(0.01))
    composite = (
        0.35 * net_norm
        + 0.25 * _clamp01(pressure)
        + 0.20 * _clamp01(stability)
        + 0.12 * _clamp01(density)
        + 0.08 * _clamp01(momentum)
    )
    return round(composite, 6)


def _rolling_volatility(values: Sequence[float], window: int = 5) -> List[float]:
    out: List[float] = []
    for i in range(len(values)):
        start = max(0, i - window + 1)
        chunk = [float(v) for v in values[start : i + 1]]
        if len(chunk) < 2:
            out.append(0.0)
            continue
        mean = sum(chunk) / len(chunk)
        var = sum((x - mean) ** 2 for x in chunk) / len(chunk)
        out.append(round(math.sqrt(var), 8))
    return out


def detect_field_anomalies(
    frame: Mapping[str, Any],
    history: Optional[Mapping[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Anomaly flags for disproportionate burn or decoupled inflow."""
    anomalies: List[Dict[str, Any]] = []
    listenings = max(_int(frame.get("listenings")), 1)
    playtime = max(_num(frame.get("playtime")), 1.0)

    chain_gas = max(0.0, _num(frame.get("chain_gas")))
    chain_burn = _num(frame.get("chain_burn_total"))
    listener_mccc = _num(frame.get("listener_mccc"))
    mccc_per_listen = listener_mccc / listenings
    gas_per_listen = chain_gas / listenings

    if gas_per_listen > 0 and mccc_per_listen > 0:
        burn_ratio = gas_per_listen / max(mccc_per_listen, 1e-12)
        if burn_ratio > 50.0:
            anomalies.append({
                "id": "gas_burn_disproportionate",
                "severity": "high",
                "label": "Gas burn disproportionate to MCCC inflow",
                "ratio": round(burn_ratio, 4),
            })

    mccc_per_play_sec = listener_mccc / playtime
    listen_density = listenings / playtime
    if listen_density > 0.05 and mccc_per_play_sec < listen_density * 1e-6:
        anomalies.append({
            "id": "mccc_listen_decouple",
            "severity": "medium",
            "label": "MCCC inflow decoupled from listen density",
        })

    hist = dict(history or {})
    boosts = hist.get("boosts")
    pressure = hist.get("pressure_final")
    if isinstance(boosts, list) and isinstance(pressure, list) and len(boosts) == len(pressure):
        vol = _rolling_volatility(pressure, window=5)
        for i, b in enumerate(boosts):
            if int(b or 0) > 0 and i < len(vol) and vol[i] > 0.15:
                anomalies.append({
                    "id": "boost_volatility_spike",
                    "severity": "medium",
                    "label": f"Boost event near TFPS volatility spike ({hist.get('labels', [''])[i]})",
                    "index": i,
                })
                break

    if chain_burn > listener_mccc * 2 and listener_mccc > 0:
        anomalies.append({
            "id": "chain_over_absorb",
            "severity": "low",
            "label": "Chain absorption exceeds listener MCCC signal",
            "chain_burn": round(chain_burn, 8),
        })

    return anomalies


def classify_field_roles(frame: Mapping[str, Any]) -> Dict[str, Any]:
    """
    Who drains / stabilizes / generates vs sinks energy in the coupled field.
    """
    listener_mccc = _num(frame.get("listener_mccc"))
    creator_mccc = _num(frame.get("creator_mccc"))
    creator_gas = _num(frame.get("creator_gas"))
    chain_burn = _num(frame.get("chain_burn_total"))
    chain_mccc = _num(frame.get("chain_mccc"))
    stability = _num(frame.get("stability"))

    draining: List[str] = []
    stabilizing: List[str] = []

    if listener_mccc > creator_mccc and listener_mccc > chain_mccc:
        stabilizing.append("listener")
    if creator_gas < 0 or abs(creator_gas) > listener_mccc * 0.5:
        draining.append("creator")
    if chain_burn > listener_mccc * 0.3:
        stabilizing.append("chain")
    if chain_mccc > creator_mccc:
        stabilizing.append("chain_mccc")

    net_inflow = listener_mccc + creator_mccc - abs(creator_gas)
    if net_inflow > chain_burn and stability >= 0.4:
        field_class = "energy_generator"
    elif chain_burn > net_inflow * 1.5:
        field_class = "energy_sink"
    elif stability >= 0.5:
        field_class = "stabilizer"
    else:
        field_class = "volatile_drainer"

    return {
        "field_class": field_class,
        "draining_roles": draining,
        "stabilizing_roles": stabilizing,
        "net_inflow_mccc": round(net_inflow, 10),
        "chain_absorption": round(chain_burn, 10),
    }


def enrich_frame_with_field_physics(
    frame: Dict[str, Any],
    history: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    out = dict(frame)
    out["field_energy_score"] = compute_field_energy_score(frame)
    out["field_roles"] = classify_field_roles(frame)
    out["anomalies"] = detect_field_anomalies(frame, history)
    return out


def build_correlation_charts(
    frame: Mapping[str, Any],
    hist: Mapping[str, Any],
    labels: Sequence[str],
    *,
    hist_or_snapshot,
) -> Dict[str, Any]:
    """Correlation-layer chart definitions (scatter + efficiency + volatility)."""
    from musicchain.analytics.progression_history import align_history_series

    n = len(labels)
    mccc_pts = align_history_series(labels, hist.get("mccc"), _num(frame.get("mccc")))
    gas_raw = hist.get("chain_gas") or hist.get("gas_equiv")
    gas_pts = align_history_series(labels, gas_raw, _num(frame.get("gas_equiv")))
    scatter_points = [
        {"x": round(_num(mccc_pts[i]), 10), "y": round(_num(gas_pts[i]), 10)}
        for i in range(n)
    ]

    playtime_pts = align_history_series(
        labels,
        hist.get("playtime_daily") or hist.get("playtime"),
        _num(frame.get("playtime")),
    )
    creator_yield = align_history_series(
        labels, hist.get("creator_mccc"), _num(frame.get("creator_mccc"))
    )
    listener_signal = align_history_series(
        labels, hist.get("listener_mccc"), _num(frame.get("listener_mccc"))
    )
    efficiency = []
    for i in range(n):
        pt = max(_num(playtime_pts[i]), 1.0)
        eff = creator_yield[i] / max(_num(listener_signal[i]), 1e-12) / pt * 1000.0
        efficiency.append(round(eff, 8))

    boosts = align_history_series(labels, hist.get("boosts"), 0, as_int=True)
    pressure = align_history_series(
        labels, hist.get("pressure_final"), _num(frame.get("tfps_pressure"))
    )
    volatility = _rolling_volatility(pressure, window=5)
    if len(volatility) < n:
        volatility = align_history_series(labels, volatility, 0.0)
    elif len(volatility) > n:
        volatility = volatility[-n:]

    stability_pts = align_history_series(labels, hist.get("stability"), _num(frame.get("stability")))
    triad_density_pts = align_history_series(
        labels, hist.get("triad_density"), _num(frame.get("triad_density"))
    )

    energy_index = []
    for i in range(n):
        snap = {
            "net_equivalent_mccc": _num(mccc_pts[i]),
            "tfps_pressure": _num(pressure[i]),
            "stability": _num(stability_pts[i]),
            "triad_density": _num(triad_density_pts[i]),
            "momentum": _num(frame.get("momentum")),
        }
        energy_index.append(compute_field_energy_score(snap))

    return {
        "mccc_gas_correlation": {
            "id": "mccc_gas_correlation",
            "type": "scatter",
            "title": "MCCC ↔ Gas Burn",
            "description": "Coupled inflow vs chain pressure (per snapshot)",
            "group": "correlation",
            "points": scatter_points,
            "x": {"label": "MCCC", "unit": "mccc"},
            "y": {"label": "Gas / burn", "unit": "gas"},
        },
        "listener_creator_efficiency": {
            "id": "listener_creator_efficiency",
            "type": "line",
            "title": "Listener Duration ↔ Creator Yield",
            "description": "Creator net yield efficiency vs listener activation",
            "group": "correlation",
            "x": {"key": "time", "labels": list(labels)},
            "series": [
                {
                    "key": "efficiency",
                    "label": "Creator yield / listener MCCC (×1k)",
                    "data": efficiency,
                },
            ],
        },
        "boost_volatility": {
            "id": "boost_volatility",
            "type": "line",
            "title": "Boost Events ↔ TFPS Volatility",
            "description": "Short-term field volatility vs boost spikes",
            "group": "correlation",
            "x": {"key": "time", "labels": list(labels)},
            "series": [
                {
                    "key": "boosts",
                    "label": "Boosts",
                    "data": boosts,
                },
                {
                    "key": "volatility",
                    "label": "TFPS volatility (σ)",
                    "data": volatility,
                },
            ],
        },
        "field_energy_index": {
            "id": "field_energy_index",
            "type": "line",
            "title": "Field Energy Index",
            "description": "Normalized 0–1 coupled field score",
            "group": "correlation",
            "x": {"key": "time", "labels": list(labels)},
            "series": [
                {
                    "key": "field_energy",
                    "label": "Field energy",
                    "data": energy_index,
                },
            ],
            "snapshot": [{"key": "score", "label": "Now", "value": energy_index[-1] if energy_index else 0}],
        },
    }


def parse_field_weight(raw: Any, default: float = 1.0) -> float:
    """Reaction → field weight (e.g. +3/1 → 3.0 activation bias)."""
    try:
        w = float(raw)
    except (TypeError, ValueError):
        return default
    return round(max(0.25, min(5.0, w)), 3)
