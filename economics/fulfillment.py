"""Product fulfillment handlers.

Resources are credited to the existing ``User`` balances. This module never
creates a second balance system; it only records an audit entry alongside the
balance change.
"""

from __future__ import annotations

from typing import Any

from extensions import db

from .entitlements import (
    grant_playlist_credits,
    grant_upload_credits,
    purchased_upload_credit_count,
    upload_pass_credit_cap,
)
from .models import (
    EconomicsFulfillment,
    EconomicsLedgerEntry,
    EconomicsProduct,
    FulfillmentType,
)

RESOURCE_ATTRS = {
    "mccc": "mccc_balance",
    "fuel": "fuel_balance",
    "gas": "gas_balance",
    "tinteractions": "tinteraction_balance",
    "pinteractions": "pinteraction_balance",
    "money": "money_balance",
}


class FulfillmentError(Exception):
    pass


def _get_user(user_id: int, session):
    from blockchain_models import User

    user = (
        session.query(User)
        .filter(User.id == int(user_id))
        .with_for_update()
        .first()
    )
    if user is None:
        raise FulfillmentError(f"User {user_id} not found")
    return user


def _apply_resources(order, product: EconomicsProduct, session) -> dict:
    payload = product.fulfillment_json or {}
    resources = payload.get("resources") or {}
    if not resources:
        raise FulfillmentError(f"Product {product.sku} has no resource payload")

    user = _get_user(order.user_id, session)
    applied: dict[str, Any] = {}

    for key, raw_delta in resources.items():
        attr = RESOURCE_ATTRS.get(str(key))
        if attr is None:
            raise FulfillmentError(f"Unknown resource in product payload: {key}")

        delta = float(raw_delta or 0) * int(order.quantity or 1)
        before = getattr(user, attr, 0) or 0
        after = before + delta
        setattr(user, attr, after)

        session.add(
            EconomicsLedgerEntry(
                user_id=order.user_id,
                order_id=order.id,
                resource=str(key),
                delta=delta,
                balance_before=float(before),
                balance_after=float(after),
                note=f"Economics order {order.reference}",
            )
        )
        applied[str(key)] = {
            "delta": delta,
            "balance_before": float(before),
            "balance_after": float(after),
        }

    return {"resources": applied}


def _apply_upload_entitlement(order, product: EconomicsProduct, session) -> dict:
    payload = product.fulfillment_json or {}
    per_unit = int(payload.get("upload_credits", 1) or 0)
    requested = per_unit * int(order.quantity or 1)
    if requested <= 0:
        raise FulfillmentError(f"Product {product.sku} has no upload credit payload")

    try:
        user = _get_user(order.user_id, session)
        badge = getattr(user, "badge", None)
    except FulfillmentError:
        badge = (order.pricing_snapshot or {}).get("membership_tier")
    cap = upload_pass_credit_cap(badge)
    remaining = max(0, cap - purchased_upload_credit_count(order.user_id, session=session))
    granted = min(requested, remaining)
    entitlements = grant_upload_credits(
        order.user_id,
        granted,
        order_id=order.id,
        source="purchase",
        session=session,
    )
    return {
        "upload_credits_requested": requested,
        "upload_credits_granted": granted,
        "upload_credits_skipped": requested - granted,
        "upload_pass_cap": cap,
        "upload_pass_cap_reached": remaining == 0,
        "entitlement_ids": [entitlement.id for entitlement in entitlements],
    }


def _apply_playlist_entitlement(order, product: EconomicsProduct, session) -> dict:
    payload = product.fulfillment_json or {}
    per_unit = int(payload.get("playlist_credits", 1) or 0)
    count = per_unit * int(order.quantity or 1)
    if count <= 0:
        raise FulfillmentError(f"Product {product.sku} has no playlist credit payload")

    entitlements = grant_playlist_credits(
        order.user_id,
        count,
        order_id=order.id,
        source="purchase",
        session=session,
    )
    return {
        "playlist_credits_granted": count,
        "entitlement_ids": [entitlement.id for entitlement in entitlements],
    }


def _apply_storage_entitlement(order, product: EconomicsProduct, session) -> dict:
    payload = product.fulfillment_json or {}
    storage_gb = int(payload.get("storage_gb", 5) or 0) * int(order.quantity or 1)
    return {
        "storage_gb_granted": storage_gb,
        "product_sku": product.sku,
        "note": f"Granted {storage_gb} GB vault storage capacity",
    }


def _apply_boost_entitlement(order, product: EconomicsProduct, session) -> dict:
    payload = product.fulfillment_json or {}
    spotlight_credits = int(payload.get("spotlight_credits", 0) or 0) * int(order.quantity or 1)
    live_boost_credits = int(payload.get("live_boost_credits", 0) or 0) * int(order.quantity or 1)
    field_boost_level = int(payload.get("field_boost_level", 0) or 0)
    details = {
        "spotlight_credits": spotlight_credits,
        "live_boost_credits": live_boost_credits,
        "field_boost_level": field_boost_level,
        "duration_days": payload.get("duration_days", 7),
        "product_sku": product.sku,
    }
    if spotlight_credits:
        from .spotlight import activate_paid_spotlight

        details["spotlight"] = activate_paid_spotlight(order, product, session)
    if field_boost_level:
        from .field_boost import activate_field_boost

        details["field_boost"] = activate_field_boost(
            order,
            product,
            session,
            now=getattr(order, "paid_at", None) or getattr(order, "fulfilled_at", None),
        )
    return details


def apply_fulfillment(order, *, session=None) -> EconomicsFulfillment:
    session = session or db.session
    product = session.get(EconomicsProduct, order.product_id)
    if product is None:
        raise FulfillmentError(f"Product {order.product_id} not found")

    if product.fulfillment_type == FulfillmentType.RESOURCES:
        details = _apply_resources(order, product, session)
        payload = product.fulfillment_json or {}
        if payload.get("upload_credits"):
            up_details = _apply_upload_entitlement(order, product, session)
            details["upload_credits"] = up_details
        if payload.get("playlist_credits"):
            pl_details = _apply_playlist_entitlement(order, product, session)
            details["playlist_credits"] = pl_details
    elif product.fulfillment_type == FulfillmentType.UPLOAD_ENTITLEMENT:
        details = _apply_upload_entitlement(order, product, session)
    elif product.fulfillment_type == FulfillmentType.PLAYLIST_ENTITLEMENT:
        details = _apply_playlist_entitlement(order, product, session)
    elif product.fulfillment_type == FulfillmentType.STORAGE_ENTITLEMENT:
        details = _apply_storage_entitlement(order, product, session)
    elif product.fulfillment_type == FulfillmentType.BOOST_ENTITLEMENT:
        details = _apply_boost_entitlement(order, product, session)
    else:
        raise FulfillmentError(
            f"Fulfillment type {product.fulfillment_type} is not implemented in V1"
        )

    return EconomicsFulfillment(
        order_id=order.id,
        user_id=order.user_id,
        fulfillment_type=product.fulfillment_type,
        details_json=details,
        status="APPLIED",
    )
