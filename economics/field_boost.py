"""Thermodynamic Field Boost progression, timer stacking, and burn math.

Progression rules:
- Level I  (3 days, +15% boost, 16.5% effective burn) -> requires active level 0.
- Level II (+5 days -> up to 8 days total, 32% boost, 15.0% effective burn) -> requires active Level I.
- Level III (+5 days -> up to 13 days total, 52% boost, 13.5% effective burn) -> requires active Level II.
- Complete Pack (I+II+III together with pack discount, 13 days, 52% boost, 13.5% effective burn) -> requires active level 0.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from extensions import db

from .models import EconomicsFieldBoost, EconomicsProduct, EntitlementStatus

DEFAULT_BASE_BURN_RATE = 0.18

FIELD_BOOST_LEVELS: dict[int, dict[str, Any]] = {
    1: {"level": 1, "added_days": 3, "cumulative_days": 3, "boost_pct": 15, "effective_burn_rate": 0.165},
    2: {"level": 2, "added_days": 5, "cumulative_days": 8, "boost_pct": 32, "effective_burn_rate": 0.15},
    3: {"level": 3, "added_days": 5, "cumulative_days": 13, "boost_pct": 52, "effective_burn_rate": 0.135},
}

FIELD_BOOST_SKUS = {
    "thermodynamic-field-boost-1",
    "thermodynamic-field-boost-2",
    "thermodynamic-field-boost-3",
    "thermodynamic-field-boost-pack",
}


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _utcnow(now: datetime | None = None) -> datetime:
    if now is not None:
        return _as_utc(now)  # type: ignore[return-value]
    return datetime.now(timezone.utc)


def ensure_field_boost_table(session=None) -> None:
    """Create economics_field_boost lazily if a running DB hasn't run migrations."""
    session = session or db.session
    try:
        bind = session.get_bind()
        if bind is not None:
            EconomicsFieldBoost.__table__.create(bind=bind, checkfirst=True)
    except Exception:
        pass


def is_field_boost_product(product: EconomicsProduct | None) -> bool:
    if product is None:
        return False
    sku = str(getattr(product, "sku", "") or "")
    if sku in FIELD_BOOST_SKUS:
        return True
    payload = getattr(product, "fulfillment_json", None) or {}
    return bool(payload.get("field_boost_level"))


def _format_remaining(seconds: int) -> str:
    if seconds <= 0:
        return "0m"
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    if days > 0:
        return f"{days}d {hours}h"
    if hours > 0:
        return f"{hours}h {minutes}m"
    return f"{max(1, minutes)}m"


