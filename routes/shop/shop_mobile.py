"""Condensed mobile shop catalog — pick a McCC tier, choose McCC / FUEL / GAS payout."""

from __future__ import annotations

from typing import Any

from routes.shop.shop_bundles import SHOP_BUNDLES

SHOP_RESOURCE_RATIO = {"mccc": 1, "fuel": 3, "gas": 12}
MAX_SHOP_TIER = 13


def _tier_ref_bundle(tier: int) -> dict | None:
    return next((b for b in SHOP_BUNDLES if b.get("mccc_balance") == tier), None)


def build_mobile_shop_catalog() -> dict[str, Any]:
    tiers: list[dict[str, Any]] = []
    for tier in range(1, MAX_SHOP_TIER + 1):
        ref = _tier_ref_bundle(tier)
        if not ref:
            continue
        fuel_amt = tier * SHOP_RESOURCE_RATIO["fuel"]
        gas_amt = tier * SHOP_RESOURCE_RATIO["gas"]
        tiers.append(
            {
                "tier": tier,
                "price_eur": float(ref["price"]),
                "rewards": {
                    "mccc": tier,
                    "fuel": fuel_amt,
                    "gas": gas_amt,
                },
                "bonus": {
                    "tinteractions": int(ref.get("tinteractions") or 0),
                    "pinteractions": int(ref.get("pinteractions") or 0),
                },
                "bundle_names": {
                    "mccc": f"{tier} x McCC",
                    "fuel": f"{fuel_amt} x FUEL",
                    "gas": f"{gas_amt} x GAS",
                },
            }
        )
    return {
        "conversion": dict(SHOP_RESOURCE_RATIO),
        "conversion_label": "1 McCC = 3 FUEL = 12 GAS",
        "tiers": tiers,
    }


def resolve_mobile_shop_bundle(tier: int, resource: str) -> dict | None:
    """Map mobile tier + resource choice to an existing desktop bundle row."""
    try:
        tier_n = int(tier)
    except (TypeError, ValueError):
        return None
    if tier_n < 1 or tier_n > MAX_SHOP_TIER:
        return None

    key = (resource or "").strip().lower()
    if key == "mccc":
        bundle_name = f"{tier_n} x McCC"
    elif key == "fuel":
        bundle_name = f"{tier_n * SHOP_RESOURCE_RATIO['fuel']} x FUEL"
    elif key == "gas":
        bundle_name = f"{tier_n * SHOP_RESOURCE_RATIO['gas']} x GAS"
    else:
        return None

    return next((b for b in SHOP_BUNDLES if b.get("name") == bundle_name), None)
