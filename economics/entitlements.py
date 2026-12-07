"""Upload entitlements and quota helpers.

The existing app still owns the upload route. This module only answers two
questions: how many upload slots does a user have, and how should a purchased
``+1 Upload`` entitlement be consumed.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import or_

from extensions import db

from .models import EntitlementStatus, PlaylistEntitlement, UploadEntitlement
from .pricing import normalize_tier

# Canonical upload limits. Keys are lower-case and include every current tier.
UPLOAD_LIMITS: dict[str, int] = {
    "guest": 0,
    "outer": 2,
    "iron": 5,
    "bronze": 9,
    "silver": 18,
    "gold": 35,
    "platinum": 71,
    "emerald": 109,
    "diamond": 159,
    "saphir": 231,
    "pearl": 320,
}

DEFAULT_UPLOAD_LIMIT = UPLOAD_LIMITS["iron"]

# Canonical playlist limits per membership tier.
PLAYLIST_LIMITS: dict[str, int] = {
    "guest": 0,
    "outer": 1,
    "iron": 2,
    "bronze": 3,
    "silver": 5,
    "gold": 10,
    "platinum": 20,
    "emerald": 35,
    "diamond": 50,
    "saphir": 75,
    "pearl": 100,
}

DEFAULT_PLAYLIST_LIMIT = PLAYLIST_LIMITS["iron"]

# Canonical Studio Vault Storage base allowances (in GB) per membership tier.
VAULT_STORAGE_LIMITS_GB: dict[str, int] = {
    "guest": 0,
    "outer": 1,
    "iron": 2,
    "bronze": 4,
    "silver": 8,
    "gold": 15,
    "platinum": 30,
    "emerald": 50,
    "diamond": 75,
    "saphir": 100,
    "pearl": 150,
}

DEFAULT_VAULT_STORAGE_GB = VAULT_STORAGE_LIMITS_GB["iron"]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def base_upload_limit(badge: str | None) -> int:
    key = str(badge or "").strip().lower()
    if key in UPLOAD_LIMITS:
        return UPLOAD_LIMITS[key]
    return UPLOAD_LIMITS.get(normalize_tier(badge), DEFAULT_UPLOAD_LIMIT)


def upload_pass_credit_cap(badge: str | None) -> int:
    return max(0, base_upload_limit(badge) - 1)


def base_playlist_limit(badge: str | None) -> int:
    return PLAYLIST_LIMITS.get(normalize_tier(badge), DEFAULT_PLAYLIST_LIMIT)


def base_vault_storage_gb(badge: str | None) -> int:
    return VAULT_STORAGE_LIMITS_GB.get(normalize_tier(badge), DEFAULT_VAULT_STORAGE_GB)


def _json_dict(raw: Any) -> dict:
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (TypeError, ValueError):
            return {}
    return raw if isinstance(raw, dict) else {}


def _is_storage_product(product) -> bool:
    if product is None:
        return False
    sku = str(getattr(product, "sku", "") or "").lower()
    fulfillment_type = str(getattr(product, "fulfillment_type", "") or "").lower()
    product_type = str(getattr(product, "product_type", "") or "").lower()
    name = str(getattr(product, "name", "") or "").lower()
    return (
        "storage" in sku
        or "storage" in fulfillment_type
        or product_type == "storage"
        or "vault storage" in name
    )


def _as_int(value, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _gb_from_name(name: str | None) -> int:
    match = re.search(r"(\d+)\s*gb", str(name or ""), flags=re.IGNORECASE)
    return _as_int(match.group(1)) if match else 0


def _storage_gb_for_order(order, product, details=None) -> int:
    """Gigabytes granted by one paid storage order."""
    granted = _as_int(_json_dict(details).get("storage_gb_granted", 0))
    if granted > 0:
        return granted
    snapshot = _json_dict(getattr(order, "pricing_snapshot", None))
    granted = _as_int(snapshot.get("storage_gb_granted", 0))
    if granted > 0:
        return granted
    payload = _json_dict(getattr(product, "fulfillment_json", None))
    per_unit = _as_int(payload.get("storage_gb", 0))
    if per_unit <= 0:
        per_unit = _gb_from_name(getattr(product, "name", None))
    if per_unit <= 0 and _is_storage_product(product):
        per_unit = 5
    if per_unit <= 0:
        return 0
    return per_unit * _as_int(getattr(order, "quantity", 1), 1)


def _storage_order_rows(user_id: int, session):
    from .models import EconomicsFulfillment, EconomicsOrder, EconomicsProduct, OrderStatus

    rows = (
        session.query(EconomicsOrder, EconomicsProduct)
        .join(EconomicsProduct, EconomicsProduct.id == EconomicsOrder.product_id)
        .filter(
            EconomicsOrder.user_id == user_id,
            EconomicsOrder.status.in_((OrderStatus.PAID, OrderStatus.FULFILLED)),
        )
        .order_by(EconomicsOrder.id.desc())
        .all()
    )
    try:
        fulfillment_rows = (
            session.query(EconomicsFulfillment)
            .filter(EconomicsFulfillment.user_id == user_id)
            .all()
        )
    except Exception:
        fulfillment_rows = []
    fulfillments = {
        int(item.order_id): item
        for item in fulfillment_rows
        if item.order_id
    }
    matched = []
    for order, product in rows:
        fulfillment = fulfillments.get(int(order.id))
        details = fulfillment.details_json if fulfillment is not None else None
        if not _is_storage_product(product) and "storage" not in str(
            getattr(fulfillment, "fulfillment_type", "") or ""
        ):
            continue
        granted = _storage_gb_for_order(order, product, details)
        if granted <= 0:
            continue
        matched.append((order, product, granted))
    return matched


def purchased_vault_storage_gb(user_id: int, session=None) -> int:
    """Sum of extra Studio Vault GB bought through economics."""
    session = session or db.session
    return sum(granted for _order, _product, granted in _storage_order_rows(user_id, session))


def get_user_storage_purchases(user_id: int, session=None) -> list[dict]:
    """Paid Studio Vault purchases for history and analytics."""
    session = session or db.session
    items = []
    for order, product, granted in _storage_order_rows(user_id, session):
        curr = (order.currency or "EUR").upper()
        amt = order.amount_minor or 0
        if curr in ("EUR", "USD", "GBP"):
            price_display = f"€{amt / 100:.2f}" if curr == "EUR" else f"{amt / 100:.2f} {curr}"
        else:
            price_display = f"{amt / 100:.2f} {curr}"
        items.append({
            "id": order.id,
            "reference": order.reference,
            "product_name": product.name if product else "Studio Vault Storage",
            "product_sku": product.sku if product else "storage-extension",
            "quantity": order.quantity or 1,
            "storage_gb": granted,
            "currency": curr,
            "price_display": price_display,
            "status": order.status,
            "created_at": order.created_at,
            "created_at_fmt": order.created_at.strftime("%Y-%m-%d %H:%M") if order.created_at else "",
        })
    return items


def vault_storage_snapshot(user_id: int, badge: str | None, session=None) -> dict[str, int]:
    base_gb = base_vault_storage_gb(badge)
    purchased_gb = purchased_vault_storage_gb(user_id, session=session)
    return {
        "base_gb": base_gb,
        "purchased_gb": purchased_gb,
        "total_gb": base_gb + purchased_gb,
    }


def total_vault_storage_gb(user_id: int, badge: str | None, session=None) -> int:
    return vault_storage_snapshot(user_id, badge, session=session)["total_gb"]


def _upload_credit_count(user_id: int, statuses, session=None) -> int:
    session = session or db.session
    total = (
        session.query(UploadEntitlement)
        .filter(
            UploadEntitlement.user_id == user_id,
            UploadEntitlement.status.in_(statuses),
        )
        .with_entities(db.func.coalesce(db.func.sum(UploadEntitlement.quantity), 0))
        .scalar()
    )
    return int(total or 0)


def active_upload_credit_count(user_id: int, session=None) -> int:
    """Unused purchased upload slots."""
    return _upload_credit_count(user_id, (EntitlementStatus.ACTIVE,), session=session)


def consumed_upload_credit_count(user_id: int, session=None) -> int:
    """Purchased upload slots already used by existing tracks."""
    return _upload_credit_count(user_id, (EntitlementStatus.CONSUMED,), session=session)


def purchased_upload_credit_count(user_id: int, session=None) -> int:
    """All non-revoked upload slots bought by the user."""
    return active_upload_credit_count(user_id, session=session) + consumed_upload_credit_count(
        user_id, session=session
    )


def upload_quota_snapshot(user=None, *, badge=None, user_id=None, session=None) -> dict[str, int]:
    """Return the effective upload capacity for a user.

    Consumed credits must stay in the capacity calculation: the track that
    consumed them is still counted in ``used``, so dropping them would double
    count one extra upload and make further purchased passes unusable.
    """
    session = session or db.session
    if user is not None:
        if badge is None:
            badge = getattr(user, "badge", None)
        if user_id is None:
            user_id = getattr(user, "id", None)

    base = base_upload_limit(badge)
    cap = upload_pass_credit_cap(badge)
    uid = int(user_id) if user_id is not None else None
    owned_active = active_upload_credit_count(uid, session=session) if uid is not None else 0
    owned_consumed = consumed_upload_credit_count(uid, session=session) if uid is not None else 0
    owned_total = owned_active + owned_consumed
    purchased = min(owned_total, cap)
    consumed = min(owned_consumed, purchased)
    active = purchased - consumed
    used = _track_count(uid, session) if uid is not None else 0
    total = base + purchased
    return {
        "base": base,
        "active_credits": active,
        "consumed_credits": consumed,
        "purchased_credits": purchased,
        "purchased_credits_owned": owned_total,
        "purchased_credits_cap": cap,
        "remaining_purchasable_credits": max(0, cap - owned_total),
        "total": total,
        "used": used,
        "remaining": total - used,
    }


def active_playlist_credit_count(user_id: int, session=None) -> int:
    session = session or db.session
    total = (
        session.query(PlaylistEntitlement)
        .filter(
            PlaylistEntitlement.user_id == user_id,
            PlaylistEntitlement.status == EntitlementStatus.ACTIVE,
        )
        .with_entities(db.func.coalesce(db.func.sum(PlaylistEntitlement.quantity), 0))
        .scalar()
    )
    return int(total or 0)


def grant_upload_credit(
    user_id: int,
    *,
    order_id: int | None = None,
    source: str = "purchase",
    session=None,
) -> UploadEntitlement:
    session = session or db.session
    entitlement = UploadEntitlement(
        user_id=user_id,
        order_id=order_id,
        quantity=1,
        status=EntitlementStatus.ACTIVE,
        source=source,
    )
    session.add(entitlement)
    session.flush()
    return entitlement


def grant_playlist_credit(
    user_id: int,
    *,
    order_id: int | None = None,
    source: str = "purchase",
    session=None,
) -> PlaylistEntitlement:
    session = session or db.session
    entitlement = PlaylistEntitlement(
        user_id=user_id,
        order_id=order_id,
        quantity=1,
        status=EntitlementStatus.ACTIVE,
        source=source,
    )
    session.add(entitlement)
    session.flush()
    return entitlement


def grant_upload_credits(
    user_id: int,
    count: int,
    *,
    order_id: int | None = None,
    source: str = "purchase",
    session=None,
) -> list[UploadEntitlement]:
    session = session or db.session
    count = max(0, int(count or 0))
    return [
        grant_upload_credit(user_id, order_id=order_id, source=source, session=session)
        for _ in range(count)
    ]


def grant_playlist_credits(
    user_id: int,
    count: int,
    *,
    order_id: int | None = None,
    source: str = "purchase",
    session=None,
) -> list[PlaylistEntitlement]:
    session = session or db.session
    count = max(0, int(count or 0))
    return [
        grant_playlist_credit(user_id, order_id=order_id, source=source, session=session)
        for _ in range(count)
    ]


def _get_playlist_model():
    try:
        from routes.track.track_routes import Playlist
        return Playlist
    except Exception:
        pass
    try:
        from app import Playlist
        return Playlist
    except Exception:
        pass
    return db.metadata.tables.get("playlists")


def _playlist_count(user_id: int, session) -> int:
    model = _get_playlist_model()
    if model is None:
        return 0
    if hasattr(model, "user_id"):
        return int(
            session.query(model)
            .filter(model.user_id == user_id)
            .count()
        )
    return int(
        session.query(model)
        .filter(model.c.user_id == user_id)
        .count()
    )


def consume_playlist_credit_if_needed(
    user: Any,
    *,
    playlist_id: int | None = None,
    session=None,
    used_count: int | None = None,
) -> PlaylistEntitlement | None:
    """Consume one active playlist credit if the user's playlist count exceeds base allowance."""
    session = session or db.session
    user_id = int(getattr(user, "id"))
    badge = getattr(user, "badge", None)
    used = _playlist_count(user_id, session) if used_count is None else int(used_count)
    if used <= base_playlist_limit(badge):
        return None

    entitlement = (
        session.query(PlaylistEntitlement)
        .filter(
            PlaylistEntitlement.user_id == user_id,
            PlaylistEntitlement.status == EntitlementStatus.ACTIVE,
        )
        .order_by(PlaylistEntitlement.id.asc())
        .with_for_update()
        .first()
    )
    if entitlement is None:
        return None

    entitlement.status = EntitlementStatus.CONSUMED
    entitlement.consumed_at = _utcnow()
    entitlement.consumed_playlist_id = playlist_id
    session.commit()
    return entitlement


