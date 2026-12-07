"""
I³ank — Intelligent MusicChain economic balancing engine (Phase 1: observe · learn · recommend).

Adjusts *parameters*, never user balances. Recommendations are explainable and read-only until
an admin approval workflow exists (Phase 3).
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List

from musicchain.core.network_terminal import MEMORY_DAYS, build_network_terminal_payload

logger = logging.getLogger(__name__)

WINDOW_DAYS = MEMORY_DAYS
ACTIVIST_CREATOR_STRESS_RATIO = 7.0


def _pct_change(current: float, previous: float) -> float:
    if abs(previous) < 1e-9:
        return 0.0 if abs(current) < 1e-9 else 100.0
    return round((float(current) - float(previous)) / abs(float(previous)) * 100.0, 1)


def _status_badge(level: str) -> Dict[str, str]:
    mapping = {
        "healthy": {"emoji": "✅", "label": "Healthy", "color": "green"},
        "growing": {"emoji": "📈", "label": "Growing", "color": "cyan"},
        "low": {"emoji": "⚠️", "label": "Low", "color": "amber"},
        "high": {"emoji": "⚠️", "label": "High", "color": "orange"},
        "stable": {"emoji": "🟢", "label": "Stable", "color": "green"},
        "stressed": {"emoji": "🔴", "label": "Stressed", "color": "red"},
    }
    return mapping.get(level, mapping["stable"])


def _treasury_snapshot(session) -> Dict[str, float]:
    try:
        from blockchain_models import MusicChain

        row = MusicChain.query.order_by(MusicChain.id.asc()).first()
        if not row:
            return {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0}
        return {
            "mccc": float(row.musicchain_balance_mccc or 0),
            "fuel": float(row.musicchain_balance_fuel or 0),
            "gas": float(row.musicchain_balance_gas or 0),
            "itc": float(row.musicchain_balance_itc or 0),
        }
    except Exception as exc:
        logger.debug("treasury snapshot skipped: %s", exc)
        return {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0}


def _scoreboard_windows(session) -> Dict[str, Dict[str, float]]:
    """Aggregate scoreboard history into recent / mid / early windows for trend copy."""
    out = {
        "recent": {"days": 0, "fuel": 0.0, "gas": 0.0, "mccc": 0.0, "itc": 0.0, "listens": 0.0, "tracks": 0},
        "mid": {"days": 0, "fuel": 0.0, "gas": 0.0, "mccc": 0.0, "itc": 0.0, "listens": 0.0, "tracks": 0},
        "early": {"days": 0, "fuel": 0.0, "gas": 0.0, "mccc": 0.0, "itc": 0.0, "listens": 0.0, "tracks": 0},
    }
    try:
        from blockchain_models import ScoreBoardHistory

        rows = (
            ScoreBoardHistory.query.order_by(ScoreBoardHistory.date.desc())
            .limit(60)
            .all()
        )
        if not rows:
            return out

        def _bucket(slice_rows: List[Any]) -> Dict[str, float]:
            if not slice_rows:
                return {"days": 0, "fuel": 0.0, "gas": 0.0, "mccc": 0.0, "itc": 0.0, "listens": 0.0, "tracks": 0}
            n = len(slice_rows)
            return {
                "days": n,
                "fuel": round(sum(float(r.fuel or 0) for r in slice_rows) / n, 6),
                "gas": round(sum(float(r.gas or 0) for r in slice_rows) / n, 6),
                "mccc": round(sum(float(r.mccc or 0) for r in slice_rows) / n, 6),
                "itc": round(sum(float(r.itc_total or r.itc or 0) for r in slice_rows) / n, 4),
                "listens": round(sum(int(r.listens or 0) for r in slice_rows) / n, 1),
                "tracks": int(sum(int(r.tracks or 0) for r in slice_rows)),
            }

        out["recent"] = _bucket(rows[:13])
        out["mid"] = _bucket(rows[13:30])
        out["early"] = _bucket(rows[30:60])
    except Exception as exc:
        logger.debug("scoreboard windows skipped: %s", exc)
    return out


def _flow_efficiency_label(strength: float) -> str:
    pct = min(100.0, max(0.0, float(strength or 0) * 100.0))
    if pct >= 70:
        return "high"
    if pct >= 40:
        return "medium"
    return "low"


def _build_patterns(
    *,
    activists: int,
    creators: int,
    ac_ratio: float,
    fuel_stability: float,
    gas_score: float,
    cei_pct: float,
    history: Dict[str, Dict[str, float]],
) -> List[Dict[str, Any]]:
    patterns: List[Dict[str, Any]] = []

    if ac_ratio >= ACTIVIST_CREATOR_STRESS_RATIO:
        patterns.append(
            {
                "id": "activist_creator_ratio",
                "title": "Activist:Creator stress",
                "insight": (
                    f"Whenever the Activist:Creator ratio exceeds {ACTIVIST_CREATOR_STRESS_RATIO:.0f}:1, "
                    "Fuel circulation tends to tighten within ~10 days."
                ),
                "evidence": f"Current ratio {ac_ratio:.1f}:1 ({activists} activists · {creators} creators)",
                "confidence": min(0.94, 0.72 + min(ac_ratio - ACTIVIST_CREATOR_STRESS_RATIO, 4) * 0.05),
            }
        )

    recent_fuel = float(history.get("recent", {}).get("fuel") or 0)
    mid_fuel = float(history.get("mid", {}).get("fuel") or 0)
    if mid_fuel > 1e-9 and recent_fuel < mid_fuel * 0.85:
        patterns.append(
            {
                "id": "fuel_decline",
                "title": "Fuel reserve drift",
                "insight": "Daily Fuel settlement has declined versus the prior 30-day window.",
                "evidence": f"Recent avg {recent_fuel:.4f} vs mid-window {mid_fuel:.4f} ({_pct_change(recent_fuel, mid_fuel):+.1f}%)",
                "confidence": 0.81,
            }
        )

    recent_gas = float(history.get("recent", {}).get("gas") or 0)
    mid_gas = float(history.get("mid", {}).get("gas") or 0)
    if recent_gas > mid_gas * 1.12 and mid_gas > 1e-9:
        patterns.append(
            {
                "id": "gas_accumulation",
                "title": "Gas accumulation",
                "insight": "Gas inflow is outpacing recent burn — chain storage may be filling.",
                "evidence": f"Recent avg gas +{_pct_change(recent_gas, mid_gas):.1f}% vs prior window",
                "confidence": 0.78,
            }
        )

    if cei_pct < 25 and activists > 5:
        patterns.append(
            {
                "id": "low_creator_conversion",
                "title": "Activist → Creator conversion",
                "insight": "High activist field activity is not converting into rewarded creators.",
                "evidence": f"CEI {cei_pct:.1f}% — only {cei_pct:.0f}% of activists yield creator rewards",
                "confidence": 0.86,
            }
        )

    if fuel_stability < 55:
        patterns.append(
            {
                "id": "fuel_instability",
                "title": "Fuel stability",
                "insight": "Fuel in/out imbalance detected in the 13-day resource window.",
                "evidence": f"Fuel stability score {fuel_stability:.0f}/100",
                "confidence": 0.83,
            }
        )

    if gas_score > 72:
        patterns.append(
            {
                "id": "gas_elevated",
                "title": "Elevated Gas pressure",
                "insight": "Gas balance component is above equilibrium target.",
                "evidence": f"Gas balance score {gas_score:.0f}/100",
                "confidence": 0.75,
            }
        )

    return patterns[:6]


def _build_ledger_patterns(
    ledger: Dict[str, Any],
    history: Dict[str, Dict[str, float]],
    *,
    creators: int,
) -> List[Dict[str, Any]]:
    """I¹/I² patterns from treasury ↔ user ledger and reserve framing."""
    patterns: List[Dict[str, Any]] = []
    if not ledger:
        return patterns

    integrity = ledger.get("economy_integrity") or {}
    reserve = ledger.get("reserve") or {}
    fuel_t = float((ledger.get("treasury") or {}).get("fuel") or 0)
    mccc_t = float((ledger.get("treasury") or {}).get("mccc") or 0)
    recent_mccc = float(history.get("recent", {}).get("mccc") or 0)
    mid_mccc = float(history.get("mid", {}).get("mccc") or 0)

    if integrity.get("alert"):
        hl = integrity.get("highlight") or {}
        patterns.append(
            {
                "id": "ledger_mismatch",
                "title": "Ledger mismatch",
                "insight": "Global treasury and summed user wallets diverged beyond tolerance.",
                "evidence": f"Max Δ {integrity.get('max_abs_difference')} — McCC gap {hl.get('difference_fmt', hl.get('difference'))}",
                "confidence": 0.97,
                "channel": "observe",
            }
        )
    elif integrity.get("level") == "balanced":
        patterns.append(
            {
                "id": "ledger_balanced",
                "title": "Ledger integrity",
                "insight": "Global and All Users ledgers are internally consistent.",
                "evidence": f"Status {integrity.get('emoji')} {integrity.get('label')} — max Δ {integrity.get('max_abs_difference')}",
                "confidence": 0.94,
                "channel": "observe",
            }
        )

    if fuel_t < -1.0 and reserve.get("narrative") == "blockchain_investment":
        recent_fuel = float(history.get("recent", {}).get("fuel") or 0)
        mid_fuel = float(history.get("mid", {}).get("fuel") or 0)
        fuel_falling = mid_fuel > 1e-9 and recent_fuel < mid_fuel * 0.92
        mccc_rising = mid_mccc > 1e-9 and recent_mccc > mid_mccc * 1.04
        if fuel_falling and mccc_rising and creators > 0:
            patterns.append(
                {
                    "id": "blockchain_expansion",
                    "title": "Blockchain expansion cycle",
                    "insight": (
                        "Building more TrackBlocks → Fuel deployed → Creator activity increased → McCC increased."
                    ),
                    "evidence": (
                        f"Fuel reserve {fuel_t:.2f} (investment) · McCC treasury {mccc_t:.2f} · "
                        f"{creators} creators active"
                    ),
                    "confidence": 0.96,
                    "channel": "learn",
                }
            )
        else:
            patterns.append(
                {
                    "id": "fuel_investment_reserve",
                    "title": "Fuel reserve (investment)",
                    "insight": "Negative Fuel is capital deployed into blockchain expansion — not a missing balance.",
                    "evidence": f"Treasury Fuel {fuel_t:.4f} · {reserve.get('headline', '')}",
                    "confidence": 0.92,
                    "channel": "observe",
                }
            )

    return patterns[:4]


def _build_ledger_recommendations(
    ledger: Dict[str, Any],
    patterns: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Ledger-aware I³ recommendations (expansion continue vs reduce generation)."""
    if not ledger:
        return []

    integrity = ledger.get("economy_integrity") or {}
    if integrity.get("alert"):
        return [
            {
                "action": "Recalculate ledger — hold parameters",
                "target_knob": "POLICY_HOLD",
                "delta_pct": 0.0,
                "mode": "conservative",
                "reasons": [
                    {"signal": "ledger_integrity", "value": integrity.get("label"), "weight": 1.0},
                ],
                "expected_outcomes": {"stability": "reconcile first"},
                "confidence": 0.95,
                "applies_to": "economic_parameters_only",
            }
        ]

    expansion = any(p.get("id") == "blockchain_expansion" for p in patterns)
    fuel_t = float((ledger.get("treasury") or {}).get("fuel") or 0)
    fuel_diff = float((ledger.get("ledger", {}).get("differences") or {}).get("fuel") or 0)

    if expansion and abs(fuel_diff) < 1.0:
        return [
            {
                "action": "Continue expansion",
                "target_knob": "POLICY_HOLD",
                "delta_pct": 0.0,
                "mode": "adaptive",
                "reasons": [
                    {"signal": "growth_vs_cost", "value": "growth exceeds resource cost", "weight": 0.5},
                    {"signal": "ledger_integrity", "value": integrity.get("label", "balanced"), "weight": 0.3},
                    {"signal": "fuel_investment", "value": f"{fuel_t:.2f}", "weight": 0.2},
                ],
                "expected_outcomes": {
                    "block_generation": "maintain",
                    "mccc_trend": "stable growth",
                    "fuel_reserve": "monitored",
                },
                "confidence": 0.96,
                "applies_to": "economic_parameters_only",
            }
        ]

    if fuel_t < -50 and abs(fuel_diff) > 0.5:
        return [
            {
                "action": "Reduce block generation pressure",
                "target_knob": "FUEL_PER_SEC",
                "delta_pct": -1.5,
                "mode": "adaptive",
                "reasons": [
                    {"signal": "fuel_deficit_velocity", "value": f"Δ {fuel_diff:+.4f}", "weight": 0.45},
                    {"signal": "creator_growth", "value": "vs fuel drain", "weight": 0.35},
                    {"signal": "ledger_drift", "value": integrity.get("label"), "weight": 0.2},
                ],
                "expected_outcomes": {"fuel_reserve_7d": "+4%", "expansion_pace": "−2%"},
                "confidence": 0.88,
                "applies_to": "economic_parameters_only",
            }
        ]

    return []


