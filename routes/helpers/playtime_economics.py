"""
Canonical playtime economics shared by Resource Tracker, playtime commit,
scoreboard listen_summary aggregation, and live-313 terminal ambient rates.
"""

from __future__ import annotations

import json
from typing import Any, Dict

from sqlalchemy import Float, Integer, cast, func

from routes.constants.constants import FUEL_PER_SEC, GAS_PER_SEC, MCCC_PER_SEC
from routes.tier.tier_functions import (
    IRON_TIER_STUB,
    calculate_resource_gain,
    resolve_tier,
    split_mults,
)
from routes.helpers.playback_thermodynamics import playback_resource_multipliers

DEFAULT_BASE_BURN_RATE = 0.18


def resolve_listener_field_boost(
    listener_user_id: int | None,
    *,
    session=None,
    now=None,
) -> Dict[str, Any]:
    """Return active Thermodynamic Field Boost + 310m Temporal ThermoBoost parameters for playtime commits."""
    default_payload: Dict[str, Any] = {
        "active": False,
        "level": 0,
        "boost_pct": 0,
        "shop_boost_pct": 0,
        "temporal_boost_pct": 0.0,
        "multiplier": 1.0,
        "effective_burn_rate": DEFAULT_BASE_BURN_RATE,
        "base_burn_rate": DEFAULT_BASE_BURN_RATE,
        "burn_ratio": 1.0,
    }
    if not listener_user_id:
        return default_payload
    try:
        from economics.field_boost import active_field_boost_snapshot

        snap = active_field_boost_snapshot(int(listener_user_id), session=session, now=now)
        eff_rate = float(snap.get("effective_burn_rate", DEFAULT_BASE_BURN_RATE) or DEFAULT_BASE_BURN_RATE)
        shop_boost_pct = int(snap.get("boost_pct", 0) or 0)

        temporal_boost_pct = 0.0
        temporal_snap: Dict[str, Any] | None = None
        try:
            from musicchain.core.temporal_thermo import active_temporal_thermo_snapshot

            temporal_snap = active_temporal_thermo_snapshot(int(listener_user_id), session=session, now=now)
            temporal_boost_pct = float(temporal_snap.get("active_combined_boost_pct", 0.0) or 0.0)
        except Exception:
            temporal_boost_pct = 0.0
            temporal_snap = None

        if temporal_boost_pct > 0.0:
            combined_pct: int | float = round(shop_boost_pct + temporal_boost_pct, 2)
            multiplier = round(1.0 + float(combined_pct) / 100.0, 5)
            is_active = True
        else:
            combined_pct = shop_boost_pct
            multiplier = round(1.0 + shop_boost_pct / 100.0, 4)
            is_active = bool(snap.get("active"))

        return {
            **snap,
            "active": is_active,
            "boost_pct": combined_pct,
            "shop_boost_pct": shop_boost_pct,
            "temporal_boost_pct": temporal_boost_pct,
            "temporal_thermo": temporal_snap,
            "base_burn_rate": DEFAULT_BASE_BURN_RATE,
            "multiplier": multiplier,
            "effective_burn_rate": eff_rate,
            "burn_ratio": eff_rate / DEFAULT_BASE_BURN_RATE if DEFAULT_BASE_BURN_RATE else 1.0,
        }
    except Exception:
        return default_payload


def _apply_boost_to_user_leg(
    leg: Dict[str, Any],
    *,
    activity_mult: float,
    burn_ratio: float,
) -> Dict[str, float]:
    scaled: Dict[str, float] = {}
    for key in ("mccc", "fuel", "gas"):
        val = float(leg.get(key, 0.0) or 0.0)
        if val >= 0:
            scaled[key] = val * activity_mult
        else:
            scaled[key] = val * burn_ratio
    return scaled