def release_playlist_credit_if_consumed(
    playlist_id: int,
    session=None,
) -> PlaylistEntitlement | None:
    """Release a consumed playlist entitlement back to active if the playlist was deleted."""
    session = session or db.session
    entitlement = (
        session.query(PlaylistEntitlement)
        .filter(
            PlaylistEntitlement.consumed_playlist_id == playlist_id,
            PlaylistEntitlement.status == EntitlementStatus.CONSUMED,
        )
        .first()
    )
    if entitlement is None:
        return None

    entitlement.status = EntitlementStatus.ACTIVE
    entitlement.consumed_playlist_id = None
    entitlement.consumed_at = None
    session.commit()
    return entitlement


def _track_count(user_id: int, session) -> int:
    # Imported lazily so this module stays importable without the full app.
    from blockchain_models import Track

    return int(
        session.query(Track)
        .filter(
            Track.user_id == user_id,
            or_(Track.is_deleted.is_(False), Track.is_deleted.is_(None)),
        )
        .count()
    )


def consume_upload_credit_if_needed(
    user: Any,
    *,
    track_id: int | None = None,
    session=None,
    used_count: int | None = None,
) -> UploadEntitlement | None:
    """Consume one active credit if the user's quota actually used it.

    A credit is only consumed when the number of accepted uploads exceeds the
    membership's base allowance. Users who buy a credit but stay below their
    base allowance keep the credit for later.
    """
    session = session or db.session
    user_id = int(getattr(user, "id"))
    badge = getattr(user, "badge", None)
    used = _track_count(user_id, session) if used_count is None else int(used_count)
    already_consumed = consumed_upload_credit_count(user_id, session=session)
    if already_consumed >= upload_pass_credit_cap(badge):
        return None
    if used <= base_upload_limit(badge) + already_consumed:
        return None
    if track_id is not None:
        duplicate = (
            session.query(UploadEntitlement.id)
            .filter(
                UploadEntitlement.user_id == user_id,
                UploadEntitlement.status == EntitlementStatus.CONSUMED,
                UploadEntitlement.consumed_track_id == track_id,
            )
            .first()
        )
        if duplicate is not None:
            return None

    entitlement = (
        session.query(UploadEntitlement)
        .filter(
            UploadEntitlement.user_id == user_id,
            UploadEntitlement.status == EntitlementStatus.ACTIVE,
        )
        .order_by(UploadEntitlement.id.asc())
        .with_for_update()
        .first()
    )
    if entitlement is None:
        return None

    entitlement.status = EntitlementStatus.CONSUMED
    entitlement.consumed_at = _utcnow()
    entitlement.consumed_track_id = track_id
    session.commit()
    return entitlement


