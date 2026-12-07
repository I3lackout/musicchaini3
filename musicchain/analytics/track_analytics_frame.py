"""
Track Analytics Frame (TAF) — normalization layer for all charts.

Charts and UI renderers consume TAF only — never raw soul/view/energy JSON.

    TrackState → build_analytics_frame_from_state() → TAF
    TAF → build_chart_series() → chart primitives (Chart.js-ready config)
"""

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional, Sequence

from musicchain.core.track_state import TrackState
from musicchain.presentation.energy_bundle import (
    EnergyBundle,
    build_energy_visual_proof_from_state,
    compute_energy_physics,
)
from musicchain.analytics.role_economics import (
    build_attention_conversion,
    build_attention_source,
    build_reward_insight,
    build_settlement_insight,
    role_economy_from_interaction,
    role_snapshot_flat,
)
from musicchain.analytics.field_weighting import (
    build_correlation_charts,
    enrich_frame_with_field_physics,
    parse_field_weight,
)
from musicchain.analytics.progression_history import align_history_series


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


def _momentum_scalar(tfps: Mapping[str, Any]) -> float:
    """Numeric momentum from TFPS (display label is presentation-only)."""
    label = str(tfps.get("momentum_display") or tfps.get("momentum_label") or "").lower()
    if "rising" in label or "expand" in label:
        return 1.0
    if "falling" in label or "cool" in label:
        return -1.0
    if "stable" in label or "balanced" in label:
        return 0.0
    return _num(tfps.get("pressure_final")) - _num(tfps.get("pressure_current"))


def build_analytics_frame_from_state(state: TrackState) -> Dict[str, Any]:
    """Canonical TAF from reducer state — no identity strings."""
    tfps = state.tfps.to_dict()
    interaction = state.interaction.to_dict()
    triad = dict(state.triad or {})
    econ = state.economy.to_dict()

    bundle = EnergyBundle.from_economy(
        mccc=econ.get("mccc"),
        fuel=econ.get("fuel"),
        gas=econ.get("gas"),
    )
    stabilizer = _num(
        state.unified_labels().get("stabilizer")
        or triad.get("avg_stabilizer")
        or state.soul.avg_stabilizer
    )
    physics = compute_energy_physics(
        bundle,
        stabilizer=stabilizer,
        repeat_ratio=_num(triad.get("repeat_ratio")),
        field_state=str(tfps.get("field_state") or ""),
        field_state_label=str(tfps.get("field_state_label") or ""),
    )

    density_pct = state.triad_density_pct()
    roles = role_economy_from_interaction(interaction)
    role_flat = role_snapshot_flat(roles)
    return {
        "schema": "track_analytics_frame_v1",
        "track_id": int(state.track_id),
        "as_of": str(state.as_of),
        "roles": roles,
        "mccc": round(bundle.mccc, 8),
        "fuel": round(bundle.fuel, 8),
        "gas": round(bundle.gas, 8),
        "fuel_equiv": round(bundle.fuel_equiv, 8),
        "gas_equiv": round(bundle.gas_equiv, 8),
        "net_equivalent_mccc": round(bundle.total_equivalent_mccc, 8),
        "tfps_pressure": round(_num(tfps.get("pressure_final")), 6),
        "tfps_resonance": round(_num(tfps.get("pressure_resonance")), 6),
        "tfps_current": round(_num(tfps.get("pressure_current")), 6),
        "stability": round(physics.stability, 6),
        "momentum": round(_momentum_scalar(tfps), 6),
        "listenings": _int(interaction.get("listenings")),
        "playtime": round(_num(interaction.get("playtime")), 4),
        "likes": _int(interaction.get("likes")),
        "boosts": _int(interaction.get("boosts")),
        "follows": _int(interaction.get("follows")),
        "downloads": _int(interaction.get("downloads")),
        "comments": _int(interaction.get("comments")),
        "triad_commits": _int(interaction.get("triad_commits_13d")),
        "triad_density": round(density_pct / 100.0, 4),
        "triad_density_pct": density_pct,
        "repeat_ratio": round(_num(triad.get("repeat_ratio")), 4),
        "unique_listeners": _int(triad.get("unique_listeners")),
        "avg_stabilizer": round(stabilizer, 4),
        "field_state": str(tfps.get("field_state") or ""),
        "field_state_label": str(tfps.get("field_state_label") or ""),
        **role_flat,
    }