def apply_field_boost_to_playtime_rewards(
    rewards: Dict[str, Any],
    *,
    boost_snapshot: Dict[str, Any] | None = None,
    level: int = 0,
) -> Dict[str, Dict[str, float]]:
    """Apply Thermodynamic Field Boost + burn-shrink to listener/creator/chain playtime legs.

    - Positive gains (listener McCC/GAS, creator McCC/FUEL) scale up by ``activity_mult`` (+15%/+32%/+52%).
    - Resource consumption (listener FUEL, creator GAS < 0) scales down by ``burn_ratio`` (16.5/18, 15/18, 13.5/18),
      reducing resource loss.
    - Chain leg scales by ``activity_mult * burn_ratio`` (> 1.0x), preserving higher absolute chain burn.
    """
    if boost_snapshot is None:
        from economics.field_boost import FIELD_BOOST_LEVELS

        spec = FIELD_BOOST_LEVELS.get(int(level or 0))
        if spec:
            boost_pct = int(spec["boost_pct"])
            eff_rate = float(spec["effective_burn_rate"])
        else:
            boost_pct = 0
            eff_rate = DEFAULT_BASE_BURN_RATE
        activity_mult = 1.0 + boost_pct / 100.0
        burn_ratio = eff_rate / DEFAULT_BASE_BURN_RATE
    else:
        activity_mult = float(boost_snapshot.get("multiplier", 1.0) or 1.0)
        burn_ratio = float(boost_snapshot.get("burn_ratio", 1.0) or 1.0)

    if activity_mult == 1.0 and burn_ratio == 1.0:
        return {
            role: {k: float(rewards[role].get(k, 0.0) or 0.0) for k in ("mccc", "fuel", "gas")}
            for role in ("listener", "creator", "chain")
        }

    chain_mult = activity_mult * burn_ratio
    return {
        "listener": _apply_boost_to_user_leg(rewards["listener"], activity_mult=activity_mult, burn_ratio=burn_ratio),
        "creator": _apply_boost_to_user_leg(rewards["creator"], activity_mult=activity_mult, burn_ratio=burn_ratio),
        "chain": {
            key: float(rewards["chain"].get(key, 0.0) or 0.0) * chain_mult
            for key in ("mccc", "fuel", "gas")
        },
    }


def summarize_playtime_resource_deltas(
    actual_leg: Dict[str, Any],
    unboosted_leg: Dict[str, Any],
    iron_leg: Dict[str, Any],
) -> Dict[str, Any]:
    """Compute how much more was generated and how much less was lost vs Iron & unboosted tier."""
    more_vs_iron: Dict[str, float] = {}
    less_lost_vs_iron: Dict[str, float] = {}
    more_vs_unboosted: Dict[str, float] = {}
    less_lost_vs_unboosted: Dict[str, float] = {}

    for key in ("mccc", "fuel", "gas"):
        act = float((actual_leg or {}).get(key, 0.0) or 0.0)
        unb = float((unboosted_leg or {}).get(key, 0.0) or 0.0)
        irn = float((iron_leg or {}).get(key, 0.0) or 0.0)

        if act >= 0 and irn >= 0:
            more_vs_iron[key] = max(0.0, act - irn)
        elif act < 0 or irn < 0:
            less_lost_vs_iron[key] = max(0.0, abs(irn) - abs(act))

        if act >= 0 and unb >= 0:
            more_vs_unboosted[key] = max(0.0, act - unb)
        elif act < 0 or unb < 0:
            less_lost_vs_unboosted[key] = max(0.0, abs(unb) - abs(act))

    return {
        "more_generated_vs_iron": more_vs_iron,
        "less_lost_vs_iron": less_lost_vs_iron,
        "more_generated_vs_unboosted": more_vs_unboosted,
        "less_lost_vs_unboosted": less_lost_vs_unboosted,
    }