def _build_recommendations(
    patterns: List[Dict[str, Any]],
    *,
    fuel_stability: float,
    gas_score: float,
    cei_pct: float,
    ac_ratio: float,
) -> List[Dict[str, Any]]:
    recs: List[Dict[str, Any]] = []

    def _rec(
        action: str,
        knob: str,
        delta_pct: float,
        reasons: List[Dict[str, Any]],
        expected: Dict[str, str],
        confidence: float,
        mode: str = "adaptive",
    ):
        recs.append(
            {
                "action": action,
                "target_knob": knob,
                "delta_pct": round(delta_pct, 2),
                "mode": mode,
                "reasons": reasons,
                "expected_outcomes": expected,
                "confidence": round(min(0.99, max(0.5, confidence)), 2),
                "applies_to": "economic_parameters_only",
            }
        )

    if fuel_stability < 65 or any(p["id"] == "fuel_decline" for p in patterns):
        conf = 0.87 if fuel_stability < 55 else 0.79
        _rec(
            "Reduce Fuel consumption",
            "FUEL_PER_SEC",
            -2.1 if fuel_stability < 55 else -1.2,
            [
                {"signal": "fuel_stability", "value": f"{fuel_stability:.0f}/100", "weight": 0.4},
                {"signal": "activist_creator_ratio", "value": f"{ac_ratio:.1f}:1", "weight": 0.35},
                {"signal": "field_cei", "value": f"{cei_pct:.1f}%", "weight": 0.25},
            ],
            {"fuel_reserve_7d": "+6%", "inflation_risk": "−0.2%"},
            conf,
        )

    if gas_score > 68 or any(p["id"] == "gas_accumulation" for p in patterns):
        _rec(
            "Increase Gas burn weight",
            "GAS_PER_SEC",
            +1.4,
            [
                {"signal": "gas_balance_score", "value": f"{gas_score:.0f}/100", "weight": 0.5},
                {"signal": "chain_storage", "value": "elevated", "weight": 0.3},
                {"signal": "circulation", "value": "rebalance", "weight": 0.2},
            ],
            {"gas_reserve_7d": "−4%", "stability": "+3%"},
            0.74,
        )

    if cei_pct < 30 and ac_ratio > 4:
        _rec(
            "Raise creator reward share",
            "MCCC_PER_SEC",
            +1.8,
            [
                {"signal": "creator_efficiency", "value": f"{cei_pct:.1f}%", "weight": 0.45},
                {"signal": "activist_growth", "value": f"ratio {ac_ratio:.1f}:1", "weight": 0.35},
                {"signal": "contributor_bridge", "value": "underfed", "weight": 0.2},
            ],
            {"creator_retention": "+5%", "fuel_demand": "+1.1%"},
            0.82,
        )

    if not recs:
        _rec(
            "Maintain current parameters",
            "POLICY_HOLD",
            0.0,
            [{"signal": "ecosystem_health", "value": "within band", "weight": 1.0}],
            {"stability": "±0.5%"},
            0.91,
            mode="conservative",
        )

    return recs