def get_user_upload_passes(user_id: int, session=None) -> list[dict]:
    """Retrieve all purchased upload entitlements for a user with order & track details."""
    session = session or db.session
    from blockchain_models import Track
    from .models import EconomicsOrder, EconomicsProduct

    ents = (
        session.query(UploadEntitlement)
        .filter(UploadEntitlement.user_id == user_id)
        .order_by(UploadEntitlement.id.desc())
        .all()
    )
    results = []
    for e in ents:
        ord_obj = session.get(EconomicsOrder, e.order_id) if e.order_id else None
        prod = session.get(EconomicsProduct, ord_obj.product_id) if (ord_obj and ord_obj.product_id) else None
        trk = session.get(Track, e.consumed_track_id) if e.consumed_track_id else None

        price_display = ""
        if ord_obj:
            curr = (ord_obj.currency or "EUR").upper()
            amt = ord_obj.amount_minor or 0
            if curr in ("EUR", "USD", "GBP"):
                price_display = f"€{amt / 100:.2f}" if curr == "EUR" else f"{amt / 100:.2f} {curr}"
            else:
                price_display = f"{amt / 100:.2f} {curr}" if amt >= 100 else f"{amt / 100} {curr}"

        status_val = (e.status or "active").lower()
        results.append({
            "id": e.id,
            "quantity": e.quantity or 1,
            "status": status_val,
            "is_active": status_val == "active",
            "is_consumed": status_val == "consumed",
            "created_at": e.created_at,
            "created_at_fmt": e.created_at.strftime("%Y-%m-%d %H:%M") if e.created_at else "",
            "consumed_at": e.consumed_at,
            "consumed_at_fmt": e.consumed_at.strftime("%Y-%m-%d %H:%M") if e.consumed_at else "",
            "consumed_track_id": e.consumed_track_id,
            "consumed_track_name": trk.title if trk else (f"Track #{e.consumed_track_id}" if e.consumed_track_id else None),
            "order_reference": ord_obj.reference if ord_obj else None,
            "order_id": e.order_id,
            "product_name": prod.name if prod else f"+{e.quantity or 1} Upload Pass",
            "product_sku": prod.sku if prod else "upload-pass-1",
            "price_display": price_display,
        })
    return results


