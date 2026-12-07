"""
I³ank economic policy — multipliers on global rate knobs, twin simulation, admin apply.
"""

from __future__ import annotations

import copy
import logging
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

KNOB_RESOURCE = {
    "MCCC_PER_SEC": "mccc",
    "FUEL_PER_SEC": "fuel",
    "GAS_PER_SEC": "gas",
    "POLICY_HOLD": None,
}

MODE_MAX_DELTA = {
    "conservative": 2.0,
    "adaptive": 5.0,
    "aggressive": 12.0,
}

TRIGGER_BIAS = {
    "push_up": 1.35,
    "push_down": -1.35,
    "stabilize": 0.25,
    "learn": 0.0,
    "recommendation": 1.0,
}

DEFAULT_MULTIPLIERS = {
    "MCCC_PER_SEC": 1.0,
    "FUEL_PER_SEC": 1.0,
    "GAS_PER_SEC": 1.0,
}


def _clamp_delta(delta_pct: float, mode: str) -> float:
    cap = MODE_MAX_DELTA.get(str(mode or "adaptive"), MODE_MAX_DELTA["adaptive"])
    return max(-cap, min(cap, float(delta_pct or 0)))


def knob_to_resource(knob: str) -> Optional[str]:
    return KNOB_RESOURCE.get(str(knob or "").upper())


def get_active_multipliers(session) -> Dict[str, float]:
    """Return cumulative multipliers for each adjustable knob."""
    out = dict(DEFAULT_MULTIPLIERS)
    try:
        from musicchain.models.economic_policy_store import EconomicPolicySnapshot

        row = (
            session.query(EconomicPolicySnapshot)
            .filter(EconomicPolicySnapshot.status == "active")
            .order_by(EconomicPolicySnapshot.effective_at.desc(), EconomicPolicySnapshot.id.desc())
            .first()
        )
        if row and isinstance(row.multipliers_json, dict):
            for key in DEFAULT_MULTIPLIERS:
                val = row.multipliers_json.get(key)
                if val is not None:
                    out[key] = float(val)
    except Exception as exc:
        logger.debug("active policy multipliers fallback: %s", exc)
    return out


def apply_delta_to_multipliers(
    current: Dict[str, float],
    knob: str,
    delta_pct: float,
) -> Dict[str, float]:
    """Apply one knob delta (percent) on top of existing multipliers."""
    merged = dict(DEFAULT_MULTIPLIERS)
    merged.update(current or {})
    key = str(knob or "POLICY_HOLD").upper()
    if key not in merged or key == "POLICY_HOLD":
        return merged
    factor = 1.0 + (float(delta_pct or 0) / 100.0)
    merged[key] = round(max(0.05, min(3.0, merged[key] * factor)), 6)
    return merged


def resource_multipliers_from_knobs(knob_multipliers: Dict[str, float]) -> Dict[str, float]:
    """Map knob-level multipliers to mccc/fuel/gas resource scales for twin projection."""
    return {
        "mccc": float(knob_multipliers.get("MCCC_PER_SEC", 1.0)),
        "fuel": float(knob_multipliers.get("FUEL_PER_SEC", 1.0)),
        "gas": float(knob_multipliers.get("GAS_PER_SEC", 1.0)),
    }


def scale_sec_rate_dict(rate_dict: dict, multiplier: float) -> dict:
    """Scale a {listener, creator, chain} rate dict."""
    mult = Decimal(str(multiplier or 1.0))
    return {
        role: {k: float(Decimal(str(v)) * mult) for k, v in values.items()}
        if isinstance(values, dict)
        else values
        for role, values in rate_dict.items()
    }


def apply_policy_to_sec_rates(base_rates: tuple) -> tuple:
    """Apply active I³ank multipliers to SEC (MCCC/FUEL/GAS per second) rate tuples."""
    try:
        from extensions import db

        mults = get_active_multipliers(db.session)
    except Exception:
        mults = dict(DEFAULT_MULTIPLIERS)

    mccc, fuel, gas = base_rates
    return (
        scale_sec_rate_dict(mccc, mults["MCCC_PER_SEC"]),
        scale_sec_rate_dict(fuel, mults["FUEL_PER_SEC"]),
        scale_sec_rate_dict(gas, mults["GAS_PER_SEC"]),
    )


def _scale_twin_result(result: Dict[str, Any], resource_mult: Dict[str, float]) -> Dict[str, Any]:
    scaled = copy.deepcopy(result)
    for section in ("daily", "horizon"):
        block = scaled.get(section)
        if not isinstance(block, dict):
            continue
        for resource in ("mccc", "fuel", "gas"):
            if resource in block:
                block[resource] = round(float(block[resource] or 0) * float(resource_mult.get(resource, 1.0)), 6)
    gov = scaled.get("governance")
    if isinstance(gov, dict):
        base_infl = float(gov.get("inflation_percent") or 0)
        mccc_mult = float(resource_mult.get("mccc", 1.0))
        gov["inflation_percent"] = round(base_infl * mccc_mult, 2)
    return scaled