def format_playtime_savings_line(
    deltas: Dict[str, Any],
    *,
    field_boost: Dict[str, Any] | None = None,
    precision: int = 10,
    compact: bool = False,
) -> str:
    """Format concise boost/tier savings summary ('more generated' / 'less lost')."""
    more_irn = deltas.get("more_generated_vs_iron") or {}
    less_irn = deltas.get("less_lost_vs_iron") or {}
    fb = field_boost or {}
    fb_active = bool(fb.get("active") and int(fb.get("level", 0) or 0) > 0)
    temp_pct = float(fb.get("temporal_boost_pct", 0.0) or 0.0)

    gen_parts = [
        f"+{more_irn[k]:.{precision}f} {k.upper()}"
        for k in ("mccc", "fuel", "gas")
        if float(more_irn.get(k, 0.0) or 0.0) > 0
    ]
    saved_parts = [
        f"{less_irn[k]:.{precision}f} {k.upper()} saved"
        for k in ("fuel", "gas", "mccc")
        if float(less_irn.get(k, 0.0) or 0.0) > 0
    ]

    if not gen_parts and not saved_parts:
        return ""

    if fb_active and temp_pct > 0:
        badge = f"⚡ Boost L{int(fb['level'])} + 🌡️ Thermo (+{float(fb['boost_pct']):.2f}% / {float(fb['effective_burn_rate'])*100:.1f}% burn)"
    elif fb_active:
        badge = f"⚡ Boost L{int(fb['level'])} (+{int(fb['boost_pct'])}% / {float(fb['effective_burn_rate'])*100:.1f}% burn)"
    elif temp_pct > 0:
        badge = f"🌡️ Temporal ThermoBoost (+{temp_pct:.2f}%)"
    else:
        badge = "⚡ Tier Bonus"
    if compact:
        parts = []
        if gen_parts:
            parts.append("more: " + ", ".join(gen_parts))
        if saved_parts:
            parts.append("less lost: " + ", ".join(saved_parts))
        return f"{badge}: " + " · ".join(parts)

    segments = []
    if gen_parts:
        segments.append("More generated vs Iron: " + ", ".join(gen_parts))
    if saved_parts:
        segments.append("Less lost vs Iron: " + ", ".join(saved_parts))
    return f"{badge} | " + " | ".join(segments)


def canonical_playtime_sec_rates() -> Dict[str, float]:
    """Per-second rates summed across listener+creator+chain (live-313 field ambient)."""
    roles = ("listener", "creator", "chain")
    return {
        "mccc": sum(float(MCCC_PER_SEC[r]) for r in roles),
        "fuel": sum(float(FUEL_PER_SEC[r]) for r in roles),
        "gas": sum(float(GAS_PER_SEC[r]) for r in roles),
    }


def listener_playtime_sec_rates(
    user,
    track=None,
    active_playback: str | None = None,
    field_boost: Dict[str, Any] | None = None,
) -> Dict[str, float]:
    """Tier-, playback-mode-, and Field-Boost-adjusted listener leg rates for one second."""
    rewards = calculate_resource_gain("SEC", 1.0, user, IRON_TIER_STUB)
    leg = rewards["listener"]
    fuel = float(leg["fuel"])
    # Listener fuel rate is always negative (consumption)
    if fuel > 0:
        fuel = -fuel
    elif fuel == 0.0:
        fuel = -0.0000007
    rates = {
        "fuel": fuel,
        "gas": float(leg["gas"]),
        "mccc": float(leg["mccc"]),
        "net_fuel_rate": fuel,
        "fuel_consumption": abs(fuel),
    }
    if track is not None:
        mults = playback_resource_multipliers(track, active_playback)
        for key in ("fuel", "gas", "mccc"):
            rates[key] *= mults[key]
        rates["fuel"] = -abs(rates["fuel"])
    if field_boost and field_boost.get("active"):
        activity_mult = float(field_boost.get("multiplier", 1.0) or 1.0)
        burn_ratio = float(field_boost.get("burn_ratio", 1.0) or 1.0)
        rates["mccc"] *= activity_mult
        rates["gas"] *= activity_mult
        rates["fuel"] = -abs(rates["fuel"] * burn_ratio)
    rates["net_fuel_rate"] = rates["fuel"]
    rates["fuel_consumption"] = abs(rates["fuel"])
    return rates


def estimate_listener_playtime_totals(
    play_seconds: float,
    user,
    track=None,
    active_playback: str | None = None,
) -> Dict[str, float]:
    rates = listener_playtime_sec_rates(user, track=track, active_playback=active_playback)
    seconds = max(0.0, float(play_seconds or 0.0))
    fuel_rate = rates["fuel"]
    if fuel_rate >= 0:
        fuel_rate = -0.0000007
    return {
        "fuel": seconds * fuel_rate,
        "gas": seconds * rates["gas"],
        "mccc": seconds * rates["mccc"],
    }