def get_user_playlist_passes(user_id: int, session=None) -> list[dict]:
    """Retrieve all purchased playlist entitlements for a user with order & playlist details."""
    session = session or db.session
    from .models import EconomicsOrder, EconomicsProduct

    PlaylistModel = _get_playlist_model()
    ents = (
        session.query(PlaylistEntitlement)
        .filter(PlaylistEntitlement.user_id == user_id)
        .order_by(PlaylistEntitlement.id.desc())
        .all()
    )
    results = []
    for e in ents:
        ord_obj = session.get(EconomicsOrder, e.order_id) if e.order_id else None
        prod = session.get(EconomicsProduct, ord_obj.product_id) if (ord_obj and ord_obj.product_id) else None
        pl = session.get(PlaylistModel, e.consumed_playlist_id) if (e.consumed_playlist_id and PlaylistModel and hasattr(PlaylistModel, "name")) else None

        price_display = ""
        if ord_obj:
            curr = (ord_obj.currency or "EUR").upper()
            amt = ord_obj.amount_minor or 0
            if curr in ("EUR", "USD", "GBP"):
                price_display = f"€{amt / 100:.2f}" if curr == "EUR" else f"{amt / 100:.2f} {curr}"
            else:
                price_display = f"{amt / 100:.2f} {curr}" if amt >= 100 else f"{amt / 100} {curr}"

        status_val = (e.status or "active").lower()
        results.append({
            "id": e.id,
            "quantity": e.quantity or 1,
            "status": status_val,
            "is_active": status_val == "active",
            "is_consumed": status_val == "consumed",
            "created_at": e.created_at,
            "created_at_fmt": e.created_at.strftime("%Y-%m-%d %H:%M") if e.created_at else "",
            "consumed_at": e.consumed_at,
            "consumed_at_fmt": e.consumed_at.strftime("%Y-%m-%d %H:%M") if e.consumed_at else "",
            "consumed_playlist_id": e.consumed_playlist_id,
            "consumed_playlist_name": pl.name if pl else (f"Playlist #{e.consumed_playlist_id}" if e.consumed_playlist_id else None),
            "order_reference": ord_obj.reference if ord_obj else None,
            "order_id": e.order_id,
            "product_name": prod.name if prod else f"+{e.quantity or 1} Playlist Slot",
            "product_sku": prod.sku if prod else "playlist-pass-1",
            "price_display": price_display,
        })
    return results


