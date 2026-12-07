"""JSON API for the V1 Economics order and payment workflow."""

from __future__ import annotations

import os
import secrets
from functools import wraps
from typing import Any

from flask import Blueprint, current_app, jsonify, request
from flask_login import current_user

from extensions import db

from . import service
from .catalog import list_catalog, seed_catalog
from .models import EconomicsOrder, OrderStatus
from .pricing import quote_product
from .reconciliation import (
    confirm_bank_match,
    import_bank_rows,
    list_unmatched,
    parse_csv,
)

economics_bp = Blueprint("economics", __name__, url_prefix="/api/economics")


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------

def _admin_authorised() -> bool:
    configured_token = os.getenv("ECONOMICS_ADMIN_TOKEN")
    if configured_token:
        supplied = request.headers.get("X-Economics-Admin-Token", "")
        return secrets.compare_digest(supplied, configured_token)
    return bool(
        getattr(current_user, "is_authenticated", False)
        and getattr(current_user, "is_admin", False)
    )


def admin_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not _admin_authorised():
            return jsonify(error="Administrator access required", code="admin_required"), 403
        return view(*args, **kwargs)

    return wrapper


def login_required_json(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not getattr(current_user, "is_authenticated", False):
            return jsonify(error="Authentication required", code="auth_required"), 401
        return view(*args, **kwargs)

    return wrapper


def _error(exc: Exception):
    if isinstance(exc, service.EconomicsError):
        return jsonify(error=exc.message, code=exc.code), exc.status
    current_app.logger.exception("Economics API error: %s", exc)
    return jsonify(error="Internal Economics error", code="internal_error"), 500


def _json_body() -> dict:
    if request.is_json:
        return request.get_json(silent=True) or {}
    return request.form.to_dict() or {}


def _bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _serialise_catalog_item(product, *, user=None, field_boost_snapshot=None) -> dict:
    from .field_boost import is_field_boost_product, product_purchase_gate

    data = product.to_dict()
    if product.is_purchasable:
        data["quote"] = quote_product(product, user=user)
        data["availability"] = "available"
    elif product.is_coming_soon:
        data["availability"] = "coming_soon"
    else:
        data["availability"] = "inactive"
    if is_field_boost_product(product):
        allowed, code, message = product_purchase_gate(product, field_boost_snapshot or {})
        data["field_boost_gate"] = {"allowed": allowed, "code": code, "message": message}
    return data


def _order_for_actor(reference: str) -> EconomicsOrder:
    order = service.get_order_by_reference(reference)
    if not _admin_authorised() and order.user_id != getattr(current_user, "id", None):
        raise service.EconomicsError(
            "Order not found", code="order_not_found", status=404
        )
    return order


# ---------------------------------------------------------------------------
# Customer endpoints
# ---------------------------------------------------------------------------

@economics_bp.get("/catalog")
def catalog():
    try:
        from .field_boost import active_field_boost_snapshot

        service.expire_stale_orders()
        user = current_user if getattr(current_user, "is_authenticated", False) else None
        products = list_catalog(db.session)
        fb_snapshot = active_field_boost_snapshot(getattr(user, "id", None), session=db.session)
        return jsonify(
            items=[
                _serialise_catalog_item(product, user=user, field_boost_snapshot=fb_snapshot)
                for product in products
            ],
            field_boost={
                "active": fb_snapshot["active"],
                "level": fb_snapshot["level"],
                "boost_pct": fb_snapshot["boost_pct"],
                "effective_burn_rate": fb_snapshot["effective_burn_rate"],
                "ends_at": fb_snapshot["ends_at_iso"],
                "remaining_label": fb_snapshot["remaining_label"],
                "next_allowed_sku": fb_snapshot["next_allowed_sku"],
            },
        )
    except Exception as exc:  # noqa: BLE001 - API boundary
        return _error(exc)


@economics_bp.post("/orders")
@login_required_json
def create_order():
    body = _json_body()
    try:
        order = service.create_order(
            current_user,
            body.get("sku") or body.get("product_sku"),
            quantity=body.get("quantity", 1),
            idempotency_key=body.get("idempotency_key"),
            customer_note=body.get("note"),
            track_id=body.get("track_id"),
        )
        return jsonify(order=order.to_dict()), 201
    except Exception as exc:  # noqa: BLE001 - API boundary
        return _error(exc)


@economics_bp.post("/orders/pay-resource")
@login_required_json
def pay_order_resource():
    body = _json_body()
    try:
        sku = body.get("sku") or body.get("product_sku")
        resource_type = body.get("resource") or body.get("resource_type") or body.get("currency")
        quantity = body.get("quantity", 1)
        result = service.pay_order_with_resource(
            current_user,
            sku,
            resource_type,
            quantity=quantity,
            track_id=body.get("track_id"),
        )
        return jsonify(result), 200
    except Exception as exc:  # noqa: BLE001 - API boundary
        return _error(exc)


@economics_bp.get("/orders")
@login_required_json
def my_orders():
    try:
        service.expire_stale_orders()
        limit = min(100, max(1, int(request.args.get("limit", 25))))
        orders = (
            db.session.query(EconomicsOrder)
            .filter_by(user_id=current_user.id)
            .order_by(EconomicsOrder.id.desc())
            .limit(limit)
            .all()
        )
        return jsonify(items=[order.to_dict() for order in orders])
    except Exception as exc:  # noqa: BLE001 - API boundary
        return _error(exc)


@economics_bp.get("/orders/<reference>")
@login_required_json
def get_order(reference: str):
    try:
        order = _order_for_actor(reference)
        service.expire_if_needed(order)
        return jsonify(order=order.to_dict())
    except Exception as exc:  # noqa: BLE001 - API boundary
        return _error(exc)


# ---------------------------------------------------------------------------
# Admin: payment workflow
# ---------------------------------------------------------------------------

@economics_bp.get("/admin/orders")
@admin_required
def admin_orders():
    try:
        service.expire_stale_orders()
        limit = min(200, max(1, int(request.args.get("limit", 50))))
        query = db.session.query(EconomicsOrder)
        status = request.args.get("status")
        if status:
            query = query.filter(EconomicsOrder.status == status)
        orders = query.order_by(EconomicsOrder.id.desc()).limit(limit).all()
        return jsonify(items=[order.to_dict() for order in orders])
    except Exception as exc:  # noqa: BLE001 - API boundary
        return _error(exc)


@economics_bp.post("/admin/orders/<reference>/payment-link")
@admin_required
def attach_payment_link(reference: str):
    body = _json_body()
    try:
        order = service.get_order_by_reference(reference)
        attempt = service.attach_payment_link(
            order,
            checkout_url=body.get("checkout_url") or body.get("url"),
            external_id=body.get("external_id"),
            method=body.get("method") or "card_link",
            provider_name=body.get("provider") or "revolut_pro_manual",
        )
        return jsonify(order=order.to_dict(), payment_attempt=attempt.to_dict()), 201
    except Exception as exc:  # noqa: BLE001 - API boundary
        return _error(exc)


@economics_bp.post("/admin/orders/<reference>/confirm-payment")
@admin_required
def confirm_payment(reference: str):
    body = _json_body()
    try:
        order = service.get_order_by_reference(reference)
        order = service.confirm_payment(
            order,
            provider_name=body.get("provider") or "revolut_pro_manual",
            amount_minor=body.get("amount_minor"),
            currency=body.get("currency") or order.currency,
            external_id=body.get("external_id"),
            provider_event_id=body.get("provider_event_id"),
            payload=body.get("payload") or body,
            auto_fulfill=_bool(body.get("auto_fulfill"), True),
        )
        if body.get("note"):
            order.admin_note = body["note"]
            db.session.commit()
        return jsonify(order=order.to_dict())
    except Exception as exc:  # noqa: BLE001 - API boundary
        return _error(exc)


@economics_bp.post("/admin/orders/<reference>/fulfill")
@admin_required
def fulfill_order(reference: str):
    try:
        order = service.get_order_by_reference(reference)
        order = service.fulfill_order(order)
        return jsonify(order=order.to_dict())
    except Exception as exc:  # noqa: BLE001 - API boundary
        return _error(exc)


@economics_bp.post("/admin/orders/<reference>/cancel")
@admin_required
def cancel_order(reference: str):
    body = _json_body()
    try:
        order = service.get_order_by_reference(reference)
        order = service.cancel_order(order, note=body.get("note"))
        return jsonify(order=order.to_dict())
    except Exception as exc:  # noqa: BLE001 - API boundary
        return _error(exc)


# ---------------------------------------------------------------------------
# Admin: SEPA reconciliation
# ---------------------------------------------------------------------------

@economics_bp.post("/admin/bank/import")
@admin_required
def bank_import():
    try:
        rows: list[dict]
        uploaded = request.files.get("file")
        if uploaded is not None:
            rows = parse_csv(uploaded.read())
        elif request.is_json:
            body = request.get_json(silent=True) or {}
            if isinstance(body.get("rows"), list):
                rows = body["rows"]
            elif body.get("csv"):
                rows = parse_csv(body["csv"])
            else:
                return jsonify(error="Provide a CSV file or JSON rows", code="invalid_input"), 400
        elif request.form.get("csv"):
            rows = parse_csv(request.form["csv"])
        else:
            return jsonify(error="Provide a CSV file or JSON rows", code="invalid_input"), 400

        reviewer_id = getattr(current_user, "id", None)
        summary = import_bank_rows(rows, reviewer_id=reviewer_id)
        return jsonify(summary=summary)
    except Exception as exc:  # noqa: BLE001 - API boundary
        return _error(exc)


@economics_bp.get("/admin/bank/unmatched")
@admin_required
def bank_unmatched():
    try:
        limit = min(200, max(1, int(request.args.get("limit", 100))))
        matches = list_unmatched(limit=limit)
        return jsonify(items=[match.to_dict() for match in matches])
    except Exception as exc:  # noqa: BLE001 - API boundary
        return _error(exc)


@economics_bp.post("/admin/bank/<int:match_id>/confirm")
@admin_required
def bank_confirm(match_id: int):
    body = _json_body()
    try:
        reviewer_id = getattr(current_user, "id", None)
        result = confirm_bank_match(
            match_id,
            reviewer_id=reviewer_id,
            auto_fulfill=_bool(body.get("auto_fulfill"), True),
        )
        return jsonify(result)
    except Exception as exc:  # noqa: BLE001 - API boundary
        return _error(exc)


# ---------------------------------------------------------------------------
# Admin: catalog maintenance
# ---------------------------------------------------------------------------

@economics_bp.post("/admin/catalog/seed")
@admin_required
def catalog_seed():
    body = _json_body()
    try:
        summary = seed_catalog(
            db.session, update_existing=_bool(body.get("update_existing"), False)
        )
        return jsonify(summary=summary)
    except Exception as exc:  # noqa: BLE001 - API boundary
        return _error(exc)


# ---------------------------------------------------------------------------
# Analytics & Intelligence
# ---------------------------------------------------------------------------

@economics_bp.get("/analytics/summary")
@economics_bp.get("/my/summary")
@economics_bp.get("/me/summary")
def analytics_summary():
    user_id_param = request.args.get("user_id")
    timeframe = request.args.get("range", "95d")
    force_refresh = _bool(request.args.get("refresh"), False)

    target_user_id: int
    if user_id_param is not None and _admin_authorised():
        try:
            target_user_id = int(user_id_param)
        except ValueError:
            return jsonify(error="Invalid user_id", code="invalid_input"), 400
    elif getattr(current_user, "is_authenticated", False):
        target_user_id = int(current_user.id)
    else:
        return jsonify(error="Authentication required", code="auth_required"), 401

    try:
        from .analytics import get_user_economics_summary

        summary = get_user_economics_summary(
            target_user_id, timeframe=timeframe, force_refresh=force_refresh
        )
        return jsonify(summary=summary)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)