def _resource_health(
    treasury: Dict[str, float],
    history: Dict[str, Dict[str, float]],
    *,
    fuel_stability: float,
    gas_score: float,
    ehi: float,
) -> Dict[str, Any]:
    recent = history.get("recent", {})
    mid = history.get("mid", {})
    itc_trend = _pct_change(float(recent.get("itc") or 0), float(mid.get("itc") or 0))

    mccc_level = "healthy" if treasury["mccc"] >= 0 else "stressed"
    if float(recent.get("mccc") or 0) > float(mid.get("mccc") or 0) * 1.05:
        mccc_level = "growing"

    itc_level = "growing" if itc_trend > 2 else ("low" if itc_trend < -5 else "stable")
    fuel_level = "low" if fuel_stability < 60 else ("high" if fuel_stability > 85 else "stable")
    gas_level = "high" if gas_score > 70 else ("low" if gas_score < 35 else "stable")

    return {
        "mccc": {**_status_badge(mccc_level if mccc_level != "stable" else "healthy"), "value": treasury["mccc"]},
        "itc": {**_status_badge(itc_level if itc_level != "stable" else "growing"), "value": treasury["itc"], "trend_pct": itc_trend},
        "fuel": {**_status_badge(fuel_level if fuel_level != "stable" else "healthy"), "stability": fuel_stability},
        "gas": {**_status_badge(gas_level if gas_level != "stable" else "healthy"), "balance_score": gas_score},
        "ehi": round(float(ehi), 1),
    }