def get_user_purchases(user_id: int, session=None) -> list[dict]:
    """Retrieve full purchase history (economics orders and legacy top-ups) for a user."""
    session = session or db.session
    from .models import EconomicsOrder, EconomicsProduct

    orders = (
        session.query(EconomicsOrder)
        .filter(EconomicsOrder.user_id == user_id)
        .order_by(EconomicsOrder.id.desc())
        .all()
    )
    items = []
    for ord_obj in orders:
        prod = session.get(EconomicsProduct, ord_obj.product_id) if ord_obj.product_id else None
        curr = (ord_obj.currency or "EUR").upper()
        amt = ord_obj.amount_minor or 0
        if curr in ("EUR", "USD", "GBP"):
            price_display = f"€{amt / 100:.2f}" if curr == "EUR" else f"{amt / 100:.2f} {curr}"
        else:
            price_display = f"{amt / 100:.2f} {curr}" if amt >= 100 else f"{amt / 100} {curr}"

        storage_gb = _storage_gb_for_order(ord_obj, prod) if _is_storage_product(prod) else 0
        product_name = prod.name if prod else "Order"
        if storage_gb and f"{storage_gb} GB" not in product_name:
            product_name = f"{product_name} · {storage_gb} GB"
        items.append({
            "id": ord_obj.id,
            "type": "order",
            "reference": ord_obj.reference,
            "product_name": product_name,
            "product_sku": prod.sku if prod else "unknown",
            "storage_gb": storage_gb,
            "quantity": ord_obj.quantity or 1,
            "currency": curr,
            "amount_minor": amt,
            "price_display": price_display,
            "status": ord_obj.status,
            "is_paid": ord_obj.status in ("PAID", "FULFILLED"),
            "created_at": ord_obj.created_at,
            "created_at_fmt": ord_obj.created_at.strftime("%Y-%m-%d %H:%M") if ord_obj.created_at else "",
            "paid_at_fmt": ord_obj.paid_at.strftime("%Y-%m-%d %H:%M") if ord_obj.paid_at else "",
        })

    try:
        from blockchain_models import UserPurchase

        legacy = (
            session.query(UserPurchase)
            .filter(UserPurchase.user_id == user_id)
            .order_by(UserPurchase.created_at.desc())
            .all()
        )
        for lp in legacy:
            items.append({
                "id": lp.id,
                "type": "legacy",
                "reference": f"TOPUP-{lp.id}",
                "product_name": lp.bundle_name or "Balance Top-up",
                "product_sku": "topup",
                "quantity": 1,
                "currency": "EUR",
                "amount_minor": int(float(lp.amount or 0) * 100),
                "price_display": f"€{float(lp.amount or 0):.2f}",
                "status": "COMPLETED",
                "is_paid": True,
                "created_at": lp.created_at,
                "created_at_fmt": lp.created_at.strftime("%Y-%m-%d %H:%M") if lp.created_at else "",
                "paid_at_fmt": lp.created_at.strftime("%Y-%m-%d %H:%M") if lp.created_at else "",
            })
    except Exception:
        pass

    def _sort_key(item):
        ca = item.get("created_at")
        if ca is None:
            return datetime.min.replace(tzinfo=timezone.utc)
        if ca.tzinfo is None:
            return ca.replace(tzinfo=timezone.utc)
        return ca

    items.sort(key=_sort_key, reverse=True)
    return items