def _parse_tx_payload(data) -> Dict[str, Any]:
    if not data:
        return {}
    if isinstance(data, dict):
        return data
    try:
        parsed = json.loads(data)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def sum_user_committed_playtime_seconds(user_id: int, start, end) -> float:
    from extensions import db
    from blockchain_models import TransactionModel
    from routes.scoreboard.daily_aggregation import (
        _playtime_json_expr,
        normalize_scoreboard_bounds,
    )

    start, end = normalize_scoreboard_bounds(start, end)
    play_expr = _playtime_json_expr()
    listener_id_expr = cast(
        func.json_extract(TransactionModel.data, "$.listener_id"),
        Integer,
    )

    total = (
        db.session.query(func.coalesce(func.sum(play_expr), 0.0))
        .filter(
            TransactionModel.tx_type == "listen_summary",
            TransactionModel.timestamp >= start,
            TransactionModel.timestamp < end,
            listener_id_expr == int(user_id),
        )
        .scalar()
        or 0.0
    )
    return float(total)


def sum_user_listener_playtime_ledger(user_id: int, start, end) -> Dict[str, float]:
    """Sum listener_* fields from committed listen_summary txs (scoreboard activist leg)."""
    from extensions import db
    from blockchain_models import TransactionModel
    from routes.scoreboard.daily_aggregation import normalize_scoreboard_bounds

    start, end = normalize_scoreboard_bounds(start, end)
    listener_id_expr = cast(
        func.json_extract(TransactionModel.data, "$.listener_id"),
        Integer,
    )

    rows = (
        db.session.query(TransactionModel.data)
        .filter(
            TransactionModel.tx_type.in_(("listen_summary", "listen_listener")),
            TransactionModel.timestamp >= start,
            TransactionModel.timestamp < end,
            db.or_(
                listener_id_expr == int(user_id),
                TransactionModel.user_id == int(user_id),
            ),
        )
        .all()
    )

    totals = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0}
    for (data,) in rows:
        payload = _parse_tx_payload(data)
        totals["mccc"] += float(payload.get("listener_mccc") or payload.get("activist_mccc") or 0.0)
        fuel_val = float(payload.get("listener_fuel") or payload.get("activist_fuel") or 0.0)
        if fuel_val != 0.0:
            totals["fuel"] += -abs(fuel_val)
        totals["gas"] += float(payload.get("listener_gas") or payload.get("activist_gas") or 0.0)
    return totals


def build_playtime_resources_payload(
    user,
    *,
    tracked_seconds: float,
    day_start,
    day_end,
) -> Dict[str, Any]:
    mults = split_mults(user)
    rates = listener_playtime_sec_rates(user)
    committed_seconds = sum_user_committed_playtime_seconds(user.id, day_start, day_end)
    ledger_totals = sum_user_listener_playtime_ledger(user.id, day_start, day_end)
    has_ledger = committed_seconds > 0 or any(abs(v) > 0 for v in ledger_totals.values())

    if has_ledger:
        totals = dict(ledger_totals)
        totals_source = "ledger"
    else:
        totals = estimate_listener_playtime_totals(tracked_seconds, user)
        totals_source = "estimated"

    # Enforce negative fuel for listener totals if non-zero
    if totals.get("fuel", 0.0) > 0:
        totals["fuel"] = -totals["fuel"]

    return {
        "tracked_seconds": float(tracked_seconds or 0.0),
        "committed_seconds": committed_seconds,
        "tier": resolve_tier(user),
        "multiplier": float(mults["mccc_gain"]),
        "rates_per_second": {
            "fuel_per_second": rates["fuel"],
            "gas_per_second": rates["gas"],
            "mccc_per_second": rates["mccc"],
            "net_fuel_rate": rates["net_fuel_rate"],
            "fuel_consumption": rates["fuel_consumption"],
        },
        "totals": totals,
        "totals_source": totals_source,
        "totals_estimated": estimate_listener_playtime_totals(tracked_seconds, user),
        "totals_committed": ledger_totals,
        "canonical_system_rates": canonical_playtime_sec_rates(),
    }