@economics_bp.get("/my/ledger")
@economics_bp.get("/me/ledger")
def personal_ledger():
    if not getattr(current_user, "is_authenticated", False):
        return jsonify(error="Authentication required", code="auth_required"), 401

    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    resource = request.args.get("resource")

    try:
        from .analytics import get_user_economics_ledger

        ledger = get_user_economics_ledger(
            int(current_user.id),
            page=page,
            per_page=per_page,
            resource=resource,
        )
        return jsonify(ledger=ledger)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)


@economics_bp.get("/admin/analytics/platform")
def admin_platform_analytics():
    if not _admin_authorised():
        return jsonify(error="Administrator access required", code="admin_required"), 403

    timeframe = request.args.get("range", "30d")
    force_refresh = _bool(request.args.get("refresh"), False)
    try:
        from .analytics import get_platform_economics_summary

        summary = get_platform_economics_summary(
            timeframe=timeframe, force_refresh=force_refresh
        )
        return jsonify(summary=summary)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)


@economics_bp.post("/admin/simulate")
def admin_simulate_scenario():
    if not _admin_authorised():
        return jsonify(error="Administrator access required", code="admin_required"), 403

    body = _json_body()
    multipliers = body.get("multipliers") or body
    horizon_days = body.get("horizon_days", 60)

    try:
        from .analytics import simulate_economic_scenario

        result = simulate_economic_scenario(
            multipliers=multipliers, horizon_days=horizon_days
        )
        return jsonify(simulation=result)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)