def build_analytics_frame(bundle: Mapping[str, Any]) -> Dict[str, Any]:
    """
    Extract TAF from a composite bundle (view / soul / projection payload).

    Prefer ``build_analytics_frame_from_state`` when TrackState is available.
    """
    state_blob = bundle.get("state")
    if isinstance(state_blob, Mapping) and state_blob.get("tfps"):
        tfps = dict(state_blob.get("tfps") or {})
        interaction = dict(state_blob.get("interaction") or {})
        triad = dict(state_blob.get("triad") or {})
        econ = dict(state_blob.get("economy") or {})
        soul = dict(state_blob.get("soul") or {})
        track_id = state_blob.get("track_id", bundle.get("track_id"))
        as_of = state_blob.get("as_of", bundle.get("as_of"))
        density_pct = _int(
            soul.get("triad_density_pct") or state_blob.get("triad_density_pct")
        )
    else:
        tfps = dict(bundle.get("tfps") or {})
        interaction = dict(bundle.get("interaction") or {})
        triad = dict(bundle.get("triad") or bundle.get("triad_metrics") or {})
        econ = dict(bundle.get("economy") or {})
        soul = dict(bundle.get("soul") or {})
        track_id = bundle.get("track_id")
        as_of = bundle.get("as_of") or tfps.get("as_of")
        density_pct = _int(
            bundle.get("triad_density_pct") or soul.get("triad_density_pct")
        )

    energy = dict(bundle.get("energy_proof") or {})
    eb = energy.get("bundle") or {}
    phys = energy.get("physics") or {}

    bundle_obj = EnergyBundle.from_economy(
        mccc=econ.get("mccc"),
        fuel=econ.get("fuel"),
        gas=econ.get("gas"),
    )
    stabilizer = _num(
        (bundle.get("unified_labels") or {}).get("stabilizer")
        or triad.get("avg_stabilizer")
        or soul.get("avg_stabilizer")
    )
    if not phys and stabilizer:
        phys = compute_energy_physics(
            bundle_obj,
            stabilizer=stabilizer,
            repeat_ratio=_num(triad.get("repeat_ratio")),
            field_state=str(tfps.get("field_state") or ""),
            field_state_label=str(tfps.get("field_state_label") or ""),
        ).to_dict()

    roles = role_economy_from_interaction(interaction)
    role_flat = role_snapshot_flat(roles)
    return {
        "schema": "track_analytics_frame_v1",
        "track_id": _int(track_id),
        "as_of": str(as_of or ""),
        "roles": roles,
        "mccc": round(bundle_obj.mccc, 8),
        "fuel": round(bundle_obj.fuel, 8),
        "gas": round(bundle_obj.gas, 8),
        "fuel_equiv": round(bundle_obj.fuel_equiv, 8),
        "gas_equiv": round(bundle_obj.gas_equiv, 8),
        "net_equivalent_mccc": round(
            _num(eb.get("total_equivalent_mccc"), bundle_obj.total_equivalent_mccc),
            8,
        ),
        "tfps_pressure": round(_num(tfps.get("pressure_final")), 6),
        "tfps_resonance": round(_num(tfps.get("pressure_resonance")), 6),
        "tfps_current": round(_num(tfps.get("pressure_current")), 6),
        "stability": round(_num(phys.get("stability"), stabilizer * 0.5), 6),
        "momentum": round(_momentum_scalar(tfps), 6),
        "listenings": _int(interaction.get("listenings")),
        "playtime": round(_num(interaction.get("playtime")), 4),
        "likes": _int(interaction.get("likes")),
        "triad_commits": _int(interaction.get("triad_commits_13d")),
        "triad_density": round(density_pct / 100.0, 4),
        "triad_density_pct": density_pct,
        "repeat_ratio": round(_num(triad.get("repeat_ratio")), 4),
        "unique_listeners": _int(triad.get("unique_listeners")),
        "avg_stabilizer": round(stabilizer, 4),
        "field_state": str(tfps.get("field_state") or ""),
        "field_state_label": str(tfps.get("field_state_label") or ""),
        **role_flat,
    }


