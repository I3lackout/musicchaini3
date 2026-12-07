"""Bounded, transparent Economics pricing.

V1 rules
--------
* Every product has a base price in integer EUR cents.
* Membership gives a *defined* discount (configured below).
* The TFE / participation adjustment can only *lower* the price for
  contribution; inactivity never makes a product more expensive.
* The adjustment is bounded, so no product can become free or absurdly
  expensive through personalised pricing.
* Every quote returns a full snapshot explaining every step.

The constants below are V1 defaults and are deliberately centralised so
they can be reviewed and changed without touching order logic.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Mapping

# Discount in basis points (1 bps = 0.01%). 0 = no discount.
# These are *defaults* and should be signed off by the product owner before
# they are treated as final business policy.
MEMBERSHIP_DISCOUNT_BPS: dict[str, int] = {
    "iron": 0,
    "bronze": 250,
    "silver": 500,
    "gold": 750,
    "platinum": 1000,
    "emerald": 1250,
    "diamond": 1500,
    "saphir": 1750,
    "pearl": 2000,
}

# Maximum TFE contribution discount (20%). Applied as a coefficient between
# 0.80 and 1.00. Inactivity yields 0% discount, never a surcharge.
TFE_MAX_DISCOUNT_BPS = 2000

# Hard guard rails for the personalised price relative to the base price.
MIN_PRICE_FACTOR_BPS = 5000   # never below 50% of base
MAX_PRICE_FACTOR_BPS = 10000  # never above 100% of base

TIER_ALIASES = {
    "iron": "iron",
    "bronze": "bronze",
    "silver": "silver",
    "gold": "gold",
    "platinum": "platinum",
    "emerald": "emerald",
    "diamond": "diamond",
    "saphir": "saphir",
    "sapphire": "saphir",
    "pearl": "pearl",
}


def normalize_tier(tier: str | None) -> str:
    if not tier:
        return "iron"
    return TIER_ALIASES.get(str(tier).strip().lower(), "iron")


def _round_minor(value: Decimal) -> int:
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _apply_bps(amount_minor: int, factor_bps: int) -> int:
    return _round_minor(Decimal(int(amount_minor)) * Decimal(int(factor_bps)) / Decimal(10000))


def coerce_activity_score(activity_score: Any | None) -> float:
    """Clamp an externally supplied score to the documented 0..1 range."""
    if activity_score is None:
        return 0.0
    try:
        score = float(activity_score)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(1.0, score))


def compute_activity_score(user: Any | None) -> float:
    """Return the TFE contribution score for a user.

    Uses the rolling 95-day participation model in economics.analytics.
    Falls back gracefully to 0.0 if user has no ID or query fails.
    """
    if user is None:
        return 0.0
    uid = getattr(user, "id", None)
    if not uid:
        return 0.0
    try:
        from .analytics import compute_tfe_participation
        res = compute_tfe_participation(int(uid))
        return coerce_activity_score(res.get("score", 0.0))
    except Exception:
        return 0.0


def quote_price(
    base_price_minor: int,
    *,
    quantity: int = 1,
    membership_tier: str | None = None,
    activity_score: float | None = None,
    currency: str = "EUR",
) -> dict:
    """Build a locked, self-explaining price quote.

    ``base_price_minor`` is the per-unit catalog price. The returned
    ``amount_minor`` is the final amount for ``quantity`` units.
    """
    quantity = max(1, int(quantity or 1))
    unit_base = max(0, int(base_price_minor or 0))
    base_amount = unit_base * quantity

    tier = normalize_tier(membership_tier)
    membership_bps = max(0, min(10000, int(MEMBERSHIP_DISCOUNT_BPS.get(tier, 0))))
    membership_factor_bps = 10000 - membership_bps
    after_membership = _apply_bps(base_amount, membership_factor_bps)

    score = coerce_activity_score(activity_score)
    tfe_bps = int(round(TFE_MAX_DISCOUNT_BPS * score))
    tfe_bps = max(0, min(TFE_MAX_DISCOUNT_BPS, tfe_bps))
    tfe_factor_bps = 10000 - tfe_bps
    after_tfe = _apply_bps(after_membership, tfe_factor_bps)

    # Guard rails: TFE can only reduce the price; the floor prevents a
    # pathological score or misconfiguration from making a product free.
    floor = _apply_bps(base_amount, MIN_PRICE_FACTOR_BPS)
    ceiling = _apply_bps(base_amount, MAX_PRICE_FACTOR_BPS)
    final_amount = min(after_tfe, after_membership)
    final_amount = max(floor, min(final_amount, ceiling))

    return {
        "currency": currency,
        "quantity": quantity,
        "unit_base_price_minor": unit_base,
        "base_amount_minor": base_amount,
        "membership_tier": tier,
        "membership_discount_bps": membership_bps,
        "membership_discount_minor": base_amount - after_membership,
        "activity_score": round(score, 4),
        "tfe_discount_bps": tfe_bps,
        "tfe_discount_minor": after_membership - final_amount,
        "amount_minor": final_amount,
        "amount": f"{final_amount / 100:.2f}",
        "guard_rails": {
            "min_price_factor_bps": MIN_PRICE_FACTOR_BPS,
            "max_price_factor_bps": MAX_PRICE_FACTOR_BPS,
            "tfe_can_only_discount": True,
        },
    }


def quote_product(product: Any, *, user: Any | None = None, quantity: int = 1) -> dict:
    """Convenience wrapper for quoting a catalog product for a user."""
    tier = getattr(user, "badge", None) or getattr(user, "tier", None) if user else None
    score = compute_activity_score(user)
    quote = quote_price(
        int(getattr(product, "base_price_minor", 0) or 0),
        quantity=quantity,
        membership_tier=tier,
        activity_score=score,
        currency=getattr(product, "currency", "EUR") or "EUR",
    )
    quote["sku"] = getattr(product, "sku", None)
    return quote


def quote_from_snapshot(snapshot: Mapping | None) -> dict | None:
    """Return the immutable quote stored on an order, if present."""
    if not snapshot:
        return None
    return dict(snapshot)