@economics_bp.get("/subscriptions/plans")
def subscription_plans():
    from .subscriptions import list_plans

    return jsonify(plans=list_plans())


@economics_bp.get("/subscriptions/me")
@login_required_json
def my_subscription_entitlements():
    from extensions import db
    from .subscriptions import entitlement_snapshot

    snapshot = entitlement_snapshot(db.session, int(current_user.id))
    try:
        from routes.auth import tv_auth_routes as _tv_auth

        pilot_fn = getattr(_tv_auth, "_pilot_features_enabled", None)
        eligible_fn = getattr(_tv_auth, "_user_eligible", None)
        pilot_feats = getattr(_tv_auth, "_PILOT_ALLOWLIST_FEATURES", ())
        if callable(pilot_fn) and callable(eligible_fn) and pilot_fn() and eligible_fn(current_user):
            features = dict(snapshot.get("features") or {})
            for feat in pilot_feats:
                features[feat] = True
            snapshot["features"] = features
            snapshot["pilot_features_enabled"] = True
    except Exception:
        pass
    return jsonify(entitlements=snapshot)


@economics_bp.get("/subscriptions/preview")
def subscription_shop_preview():
    from flask import render_template
    from extensions import db
    from .subscriptions import build_subscription_preview_context

    payload = build_subscription_preview_context(db.session, current_user)
    if request.args.get("format") == "json":
        return jsonify(payload)
    return render_template("partials/subscription_preview.html", subscription_preview=payload, **payload)