def _series_point(key: str, label: str, value: float, *, role: str = "") -> Dict[str, Any]:
    return {
        "key": key,
        "label": label,
        "value": round(float(value), 8),
        "role": role,
    }


def build_chart_series(
    frame: Mapping[str, Any],
    *,
    history: Optional[Mapping[str, Any]] = None,
    field_weight: float = 1.0,
    triad_events: Optional[Sequence[Mapping[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Chart model definitions — primitives for Chart.js / McCC renderers.

    ``history`` optional: progression labels + arrays (from chain progression).
    """
    hist = dict(history or {})
    labels = list(hist.get("labels") or [frame.get("as_of") or "now"])
    multi_point = len(labels) > 1

    int_hist_keys = frozenset({"listenings", "likes", "triad_commits", "boosts"})

    def hist_or_snapshot(key: str, snapshot: float) -> list:
        return align_history_series(
            labels,
            hist.get(key),
            snapshot,
            as_int=key in int_hist_keys,
        )

    interaction_chart_type = "line" if multi_point else "bar"
    interaction_x = (
        {"key": "time", "labels": labels}
        if multi_point
        else {"key": "metric", "labels": ["Listenings", "Likes", "Triad commits"]}
    )
    interaction_series = (
        [
            {
                "key": "listenings",
                "label": "Listenings",
                "data": hist_or_snapshot("listenings", _int(frame.get("listenings"))),
            },
            {
                "key": "likes",
                "label": "Likes",
                "data": hist_or_snapshot("likes", _int(frame.get("likes"))),
            },
            {
                "key": "triad_commits",
                "label": "Triad commits",
                "data": hist_or_snapshot("triad_commits", _int(frame.get("triad_commits"))),
            },
        ]
        if multi_point
        else [
            {
                "key": "interaction",
                "label": "Count",
                "data": [
                    _int(frame.get("listenings")),
                    _int(frame.get("likes")),
                    _int(frame.get("triad_commits")),
                ],
            },
        ]
    )

    charts: Dict[str, Any] = {
        "energy_flow": {
            "id": "energy_flow",
            "type": "stacked_area",
            "title": "McCC Energy Flow",
            "description": "MCCC output vs fuel/gas convertible pressure",
            "x": {"key": "time", "labels": labels},
            "y": {"unit": "mccc_equivalent"},
            "series": [
                {
                    "key": "mccc",
                    "label": "MCCC",
                    "role": "output",
                    "data": hist_or_snapshot("mccc", _num(frame.get("mccc"))),
                },
                {
                    "key": "fuel_equiv",
                    "label": "Fuel (eq)",
                    "role": "pressure",
                    "data": hist_or_snapshot("fuel_equiv", _num(frame.get("fuel_equiv"))),
                },
                {
                    "key": "gas_equiv",
                    "label": "Gas (eq)",
                    "role": "pressure",
                    "data": hist_or_snapshot("gas_equiv", _num(frame.get("gas_equiv"))),
                },
            ],
            "snapshot": [
                _series_point("mccc", "MCCC", _num(frame.get("mccc")), role="output"),
                _series_point("fuel_equiv", "Fuel eq", _num(frame.get("fuel_equiv")), role="pressure"),
                _series_point("gas_equiv", "Gas eq", _num(frame.get("gas_equiv")), role="pressure"),
                _series_point(
                    "net_equivalent_mccc",
                    "Net chain value",
                    _num(frame.get("net_equivalent_mccc")),
                    role="total",
                ),
            ],
        },
        "tfps_field": {
            "id": "tfps_field",
            "type": "line",
            "title": "TFPS Field",
            "description": "Pressure / resonance — stability evolution",
            "x": {"key": "time", "labels": labels},
            "y": {"unit": "pressure", "min": 0, "max": 1},
            "series": [
                {
                    "key": "tfps_pressure",
                    "label": "P_final",
                    "data": hist_or_snapshot("pressure_final", _num(frame.get("tfps_pressure"))),
                },
                {
                    "key": "tfps_resonance",
                    "label": "P_resonance",
                    "data": hist_or_snapshot("pressure_resonance", _num(frame.get("tfps_resonance"))),
                },
                {
                    "key": "stability",
                    "label": "Stability",
                    "data": hist_or_snapshot("stability", _num(frame.get("stability"))),
                },
            ],
            "snapshot": [
                _series_point("tfps_pressure", "P_final", _num(frame.get("tfps_pressure"))),
                _series_point("tfps_resonance", "P_resonance", _num(frame.get("tfps_resonance"))),
                _series_point("stability", "Stability", _num(frame.get("stability"))),
                _series_point("momentum", "Momentum", _num(frame.get("momentum"))),
            ],
            "meta": {
                "field_state": frame.get("field_state"),
                "field_state_label": frame.get("field_state_label"),
            },
        },
        "interaction_growth": {
            "id": "interaction_growth",
            "type": interaction_chart_type,
            "title": "Interaction Growth",
            "description": "Adoption and engagement density",
            "x": interaction_x,
            "series": interaction_series,
            "snapshot": [
                _series_point("listenings", "Listenings", _int(frame.get("listenings"))),
                _series_point("likes", "Likes", _int(frame.get("likes"))),
                _series_point("triad_commits", "Triad commits", _int(frame.get("triad_commits"))),
                _series_point("playtime", "Playtime (s)", _num(frame.get("playtime"))),
            ],
        },
        "triad_structure": {
            "id": "triad_structure",
            "type": "radar",
            "title": "Triad Structure",
            "description": "Cultural compression and loop formation",
            "series": [
                {
                    "key": "structure",
                    "label": "Triad signals",
                    "data": [
                        _num(frame.get("triad_density")),
                        _num(frame.get("repeat_ratio")),
                        min(1.0, _int(frame.get("unique_listeners")) / 100.0),
                        _num(frame.get("avg_stabilizer")),
                    ],
                    "axis_labels": [
                        "Triad density",
                        "Repeat ratio",
                        "Listeners (norm)",
                        "Stabilizer",
                    ],
                },
            ],
            "snapshot": [
                _series_point("triad_density", "Triad density", _num(frame.get("triad_density"))),
                _series_point("repeat_ratio", "Repeat ratio", _num(frame.get("repeat_ratio"))),
                _series_point("unique_listeners", "Unique listeners", _int(frame.get("unique_listeners"))),
                _series_point("avg_stabilizer", "Stabilizer", _num(frame.get("avg_stabilizer"))),
            ],
        },
        "soul_evolution": {
            "id": "soul_evolution",
            "type": "line",
            "title": "Soul / Triad Evolution",
            "description": "Stabilizer, repeat ratio, triad density over time",
            "x": {"key": "time", "labels": labels},
            "y": {"unit": "ratio", "min": 0, "max": 1},
            "series": [
                {
                    "key": "avg_stabilizer",
                    "label": "Stabilizer",
                    "data": hist_or_snapshot("avg_stabilizer", _num(frame.get("avg_stabilizer"))),
                },
                {
                    "key": "repeat_ratio",
                    "label": "Repeat ratio",
                    "data": hist_or_snapshot("repeat_ratio", _num(frame.get("repeat_ratio"))),
                },
                {
                    "key": "triad_density",
                    "label": "Triad density",
                    "data": hist_or_snapshot("triad_density", _num(frame.get("triad_density"))),
                },
            ],
            "snapshot": [
                _series_point("avg_stabilizer", "Stabilizer", _num(frame.get("avg_stabilizer"))),
                _series_point("repeat_ratio", "Repeat ratio", _num(frame.get("repeat_ratio"))),
                _series_point("triad_density", "Triad density", _num(frame.get("triad_density"))),
            ],
        },
        "listener_flow": {
            "id": "listener_flow",
            "type": "line",
            "title": "Listener Leg",
            "description": "MCCC / fuel / gas — activist listener economics",
            "group": "listener",
            "x": {"key": "time", "labels": labels},
            "series": [
                {
                    "key": "listener_mccc",
                    "label": "MCCC",
                    "data": hist_or_snapshot("listener_mccc", _num(frame.get("listener_mccc"))),
                },
                {
                    "key": "listener_fuel",
                    "label": "Fuel",
                    "data": hist_or_snapshot("listener_fuel", _num(frame.get("listener_fuel"))),
                },
                {
                    "key": "listener_gas",
                    "label": "Gas",
                    "data": hist_or_snapshot("listener_gas", _num(frame.get("listener_gas"))),
                },
            ],
        },
        "creator_flow": {
            "id": "creator_flow",
            "type": "line",
            "title": "Creator Leg",
            "description": "MCCC / fuel / gas — creator economics",
            "group": "creator",
            "x": {"key": "time", "labels": labels},
            "series": [
                {
                    "key": "creator_mccc",
                    "label": "MCCC",
                    "data": hist_or_snapshot("creator_mccc", _num(frame.get("creator_mccc"))),
                },
                {
                    "key": "creator_fuel",
                    "label": "Fuel",
                    "data": hist_or_snapshot("creator_fuel", _num(frame.get("creator_fuel"))),
                },
                {
                    "key": "creator_gas",
                    "label": "Gas",
                    "data": hist_or_snapshot("creator_gas", _num(frame.get("creator_gas"))),
                },
            ],
        },
        "chaini3_burn": {
            "id": "chaini3_burn",
            "type": "stacked_area",
            "title": "Burned into MusicChain (Chaini3)",
            "description": "Chain leg — resources seared into the MusicChain ledger",
            "group": "chaini3",
            "x": {"key": "time", "labels": labels},
            "series": [
                {
                    "key": "chain_mccc",
                    "label": "MCCC → chain",
                    "role": "output",
                    "data": hist_or_snapshot("chain_mccc", _num(frame.get("chain_mccc"))),
                },
                {
                    "key": "chain_fuel",
                    "label": "Fuel → chain",
                    "role": "pressure",
                    "data": hist_or_snapshot("chain_fuel", _num(frame.get("chain_fuel"))),
                },
                {
                    "key": "chain_gas",
                    "label": "Gas → chain",
                    "role": "pressure",
                    "data": hist_or_snapshot("chain_gas", _num(frame.get("chain_gas"))),
                },
            ],
            "snapshot": [
                _series_point("chain_mccc", "MCCC burned", _num(frame.get("chain_mccc"))),
                _series_point("chain_fuel", "Fuel burned", max(0.0, _num(frame.get("chain_fuel")))),
                _series_point("chain_gas", "Gas burned", max(0.0, _num(frame.get("chain_gas")))),
                _series_point(
                    "chain_burn_total",
                    "Σ chain burn",
                    _num(frame.get("chain_burn_total")),
                ),
            ],
        },
        "reward_bifurcation": {
            "id": "reward_bifurcation",
            "type": "line",
            "title": "Activist vs Creator vs Chain Yield",
            "description": "Cumulative MCCC-equivalent — who earns more from differential consumption",
            "group": "reward",
            "x": {"key": "time", "labels": labels},
            "y": {"unit": "mccc_eq"},
            "series": [
                {
                    "key": "participation_yield",
                    "label": "🎧 Activist (listener)",
                    "role": "listener",
                    "data": hist_or_snapshot(
                        "participation_yield", _num(frame.get("participation_yield"))
                    ),
                },
                {
                    "key": "production_yield",
                    "label": "🎨 Creator",
                    "role": "creator",
                    "data": hist_or_snapshot(
                        "production_yield", _num(frame.get("production_yield"))
                    ),
                },
                {
                    "key": "chain_ecosystem_yield",
                    "label": "⛓️ Chain ecosystem",
                    "role": "chain",
                    "data": hist_or_snapshot(
                        "chain_ecosystem_yield", _num(frame.get("chain_ecosystem_yield"))
                    ),
                },
            ],
        },
        "reward_imbalance_index": {
            "id": "reward_imbalance_index",
            "type": "line",
            "title": "Reward Imbalance (Activist − Creator)",
            "description": "Early-warning curve — positive = activist leads, negative = creator leads",
            "group": "reward",
            "x": {"key": "time", "labels": labels},
            "y": {"unit": "mccc_eq"},
            "series": [
                {
                    "key": "reward_imbalance_index",
                    "label": "Activist − Creator",
                    "data": hist_or_snapshot(
                        "reward_imbalance_index", _num(frame.get("reward_imbalance_index"))
                    ),
                },
            ],
        },
        "consumption_split": {
            "id": "consumption_split",
            "type": "bar",
            "title": "Differential Consumption Share",
            "description": "Share of total flow — activist outlay vs creator yield vs chain burn",
            "group": "reward",
            "x": {
                "key": "role",
                "labels": ["🎧 Activist", "🎨 Creator", "⛓️ Chain"],
            },
            "series": [
                {
                    "key": "consumption_share",
                    "label": "Share of flow",
                    "data": [],  # filled below from reward_insight
                },
            ],
        },
    }

    charts["energy_flow"]["group"] = "chaini3"
    charts["interaction_growth"]["group"] = "listener"
    charts["triad_structure"]["group"] = "listener"
    charts["tfps_field"]["group"] = "creator"
    charts["soul_evolution"]["group"] = "creator"

    enriched = enrich_frame_with_field_physics(dict(frame), hist)
    reward_insight = build_reward_insight(
        _num(enriched.get("participation_yield")),
        _num(enriched.get("production_yield")),
        _num(enriched.get("chain_ecosystem_yield")),
    )
    reward_insight["attention_conversion"] = build_attention_conversion(
        enriched,
        triad_events=triad_events,
    )
    self_ratio = reward_insight["attention_conversion"].get("self_listen_ratio")
    reward_insight["settlement"] = build_settlement_insight(
        enriched,
        reward_insight,
        triad_events=triad_events,
    )
    reward_insight["attention_source"] = build_attention_source(self_ratio)
    charts["consumption_split"]["series"][0]["data"] = [
        reward_insight["activist_share"],
        reward_insight["creator_share"],
        reward_insight["chain_share"],
    ]
    correlation = build_correlation_charts(
        enriched, hist, labels, hist_or_snapshot=hist_or_snapshot
    )
    charts.update(correlation)
    weight = parse_field_weight(field_weight)
    for ch in charts.values():
        if isinstance(ch, dict):
            ch["emphasis"] = weight

    layout = {
        "listener": ["listener_flow", "interaction_growth", "triad_structure"],
        "creator": ["creator_flow", "soul_evolution", "tfps_field"],
        "chaini3": ["chaini3_burn", "energy_flow", "field_energy_index"],
        "correlation": [
            "mccc_gas_correlation",
            "listener_creator_efficiency",
            "boost_volatility",
        ],
        "reward": [
            "reward_bifurcation",
            "reward_imbalance_index",
            "consumption_split",
        ],
    }

    return {
        "schema": "track_charts_v1",
        "track_id": frame.get("track_id"),
        "as_of": frame.get("as_of"),
        "has_history": multi_point,
        "point_count": len(labels),
        "history_source": hist.get("source"),
        "field_weight": weight,
        "field_energy_score": enriched.get("field_energy_score"),
        "field_roles": enriched.get("field_roles"),
        "anomalies": enriched.get("anomalies"),
        "reward_insight": reward_insight,
        "frame": enriched,
        "charts": charts,
        "layout": layout,
    }
