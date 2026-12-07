"""Version 1 Economics catalog.

Prices in this file are V1 *placeholders* derived from the existing shop and
the design discussion. They are marked with ``illustrative: True`` in product
metadata and must be reviewed by the owner before real-money launch.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import or_

from .models import (
    EconomicsProduct,
    FulfillmentType,
    ProductType,
)

_PLACEHOLDER_NOTE = (
    "V1 placeholder price. Requires owner approval before live payments."
)

DEFAULT_CATALOG: list[dict[str, Any]] = [
    {
        "sku": "upload-pass-1",
        "name": "Batch Upload Pass (+1)",
        "short_description": "Adds one additional upload entitlement, up to your tier cap.",
        "description": (
            "Grants one additional upload entitlement up to your tier's Batch "
            "Upload Pass cap (base membership limit minus 1). The entitlement "
            "is consumed when an eligible upload uses the extra capacity. "
            "It does not change upload processing priority."
        ),
        "product_type": ProductType.UPLOAD_PASS,
        "fulfillment_type": FulfillmentType.UPLOAD_ENTITLEMENT,
        "base_price_minor": 499,
        "fulfillment_json": {"upload_credits": 1},
        "is_active": True,
        "is_coming_soon": False,
        "sort_order": 10,
        "metadata_json": {
            "phase": "Phase 1",
            "phase_label": "Foundation",
            "resource_prices": {"mccc": 0.33, "fuel": 1.0, "gas": 4.0},
        },
    },
    {
        "sku": "playlist-pass-1",
        "name": "Curator Playlist Slot (+1)",
        "short_description": "Adds one permanent additional playlist capacity slot.",
        "description": (
            "Grants exactly one additional playlist capacity slot beyond your membership tier limit. "
            "Allows creating and curating an additional custom playlist in the Playlists Studio."
        ),
        "product_type": ProductType.PLAYLIST_PASS,
        "fulfillment_type": FulfillmentType.PLAYLIST_ENTITLEMENT,
        "base_price_minor": 449,
        "fulfillment_json": {"playlist_credits": 1},
        "is_active": True,
        "is_coming_soon": False,
        "sort_order": 12,
        "metadata_json": {
            "phase": "Phase 1",
            "phase_label": "Foundation",
            "resource_prices": {"mccc": 0.2967, "fuel": 0.9, "gas": 3.5},
        },
    },
    {
        "sku": "upload-pass-5",
        "name": "Batch Upload Pass (+5)",
        "short_description": "Adds up to 5 upload entitlements, limited by your tier cap.",
        "description": (
            "Grants up to five additional upload entitlements, limited by your "
            "tier's Batch Upload Pass cap (base membership limit minus 1). The "
            "entitlements are consumed as eligible tracks are uploaded."
        ),
        "product_type": ProductType.UPLOAD_PASS,
        "fulfillment_type": FulfillmentType.UPLOAD_ENTITLEMENT,
        "base_price_minor": 1999,
        "fulfillment_json": {"upload_credits": 5},
        "is_active": True,
        "is_coming_soon": False,
        "sort_order": 15,
        "metadata_json": {
            "phase": "Phase 2",
            "phase_label": "Capacity",
            "resource_prices": {"mccc": 0.576, "fuel": 4.0, "gas": 16.0},
        },
    },
    {
        "sku": "mccc-1",
        "name": "1 x McCC",
        "short_description": "One McCC resource unit.",
        "description": "Credits one McCC unit to the MusicChain resource balance.",
        "product_type": ProductType.RESOURCE_PACK,
        "fulfillment_type": FulfillmentType.RESOURCES,
        "base_price_minor": 1498,
        "fulfillment_json": {
            "resources": {"mccc": 1, "tinteractions": 5, "pinteractions": 4}
        },
        "is_active": True,
        "is_coming_soon": False,
        "sort_order": 20,
        "metadata_json": {
            "phase": "Phase 1",
            "phase_label": "Foundation",
        },
    },
    {
        "sku": "fuel-3",
        "name": "3 x FUEL",
        "short_description": "Three FUEL resource units.",
        "description": "Credits three FUEL units to the MusicChain resource balance.",
        "product_type": ProductType.RESOURCE_PACK,
        "fulfillment_type": FulfillmentType.RESOURCES,
        "base_price_minor": 1498,
        "fulfillment_json": {
            "resources": {"fuel": 3, "tinteractions": 5, "pinteractions": 4}
        },
        "is_active": True,
        "is_coming_soon": False,
        "sort_order": 30,
        "metadata_json": {
            "phase": "Phase 1",
            "phase_label": "Foundation",
        },
    },
    {
        "sku": "gas-12",
        "name": "12 x GAS",
        "short_description": "Twelve GAS resource units.",
        "description": "Credits twelve GAS units to the MusicChain resource balance.",
        "product_type": ProductType.RESOURCE_PACK,
        "fulfillment_type": FulfillmentType.RESOURCES,
        "base_price_minor": 1498,
        "fulfillment_json": {
            "resources": {"gas": 12, "tinteractions": 5, "pinteractions": 4}
        },
        "is_active": True,
        "is_coming_soon": False,
        "sort_order": 40,
        "metadata_json": {
            "phase": "Phase 1",
            "phase_label": "Foundation",
        },
    },
    {
        "sku": "starter-bundle",
        "name": "Starter Bundle",
        "short_description": "A convenient entry bundle: 1 McCC, 3 FUEL, 12 GAS.",
        "description": (
            "Convenience bundle for new creators. Bundled price is lower than "
            "buying the three resource packs separately."
        ),
        "product_type": ProductType.BUNDLE,
        "fulfillment_type": FulfillmentType.RESOURCES,
        "base_price_minor": 3999,
        "fulfillment_json": {
            "resources": {
                "mccc": 1,
                "fuel": 3,
                "gas": 12,
                "tinteractions": 10,
                "pinteractions": 8,
            }
        },
        "is_active": True,
        "is_coming_soon": False,
        "sort_order": 50,
        "metadata_json": {
            "phase": "Phase 1",
            "phase_label": "Foundation",
        },
    },
    {
        "sku": "creator-bundle",
        "name": "Creator Bundle",
        "short_description": "3 McCC, 9 FUEL, 36 GAS and interaction credits.",
        "description": (
            "Discounted bundle for active creators. Bundled price is lower "
            "than buying the resource packs separately."
        ),
        "product_type": ProductType.BUNDLE,
        "fulfillment_type": FulfillmentType.RESOURCES,
        "base_price_minor": 11999,
        "fulfillment_json": {
            "resources": {
                "mccc": 3,
                "fuel": 9,
                "gas": 36,
                "tinteractions": 30,
                "pinteractions": 24,
            }
        },
        "is_active": True,
        "is_coming_soon": False,
        "sort_order": 60,
        "metadata_json": {
            "phase": "Phase 1",
            "phase_label": "Foundation",
        },
    },
    {
        "sku": "storage-extension",
        "name": "Studio Vault Storage (+5 GB)",
        "short_description": "High-res stem & video storage (+5 GB).",
        "description": "High-fidelity audio stem vault and creator media storage expansion.",
        "product_type": ProductType.STORAGE,
        "fulfillment_type": FulfillmentType.STORAGE_ENTITLEMENT,
        "base_price_minor": 299,
        "fulfillment_json": {"storage_gb": 5},
        "is_active": True,
        "is_coming_soon": False,
        "sort_order": 70,
        "metadata_json": {
            "phase": "Phase 2",
            "phase_label": "Capacity",
            "resource_prices": {"mccc": 0.20, "fuel": 0.60, "gas": 2.40},
        },
    },
    {
        "sku": "track-spotlight",
        "name": "Track Spotlight",
        "short_description": "Spotlight a track in discovery for 7 days.",
        "description": "Boost track visibility, recommendation placement and discovery weight for 7 days.",
        "product_type": ProductType.BOOST,
        "fulfillment_type": FulfillmentType.BOOST_ENTITLEMENT,
        "base_price_minor": 1499,
        "fulfillment_json": {"spotlight_credits": 1, "duration_days": 7},
        "is_active": True,
        "is_coming_soon": False,
        "sort_order": 75,
        "metadata_json": {
            "phase": "Phase 2",
            "phase_label": "Discovery",
            "resource_prices": {"mccc": 1.00, "fuel": 3.00, "gas": 12.00},
        },
    },
    {
        "sku": "live-boost",
        "name": "Live Session Boost",
        "short_description": "Promote a live stream session.",
        "description": "Top-tier audience notification, discoverability push and attendance reward boost during live broadcasts.",
        "product_type": ProductType.BOOST,
        "fulfillment_type": FulfillmentType.BOOST_ENTITLEMENT,
        "base_price_minor": 999,
        "fulfillment_json": {"live_boost_credits": 1},
        "is_active": True,
        "is_coming_soon": False,
        "sort_order": 80,
        "metadata_json": {
            "phase": "Phase 3",
            "phase_label": "Community",
            "resource_prices": {"mccc": 0.67, "fuel": 2.00, "gas": 8.00},
        },
    },
    {
        "sku": "thermodynamic-field-boost-1",
        "name": "Thermodynamic Field Boost · Level I",
        "short_description": "Unlock Level I (3 days · +15% boost · 16.5% eff. burn).",
        "description": (
            "Entry-level Thermodynamic Field Boost. Active for 3 days with +15% activity boost "
            "and a shrunk 16.5% effective burn rate (higher total burn vs. unboosted 18%). "
            "Required before unlocking Level II. 33% of resource purchases burn into MusicChain."
        ),
        "product_type": ProductType.BOOST,
        "fulfillment_type": FulfillmentType.BOOST_ENTITLEMENT,
        "base_price_minor": 749,
        "fulfillment_json": {
            "field_boost_level": 1,
            "duration_days": 3,
            "boost_pct": 15,
            "effective_burn_rate": 0.165,
            "requires_level": 0,
        },
        "is_active": True,
        "is_coming_soon": False,
        "sort_order": 81,
        "metadata_json": {
            "phase": "Phase 3",
            "phase_label": "Thermodynamic Field",
            "boost_level": 1,
            "requires_level": 0,
            "duration_days": 3,
            "cumulative_days": 3,
            "boost_pct": 15,
            "effective_burn_rate": 0.165,
            "burn_split_pct": 33,
            "resource_prices": {"mccc": 0.50, "fuel": 1.50, "gas": 6.00},
        },
    },
    {
        "sku": "thermodynamic-field-boost-2",
        "name": "Thermodynamic Field Boost · Level II",
        "short_description": "Upgrade (+5 days → 8d total · 32% boost · 15.0% eff. burn).",
        "description": (
            "Mid-tier Thermodynamic Field Boost. Unlockable only while Level I is active; adds +5 days "
            "to your remaining boost runtime (up to 8 days total), lifts boost power to 32% (+17%p), "
            "and trims effective burn to 15.0%. 33% of resource purchases burn into MusicChain."
        ),
        "product_type": ProductType.BOOST,
        "fulfillment_type": FulfillmentType.BOOST_ENTITLEMENT,
        "base_price_minor": 1199,
        "fulfillment_json": {
            "field_boost_level": 2,
            "duration_days": 5,
            "boost_pct": 32,
            "effective_burn_rate": 0.15,
            "requires_level": 1,
        },
        "is_active": True,
        "is_coming_soon": False,
        "sort_order": 82,
        "metadata_json": {
            "phase": "Phase 3",
            "phase_label": "Thermodynamic Field",
            "boost_level": 2,
            "requires_level": 1,
            "duration_days": 5,
            "cumulative_days": 8,
            "boost_pct": 32,
            "effective_burn_rate": 0.15,
            "burn_split_pct": 33,
            "resource_prices": {"mccc": 0.80, "fuel": 2.40, "gas": 9.60},
        },
    },
    {
        "sku": "thermodynamic-field-boost-3",
        "name": "Thermodynamic Field Boost · Level III",
        "short_description": "Max upgrade (+5 days → 13d total · 52% boost · 13.5% eff. burn).",
        "description": (
            "Peak Thermodynamic Field Boost across the full 13-day TFPS window. Unlockable only while "
            "Level II is active; adds +5 days on top (up to 13 days total), lifts boost power to 52% (+20%p), "
            "and trims effective burn to 13.5%. 33% of resource purchases burn into MusicChain."
        ),
        "product_type": ProductType.BOOST,
        "fulfillment_type": FulfillmentType.BOOST_ENTITLEMENT,
        "base_price_minor": 1499,
        "fulfillment_json": {
            "field_boost_level": 3,
            "duration_days": 5,
            "boost_pct": 52,
            "effective_burn_rate": 0.135,
            "requires_level": 2,
        },
        "is_active": True,
        "is_coming_soon": False,
        "sort_order": 83,
        "metadata_json": {
            "phase": "Phase 3",
            "phase_label": "Thermodynamic Field",
            "boost_level": 3,
            "requires_level": 2,
            "duration_days": 5,
            "cumulative_days": 13,
            "boost_pct": 52,
            "effective_burn_rate": 0.135,
            "burn_split_pct": 33,
            "resource_prices": {"mccc": 1.00, "fuel": 3.00, "gas": 12.00},
        },
    },
    {
        "sku": "thermodynamic-field-boost-pack",
        "name": "Thermodynamic Field Boost · Complete Pack (I+II+III)",
        "short_description": "All 3 levels at once (13 days · 52% boost · 13.5% eff. burn · ~13% off).",
        "description": (
            "Bundled unlock for Levels I, II, and III at once with a bundle discount vs. separate steps "
            "(29.99 € vs. 34.47 €). Grants the full 13-day TFPS cycle at +52% boost and 13.5% effective burn. "
            "33% of resource purchases burn into MusicChain."
        ),
        "product_type": ProductType.BOOST,
        "fulfillment_type": FulfillmentType.BOOST_ENTITLEMENT,
        "base_price_minor": 2999,
        "fulfillment_json": {
            "field_boost_level": 3,
            "duration_days": 13,
            "boost_pct": 52,
            "effective_burn_rate": 0.135,
            "requires_level": 0,
            "is_full_pack": True,
        },
        "is_active": True,
        "is_coming_soon": False,
        "sort_order": 84,
        "metadata_json": {
            "phase": "Phase 3",
            "phase_label": "Thermodynamic Field",
            "boost_level": 3,
            "requires_level": 0,
            "is_full_pack": True,
            "duration_days": 13,
            "cumulative_days": 13,
            "boost_pct": 52,
            "effective_burn_rate": 0.135,
            "burn_split_pct": 33,
            "bundle_savings_eur": "4.48",
            "resource_prices": {"mccc": 2.00, "fuel": 6.00, "gas": 24.00},
        },
    },
    {
        "sku": "studio-executive-bundle",
        "name": "Studio Executive Pack",
        "short_description": "6 McCC, 18 FUEL, 72 GAS, +5 Upload Passes & Spotlight.",
        "description": "Comprehensive studio bundle for pro creators and label partners.",
        "product_type": ProductType.BUNDLE,
        "fulfillment_type": FulfillmentType.RESOURCES,
        "base_price_minor": 18999,
        "fulfillment_json": {
            "resources": {
                "mccc": 6,
                "fuel": 18,
                "gas": 72,
                "tinteractions": 50,
                "pinteractions": 40,
            },
            "upload_credits": 5,
        },
        "is_active": True,
        "is_coming_soon": False,
        "sort_order": 85,
        "metadata_json": {
            "phase": "Phase 3",
            "phase_label": "Studio",
        },
    },
    {
        "sku": "resource-exchange",
        "name": "Resource Exchange",
        "short_description": "Convert between internal resources.",
        "description": (
            "Planned dynamic exchange with time-limited, transparent quotes. "
            "Not enabled in V1."
        ),
        "product_type": ProductType.EXCHANGE,
        "fulfillment_type": FulfillmentType.NONE,
        "base_price_minor": 0,
        "is_active": False,
        "is_coming_soon": True,
        "sort_order": 100,
        "metadata_json": {
            "phase": "Phase 3",
            "phase_label": "Ecosystem",
        },
    },
    {
        "sku": "ithree-account",
        "name": "iThree Account",
        "short_description": "EUR account, cards and payments via a regulated partner.",
        "description": (
            "Future financial interface. Requires a licensed partner and a "
            "separate regulatory assessment. Not available in V1."
        ),
        "product_type": ProductType.ACCOUNT,
        "fulfillment_type": FulfillmentType.NONE,
        "base_price_minor": 0,
        "is_active": False,
        "is_coming_soon": True,
        "sort_order": 110,
        "metadata_json": {
            "phase": "Phase 4",
            "phase_label": "Banking",
        },
    },
]


def _normalised_product(item: dict[str, Any]) -> dict[str, Any]:
    data = dict(item)
    metadata = dict(data.get("metadata_json") or {})
    metadata.setdefault("illustrative", True)
    metadata.setdefault("pricing_note", _PLACEHOLDER_NOTE)
    data["metadata_json"] = metadata
    data.setdefault("currency", "EUR")
    data.setdefault("fulfillment_json", None)
    data.setdefault("description", data.get("short_description"))
    return data


def seed_catalog(session, *, update_existing: bool = False) -> dict[str, Any]:
    """Insert missing default products.

    Returns a summary dict with created/updated/skipped SKUs. Existing rows are
    left untouched unless ``update_existing`` is explicitly requested.
    """
    created: list[str] = []
    updated: list[str] = []
    skipped: list[str] = []

    for raw in DEFAULT_CATALOG:
        item = _normalised_product(raw)
        sku = item["sku"]
        product = session.query(EconomicsProduct).filter_by(sku=sku).first()
        if product is None:
            session.add(EconomicsProduct(**item))
            created.append(sku)
            continue
        if update_existing:
            for key, value in item.items():
                if key == "sku":
                    continue
                setattr(product, key, value)
            updated.append(sku)
        else:
            skipped.append(sku)

    session.commit()
    return {"created": created, "updated": updated, "skipped": skipped}


# Prices that must match the catalog even when the product row was seeded earlier.
RESOURCE_PRICE_OVERRIDES = {
    "upload-pass-5": {"mccc": 0.576},
}


def sync_field_boost_catalog(session) -> None:
    """Activate and keep the sequential Thermodynamic Field Boost SKUs & Pack in sync."""
    from .field_boost import FIELD_BOOST_SKUS

    if session.query(EconomicsProduct.id).first() is None:
        return

    changed = False
    for raw in DEFAULT_CATALOG:
        if raw["sku"] not in FIELD_BOOST_SKUS:
            continue
        item = _normalised_product(raw)
        product = session.query(EconomicsProduct).filter_by(sku=item["sku"]).first()
        if product is None:
            session.add(EconomicsProduct(**item))
            changed = True
            continue
        for key, value in item.items():
            if key == "sku":
                continue
            if getattr(product, key) != value:
                setattr(product, key, value)
                changed = True
    if changed:
        session.commit()


def sync_resource_prices(session) -> None:
    """Write canonical resource prices onto existing catalog rows."""
    from sqlalchemy.orm.attributes import flag_modified

    sync_field_boost_catalog(session)

    changed = False
    for sku, prices in RESOURCE_PRICE_OVERRIDES.items():
        product = session.query(EconomicsProduct).filter_by(sku=sku).first()
        if product is None:
            continue
        meta = dict(product.metadata_json or {})
        current = dict(meta.get("resource_prices") or {})
        dirty = False
        for key, value in prices.items():
            if current.get(key) != value:
                current[key] = value
                dirty = True
        if not dirty:
            continue
        meta["resource_prices"] = current
        product.metadata_json = meta
        flag_modified(product, "metadata_json")
        changed = True
    if changed:
        session.commit()


def list_catalog(session, *, include_inactive: bool = False) -> list[EconomicsProduct]:
    sync_resource_prices(session)
    query = session.query(EconomicsProduct)
    if not include_inactive:
        query = query.filter(
            or_(
                EconomicsProduct.is_active.is_(True),
                EconomicsProduct.is_coming_soon.is_(True),
            )
        )
    return query.order_by(EconomicsProduct.sort_order, EconomicsProduct.id).all()