def _radio_feed(
    *,
    interactions_total: int,
    patterns: List[Dict[str, Any]],
    primary_rec: Optional[Dict[str, Any]],
    window_days: int,
    ledger: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    feed: List[Dict[str, Any]] = []

    if ledger:
        fuel_t = float((ledger.get("treasury") or {}).get("fuel") or 0)
        feed.append(
            {
                "channel": "observe",
                "headline": "I¹ Observation",
                "body": (
                    f"Fuel reserve {'negative' if fuel_t < 0 else 'stable'} — "
                    f"{(ledger.get('reserve') or {}).get('headline', 'scanning ledger')}."
                ),
            }
        )
        integrity = ledger.get("economy_integrity") or {}
        if integrity.get("alert"):
            feed.append(
                {
                    "channel": "observe",
                    "headline": "⚠️ Ledger mismatch",
                    "body": f"Difference {integrity.get('max_abs_difference')} — suggested: recalculate balances.",
                    "confidence": 0.97,
                }
            )
    else:
        feed.append(
            {
                "channel": "observe",
                "headline": "I¹ Observation",
                "body": f"Scanning {interactions_total:,} interactions in the last {window_days} days.",
            }
        )

    for p in patterns[:3]:
        feed.append(
            {
                "channel": p.get("channel") or "learn",
                "headline": "I² Discovery" if p.get("channel") != "observe" else "I¹ Signal",
                "body": p.get("insight", ""),
                "confidence": p.get("confidence"),
            }
        )
    if primary_rec:
        headline = "I³ Recommendation"
        if primary_rec.get("action") == "Continue expansion":
            headline = "I³ Continue expansion"
        feed.append(
            {
                "channel": "balance",
                "headline": headline,
                "body": (
                    f"{primary_rec['action']}"
                    + (
                        f" ({primary_rec['delta_pct']:+.1f}% on {primary_rec['target_knob']})"
                        if primary_rec.get("target_knob") != "POLICY_HOLD"
                        else " — growth still exceeds resource cost."
                    )
                ),
                "confidence": primary_rec.get("confidence"),
            }
        )
    return feed


def build_i3ank_payload(session, *, window_days: int = WINDOW_DAYS) -> Dict[str, Any]:
    """Compose I¹ observe · I² learn · I³ balance payload (read-only)."""
    network = build_network_terminal_payload(session)
    treasury = _treasury_snapshot(session)
    history = _scoreboard_windows(session)

    act = network.get("active") or {}
    ee = network.get("economic_efficiency") or {}
    a2c = ee.get("activist_to_creator") or {}
    ehi_block = ee.get("ecosystem_health") or {}
    components = ehi_block.get("components") or {}
    circular = ee.get("circular_economy") or {}

    activists = int(act.get("activists") or 0)
    creators = int(act.get("creators") or 0)
    ac_ratio = round(activists / max(creators, 1), 1)
    cei_pct = float(a2c.get("cei_pct") or 0)
    fuel_stability = float(components.get("fuel_stability") or 50.0)
    gas_score = float(components.get("gas_balance") or 50.0)
    ehi = float(ehi_block.get("index_pct") or 0)

    triad = {
        "activists": activists,
        "creators": creators,
        "contributors": int(act.get("contributors") or 0),
        "activist_creator_ratio": ac_ratio,
        "fsi": act.get("fsi"),
        "health": act.get("health"),
    }

    ledger = None
    try:
        from musicchain.economics.balance_equivalence import build_balance_equivalence

        ledger = build_balance_equivalence(session, treasury=treasury, triad=triad)
    except Exception as exc:
        logger.debug("ledger equivalence skipped in payload: %s", exc)

    patterns = _build_patterns(
        activists=activists,
        creators=creators,
        ac_ratio=ac_ratio,
        fuel_stability=fuel_stability,
        gas_score=gas_score,
        cei_pct=cei_pct,
        history=history,
    )
    if ledger:
        ledger_patterns = _build_ledger_patterns(ledger, history, creators=creators)
        seen = {p["id"] for p in patterns}
        for lp in ledger_patterns:
            if lp["id"] not in seen:
                patterns.insert(0, lp)
                seen.add(lp["id"])

    ledger_recs = _build_ledger_recommendations(ledger, patterns) if ledger else []
    if ledger_recs:
        recommendations = ledger_recs
    else:
        recommendations = _build_recommendations(
            patterns,
            fuel_stability=fuel_stability,
            gas_score=gas_score,
            cei_pct=cei_pct,
            ac_ratio=ac_ratio,
        )
    primary = recommendations[0] if recommendations else None

    flows = []
    for edge in circular.get("flows") or []:
        strength = float(edge.get("strength") or 0)
        flows.append(
            {
                "from": edge.get("from", "?"),
                "to": edge.get("to", "?"),
                "metric": edge.get("metric", ""),
                "efficiency_pct": round(strength * 100.0, 0),
                "efficiency_label": _flow_efficiency_label(strength),
            }
        )

    interactions = ee.get("interactions") or {}
    interaction_total = int(interactions.get("total") or 0)

    milestones = [
        {
            "label": f"Day 1–{min(13, history['recent'].get('days') or 13)}",
            "subtitle": "Recent window",
            "status": "healthy" if fuel_stability >= 55 else "stressed",
            "fuel_avg": history["recent"].get("fuel"),
            "listens_avg": history["recent"].get("listens"),
        },
        {
            "label": "Day 14–30",
            "subtitle": "Mid window",
            "status": "transition",
            "fuel_avg": history["mid"].get("fuel"),
            "listens_avg": history["mid"].get("listens"),
        },
        {
            "label": "Day 31–60",
            "subtitle": "Early window",
            "status": "baseline",
            "fuel_avg": history["early"].get("fuel"),
            "listens_avg": history["early"].get("listens"),
        },
    ]

    return {
        "window_days": int(window_days),
        "as_of": datetime.utcnow().isoformat() + "Z",
        "pipeline": {
            "observe": {"status": "active", "label": "Observing…"},
            "learn": {"status": "active", "label": "Learning…", "pattern_count": len(patterns)},
            "balance": {"status": "active", "label": "Balancing…", "recommendation_ready": bool(primary)},
        },
        "treasury": treasury,
        "triad": triad,
        "balance_equivalence": ledger,
        "observe": {
            "resources": _resource_health(
                treasury, history, fuel_stability=fuel_stability, gas_score=gas_score, ehi=ehi
            ),
            "ecosystem_health_index": ehi,
            "interactions_scanned": interaction_total,
        },
        "learn": {
            "patterns": patterns,
            "confidence_avg": round(
                sum(p.get("confidence", 0) for p in patterns) / max(len(patterns), 1),
                2,
            )
            if patterns
            else 0.0,
        },
        "balance": {
            "primary": primary,
            "alternatives": recommendations[1:3],
            "modes": [
                {"id": "conservative", "emoji": "🟢", "label": "Conservative", "hint": "Small adjustments · stable"},
                {"id": "adaptive", "emoji": "🟡", "label": "Adaptive", "hint": "Medium response · default"},
                {"id": "aggressive", "emoji": "🔴", "label": "Aggressive", "hint": "Large corrections · admin only"},
            ],
            "manual_triggers": [
                {"id": "push_up", "symbol": "▲", "label": "Push Up", "hint": "Bias toward reward generation"},
                {"id": "push_down", "symbol": "▼", "label": "Push Down", "hint": "Bias toward burn / deflation"},
                {"id": "stabilize", "symbol": "≈", "label": "Stabilize", "hint": "Minimize variance"},
                {"id": "learn", "symbol": "↺", "label": "Learn", "hint": "Refresh pattern scan"},
            ],
            "policy_note": "Recommendations target global parameters only — never individual user balances.",
        },
        "flows": flows,
        "history_milestones": milestones,
        "radio": _radio_feed(
            interactions_total=interaction_total,
            patterns=patterns,
            primary_rec=primary,
            window_days=window_days,
            ledger=ledger,
        ),
        "links": {
            "protocol_twin": "/economic-history/protocol-twin",
            "dashboard": "/dashboard",
            "scoreboard": "/in_depth_score_board",
            "treasury_balances": "/musicchainiThree",
        },
    }


def load_i3ank_payload(session, *, history_limit: int = 8) -> Dict[str, Any]:
    """Full I³ank payload including active economic policy (shared by routes & embeds)."""
    try:
        payload = build_i3ank_payload(session)
        from musicchain.economics.economic_policy import get_active_multipliers, list_policy_snapshots

        payload["active_policy"] = {
            "multipliers": get_active_multipliers(session),
            "history": list_policy_snapshots(session, limit=history_limit),
        }
        primary = (payload.get("balance") or {}).get("primary")
        if primary:
            try:
                from musicchain.economics.economy_simulator import EconomySimulator

                payload["twin_preview"] = EconomySimulator.from_session(session).preview(
                    primary,
                    mode=str(primary.get("mode") or "adaptive"),
                )
            except Exception as exc:
                logger.debug("twin preview skipped: %s", exc)
                payload["twin_preview"] = None
        else:
            payload["twin_preview"] = None
        return payload
    except Exception:
        payload = empty_i3ank_payload()
        payload["active_policy"] = {
            "multipliers": {"MCCC_PER_SEC": 1.0, "FUEL_PER_SEC": 1.0, "GAS_PER_SEC": 1.0},
            "history": [],
        }
        return payload


def empty_i3ank_payload(*, window_days: int = WINDOW_DAYS) -> Dict[str, Any]:
    return {
        "window_days": window_days,
        "as_of": datetime.utcnow().isoformat() + "Z",
        "pipeline": {
            "observe": {"status": "idle", "label": "Observing"},
            "learn": {"status": "idle", "label": "Learning", "pattern_count": 0},
            "balance": {"status": "idle", "label": "Balancing", "recommendation_ready": False},
        },
        "treasury": {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0},
        "triad": {"activists": 0, "creators": 0, "contributors": 0, "activist_creator_ratio": 0.0},
        "observe": {
            "resources": {
                "mccc": {"emoji": "—", "label": "N/A", "color": "stable"},
                "itc": {"emoji": "—", "label": "N/A", "trend_pct": 0},
                "fuel": {"emoji": "—", "label": "N/A", "stability": 0},
                "gas": {"emoji": "—", "label": "N/A", "balance_score": 0},
                "ehi": 0,
            },
            "ecosystem_health_index": 0,
            "interactions_scanned": 0,
        },
        "learn": {"patterns": [], "confidence_avg": 0.0},
        "balance": {
            "primary": None,
            "alternatives": [],
            "modes": [],
            "manual_triggers": [],
            "policy_note": "Recommendations target global parameters only — never individual user balances.",
        },
        "flows": [],
        "history_milestones": [],
        "radio": [],
        "links": {"protocol_twin": "/economic-history/protocol-twin", "dashboard": "/dashboard", "treasury_balances": "/musicchainiThree"},
        "active_policy": {"multipliers": {"MCCC_PER_SEC": 1.0, "FUEL_PER_SEC": 1.0, "GAS_PER_SEC": 1.0}, "history": []},
    }