def active_field_boost_snapshot(
    user_id: int | None,
    *,
    session=None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Return current active Thermodynamic Field Boost state for a user."""
    now_utc = _utcnow(now)
    empty = {
        "active": False,
        "level": 0,
        "boost_pct": 0,
        "multiplier": 1.0,
        "effective_burn_rate": DEFAULT_BASE_BURN_RATE,
        "starts_at": None,
        "ends_at": None,
        "ends_at_iso": None,
        "remaining_seconds": 0,
        "remaining_label": "",
        "next_allowed_sku": "thermodynamic-field-boost-1",
        "can_buy_full_pack": True,
        "boosts": [],
    }
    if not user_id:
        return empty

    session = session or db.session
    ensure_field_boost_table(session)
    now_naive = now_utc.replace(tzinfo=None)
    rows = (
        session.query(EconomicsFieldBoost)
        .filter(
            EconomicsFieldBoost.user_id == user_id,
            EconomicsFieldBoost.status == EntitlementStatus.ACTIVE,
        )
        .order_by(EconomicsFieldBoost.level.desc(), EconomicsFieldBoost.ends_at.desc(), EconomicsFieldBoost.id.desc())
        .all()
    )

    active_rows = []
    for row in rows:
        end_utc = _as_utc(row.ends_at)
        if end_utc is not None and end_utc > now_utc:
            active_rows.append((row, end_utc))

    if not active_rows:
        return empty

    top_row, max_end_utc = max(active_rows, key=lambda pair: (pair[0].level, pair[1]))
    # Chain end date is the furthest active ends_at across active stacked boosts
    furthest_end = max(end_utc for _, end_utc in active_rows)
    remaining_sec = max(0, int((furthest_end - now_utc).total_seconds()))
    level = int(top_row.level)
    next_map = {
        1: "thermodynamic-field-boost-2",
        2: "thermodynamic-field-boost-3",
        3: None,
    }
    return {
        "active": True,
        "level": level,
        "boost_pct": int(top_row.boost_pct),
        "multiplier": round(1.0 + (int(top_row.boost_pct) / 100.0), 4),
        "effective_burn_rate": float(top_row.effective_burn_rate),
        "starts_at": _as_utc(top_row.starts_at),
        "ends_at": furthest_end,
        "ends_at_iso": furthest_end.isoformat(),
        "remaining_seconds": remaining_sec,
        "remaining_label": _format_remaining(remaining_sec),
        "next_allowed_sku": next_map.get(level),
        "can_buy_full_pack": False,
        "boosts": [row.to_dict() for row, _ in active_rows],
    }


def product_purchase_gate(
    product: EconomicsProduct,
    active_snapshot: dict[str, Any],
) -> tuple[bool, str | None, str | None]:
    """Check whether a Field Boost SKU is currently unlockable for the user."""
    if not is_field_boost_product(product):
        return True, None, None

    payload = product.fulfillment_json or {}
    meta = product.metadata_json or {}
    target_level = int(payload.get("field_boost_level") or meta.get("boost_level") or 0)
    is_full_pack = bool(payload.get("is_full_pack") or meta.get("is_full_pack") or product.sku == "thermodynamic-field-boost-pack")
    requires_level = int(payload.get("requires_level") if payload.get("requires_level") is not None else meta.get("requires_level", max(0, target_level - 1)))
    current_level = int(active_snapshot.get("level", 0) or 0)

    if is_full_pack:
        if current_level > 0:
            return False, "field_boost_already_active", f"Field Boost Level {current_level} is already active; upgrade sequentially instead."
        return True, None, None

    if target_level == 1:
        if current_level >= 1:
            return False, "field_boost_already_active", f"Field Boost Level {current_level} is already active."
        return True, None, None

    if current_level < requires_level:
        return False, "field_boost_prerequisite_required", f"Unlock Thermodynamic Field Boost Level {requires_level} first."
    if current_level >= target_level:
        return False, "field_boost_already_active", f"Field Boost Level {current_level} is already active."
    return True, None, None


def validate_field_boost_purchase(
    product: EconomicsProduct,
    user: Any,
    session,
    *,
    now: datetime | None = None,
    quantity: int = 1,
) -> dict[str, Any]:
    """Enforce sequential Field Boost rules before order creation or payment."""
    if not is_field_boost_product(product):
        return {}

    from .service import EconomicsError

    if int(quantity or 1) != 1:
        raise EconomicsError(
            "Thermodynamic Field Boosts can only be purchased one step at a time (quantity 1).",
            code="field_boost_quantity_must_be_one",
            status=400,
        )

    snapshot = active_field_boost_snapshot(getattr(user, "id", None), session=session, now=now)
    allowed, code, message = product_purchase_gate(product, snapshot)
    if not allowed:
        raise EconomicsError(message or "Field Boost prerequisite not met.", code=code or "field_boost_locked", status=409)
    return snapshot


def activate_field_boost(
    order,
    product: EconomicsProduct,
    session,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Activate Level I / II / III or Complete Pack, adding only incremental days on upgrade."""
    from .fulfillment import FulfillmentError

    ensure_field_boost_table(session)
    now_utc = _utcnow(now)
    payload = product.fulfillment_json or {}
    meta = product.metadata_json or {}

    target_level = int(payload.get("field_boost_level") or meta.get("boost_level") or 1)
    is_full_pack = bool(payload.get("is_full_pack") or meta.get("is_full_pack") or product.sku == "thermodynamic-field-boost-pack")
    spec = FIELD_BOOST_LEVELS.get(target_level, FIELD_BOOST_LEVELS[1])
    added_days = int(payload.get("duration_days") or (13 if is_full_pack else spec["added_days"]))
    boost_pct = int(payload.get("boost_pct") or spec["boost_pct"])
    effective_burn_rate = float(payload.get("effective_burn_rate") or spec["effective_burn_rate"])

    # Serialize concurrent boost activations for the same user under row locks.
    (
        session.query(EconomicsFieldBoost)
        .filter(
            EconomicsFieldBoost.user_id == int(order.user_id),
            EconomicsFieldBoost.status == EntitlementStatus.ACTIVE,
        )
        .with_for_update()
        .all()
    )
    snapshot = active_field_boost_snapshot(order.user_id, session=session, now=now_utc)
    allowed, _code, message = product_purchase_gate(product, snapshot)
    if not allowed:
        raise FulfillmentError(message or "Field Boost prerequisite not met during fulfillment.")

    if snapshot["active"] and snapshot["ends_at"] is not None:
        # Upgrade adds ONLY this boost's runtime (e.g. +5d) onto current active end timestamp.
        ends_at = snapshot["ends_at"] + timedelta(days=added_days)
    else:
        ends_at = now_utc + timedelta(days=added_days)

    row = EconomicsFieldBoost(
        user_id=order.user_id,
        order_id=order.id,
        sku=product.sku,
        level=target_level,
        boost_pct=boost_pct,
        effective_burn_rate=effective_burn_rate,
        added_days=added_days,
        starts_at=now_utc.replace(tzinfo=None),
        ends_at=ends_at.replace(tzinfo=None),
        status=EntitlementStatus.ACTIVE,
    )
    session.add(row)
    session.flush()

    return {
        "field_boost_id": row.id,
        "sku": product.sku,
        "level": target_level,
        "is_full_pack": is_full_pack,
        "boost_pct": boost_pct,
        "multiplier": round(1.0 + boost_pct / 100.0, 4),
        "effective_burn_rate": effective_burn_rate,
        "added_days": added_days,
        "starts_at": row.starts_at.isoformat(),
        "ends_at": row.ends_at.isoformat(),
    }


def compute_boosted_activity_burn(
    gross_amount: float,
    *,
    level: int = 0,
    base_burn_rate: float = DEFAULT_BASE_BURN_RATE,
) -> dict[str, float]:
    """Compute boosted gross activity, slightly shrunk burn rate, and higher absolute burn."""
    gross = max(0.0, float(gross_amount or 0.0))
    spec = FIELD_BOOST_LEVELS.get(int(level or 0))
    if spec is None:
        multiplier = 1.0
        eff_rate = float(base_burn_rate)
    else:
        multiplier = 1.0 + (float(spec["boost_pct"]) / 100.0)
        eff_rate = float(spec["effective_burn_rate"])

    boosted_gross = round(gross * multiplier, 10)
    burned = round(boosted_gross * eff_rate, 10)
    net = round(boosted_gross - burned, 10)
    baseline_burn = round(gross * float(base_burn_rate), 10)
    return {
        "base_gross": gross,
        "multiplier": round(multiplier, 4),
        "boosted_gross": boosted_gross,
        "effective_burn_rate": eff_rate,
        "burned_amount": burned,
        "baseline_burn": baseline_burn,
        "extra_burned_vs_base": round(burned - baseline_burn, 10),
        "net_amount": net,
    }
