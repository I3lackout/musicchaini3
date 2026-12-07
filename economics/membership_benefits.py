"""Isolated membership commerce design prototype; never used by checkout.

No environment switch activates this module. Simulations are explicitly marked
non-payable. Existing pricing, reward constants and ledgers remain independent.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from types import MappingProxyType
from typing import Any


@dataclass(frozen=True)
class CommercePolicy:
    identifier: str = "membership-commerce-v0.1"
    version: int = 3
    source: str = "earned_membership"
    category: str = "commerce_discount"
    currency: str = "EUR"
    stacking_group: str = "earned_membership_commerce"
    priority: int = 100
    max_discount_bps: int = 610
    approval_state: str = "candidate"
    active: bool = False
    audit_note: str = "Proposed; requires explicit owner approval before activation."


POLICY = CommercePolicy()
DISCOUNT_BPS = MappingProxyType({
    "outer": 0, "iron": 100, "bronze": 140, "silver": 190,
    "gold": 250, "platinum": 310, "emerald": 380,
    "diamond": 450, "saphir": 530, "pearl": 610,
})


def _integer(value: int, name: str, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name} must be an integer between {low} and {high}")
    return value


def preview_commerce(
    unit_price_minor: int, *, sku: str, membership_rank: str | None,
    quantity: int = 1, currency: str = "EUR", settlement_currency: str = "EUR",
    eligible: bool = False, allowed_platforms: tuple[str, ...] = (),
    platform: str = "web", mixed_currency: bool = False,
    minimum_unit_price_minor: int = 1, simulate: bool = False,
) -> dict[str, Any]:
    """Evaluate server-owned inputs locally. This is NOT an order quote.

    Product eligibility and platform allowlists default to deny. Unknown ranks receive no benefit. Pearl is an unapproved 6.1% candidate. Round the extended
    line total once, half-up in integer cents, then apply the product floor.
    """
    _integer(unit_price_minor, "unit_price_minor", 1, 10**12)
    _integer(quantity, "quantity", 1, 100)
    _integer(minimum_unit_price_minor, "minimum_unit_price_minor", 1, unit_price_minor)
    for name, value in (("eligible", eligible), ("mixed_currency", mixed_currency), ("simulate", simulate)):
        if type(value) is not bool:
            raise ValueError(f"{name} must be a boolean")
    if not isinstance(sku, str) or not sku.strip():
        raise ValueError("sku is required")
    rank = str(membership_rank or "").strip().lower()
    if rank == "sapphire":
        rank = "saphir"
    reason = "eligible"
    if currency != "EUR" or settlement_currency != "EUR":
        reason = "eur_only"
    elif mixed_currency:
        reason = "mixed_currency_excluded"
    elif not eligible or platform not in allowed_platforms:
        reason = "product_or_platform_excluded"
    elif rank not in DISCOUNT_BPS:
        reason = "rank_policy_missing"
    eligible_bps = DISCOUNT_BPS.get(rank, 0) if reason == "eligible" else 0
    bps = eligible_bps if simulate else 0
    base = unit_price_minor * quantity
    # Positive integer HALF_UP; no float conversion or duplicated benefit pass.
    discounted = (base * (10000 - bps) + 5000) // 10000
    amount = max(minimum_unit_price_minor * quantity, discounted)
    snapshot = {
        "policy_id": POLICY.identifier, "policy_version": POLICY.version,
        "source": POLICY.source, "category": POLICY.category,
        "stacking_group": POLICY.stacking_group, "activated": False,
        "mode": "simulation" if simulate else "disabled",
        "usable_for_checkout": False, "sku": sku, "membership_rank": rank,
        "currency": currency, "settlement_currency": settlement_currency,
        "platform": platform, "quantity": quantity,
        "unit_price_minor": unit_price_minor, "base_amount_minor": base,
        "minimum_unit_price_minor": minimum_unit_price_minor,
        "eligibility_reason": reason, "eligible_discount_bps": eligible_bps,
        "evaluated_discount_bps": bps, "savings_minor": base - amount,
        "amount_minor": amount,
    }
    # Content identity only: never a signature or proof of payment/authorization.
    snapshot["content_sha256"] = sha256(json.dumps(
        snapshot, sort_keys=True, separators=(",", ":")
    ).encode()).hexdigest()
    return snapshot


def preview_tv_listening(user, *, track=None, active_playback=None, session=None, now=None):
    """Read-only listener rate adapter for the TV+ investigation.

    Delegate to the canonical path exactly once. Premium adds no new reward
    factor. Creator/chain settlement must keep using the existing commit path;
    this listener preview must never be used to settle any leg.
    """
    from routes.helpers.playtime_economics import (
        listener_playtime_sec_rates, resolve_listener_field_boost,
    )
    boost = resolve_listener_field_boost(getattr(user, "id", None), session=session, now=now)
    rates = listener_playtime_sec_rates(
        user, track=track, active_playback=active_playback, field_boost=boost,
    )
    return {
        "source": "canonical_playtime_economics", "activated": False,
        "usable_for_settlement": False, "premium_reward_factor": None,
        "rates_per_second": rates, "field_boost": boost,
    }