def _prediction_summary(result: Dict[str, Any]) -> Dict[str, Any]:
    daily = result.get("daily") or {}
    horizon = result.get("horizon") or {}
    gov = result.get("governance") or {}
    return {
        "mccc_daily": float(daily.get("mccc") or 0),
        "fuel_daily": float(daily.get("fuel") or 0),
        "gas_daily": float(daily.get("gas") or 0),
        "itc_daily": float(daily.get("itc_minted") or 0),
        "mccc_horizon": float(horizon.get("mccc") or 0),
        "fuel_horizon": float(horizon.get("fuel") or 0),
        "gas_horizon": float(horizon.get("gas") or 0),
        "itc_horizon": float(horizon.get("itc_minted") or 0),
        "inflation_pct": float(gov.get("inflation_percent") or 0),
        "events_daily": float(daily.get("events") or 0),
    }


def _pct_delta(a: float, b: float) -> float:
    if abs(b) < 1e-12:
        return 0.0 if abs(a) < 1e-12 else 100.0
    return round((a - b) / abs(b) * 100.0, 2)


def simulate_recommendation(
    session,
    recommendation: Dict[str, Any],
    *,
    mode: str = "adaptive",
    trigger: str = "recommendation",
    horizon_days: int = 31,
) -> Dict[str, Any]:
    """Digital-twin preview — memory-only, never mutates live economy."""
    from musicchain.economics.economy_simulator import run_memory_simulation

    return run_memory_simulation(
        session,
        recommendation,
        mode=mode,
        trigger=trigger,
        horizon_days=horizon_days,
    )


def list_policy_snapshots(session, *, limit: int = 20) -> List[Dict[str, Any]]:
    from musicchain.models.economic_policy_store import EconomicPolicySnapshot

    rows = (
        session.query(EconomicPolicySnapshot)
        .order_by(EconomicPolicySnapshot.id.desc())
        .limit(max(1, min(int(limit or 20), 100)))
        .all()
    )
    return [row.to_dict() for row in rows]


def apply_recommendation_policy(
    session,
    recommendation: Dict[str, Any],
    *,
    mode: str,
    trigger: str,
    user_id: int,
    notes: Optional[str] = None,
    auto_approve: bool = True,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Persist a new policy snapshot. Supersedes prior active row when approved.
    Returns (snapshot_dict, error_message).
    """
    from musicchain.models.economic_policy_store import EconomicPolicySnapshot

    knob = str(recommendation.get("target_knob") or "POLICY_HOLD")
    if knob == "POLICY_HOLD" or float(recommendation.get("delta_pct") or 0) == 0:
        return None, "Nothing to apply — recommendation is hold / zero delta."

    raw_delta = float(recommendation.get("delta_pct") or 0)
    bias = TRIGGER_BIAS.get(str(trigger or "recommendation"), 1.0)
    if trigger in TRIGGER_BIAS and trigger != "recommendation":
        raw_delta = raw_delta * bias if raw_delta else bias
    delta = _clamp_delta(raw_delta, mode)

    current = get_active_multipliers(session)
    projected = apply_delta_to_multipliers(current, knob, delta)

    now = datetime.utcnow()
    status = "active" if auto_approve else "pending"

    if status == "active":
        (
            session.query(EconomicPolicySnapshot)
            .filter(EconomicPolicySnapshot.status == "active")
            .update({"status": "superseded", "superseded_at": now}, synchronize_session=False)
        )

    row = EconomicPolicySnapshot(
        status=status,
        mode=str(mode or "adaptive"),
        trigger=str(trigger or "recommendation"),
        primary_knob=knob,
        delta_pct=delta,
        multipliers_json=projected,
        recommendation_json=dict(recommendation),
        expected_outcomes_json=dict(recommendation.get("expected_outcomes") or {}),
        notes=notes,
        created_by_id=int(user_id),
        approved_by_id=int(user_id) if auto_approve else None,
        effective_at=now if auto_approve else None,
    )
    session.add(row)
    try:
        session.commit()
    except Exception as exc:
        session.rollback()
        logger.warning("policy apply commit failed: %s", exc)
        return None, str(exc)

    return row.to_dict(), None


def approve_pending_policy(session, snapshot_id: int, approver_id: int) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    from musicchain.models.economic_policy_store import EconomicPolicySnapshot

    row = session.query(EconomicPolicySnapshot).filter_by(id=int(snapshot_id)).first()
    if not row:
        return None, "Policy snapshot not found."
    if row.status != "pending":
        return None, f"Snapshot is {row.status}, not pending."

    now = datetime.utcnow()
    (
        session.query(EconomicPolicySnapshot)
        .filter(EconomicPolicySnapshot.status == "active")
        .update({"status": "superseded", "superseded_at": now, "superseded_by_id": row.id}, synchronize_session=False)
    )
    row.status = "active"
    row.approved_by_id = int(approver_id)
    row.effective_at = now
    try:
        session.commit()
    except Exception as exc:
        session.rollback()
        return None, str(exc)
    return row.to_dict(), None
