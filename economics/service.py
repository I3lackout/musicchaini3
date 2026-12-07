"""Economics order lifecycle.

The service is provider-agnostic and enforces:

* immutable, locked EUR quotes per order;
* amount/currency verification before a payment is accepted;
* exactly-once fulfillment at the database level;
* idempotent retries for duplicate confirmations.
"""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from extensions import db

from .models import (
    EconomicsFulfillment,
    EconomicsLedgerEntry,
    EconomicsOrder,
    EconomicsProduct,
    FulfillmentType,
    OrderStatus,
    PaymentAttempt,
    PaymentAttemptStatus,
    PaymentEvent,
    PaymentMethod,
)
from .fulfillment import apply_fulfillment
from .pricing import quote_product
from .providers import get_provider


class EconomicsError(Exception):
    """Domain error with an HTTP-friendly code and status."""

    def __init__(self, message: str, *, code: str = "economics_error", status: int = 400):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status


ORDER_TTL_MINUTES = 15
MAX_QUANTITY = 100

IMPLEMENTED_FULFILLMENT_TYPES = {
    FulfillmentType.RESOURCES,
    FulfillmentType.UPLOAD_ENTITLEMENT,
    FulfillmentType.STORAGE_ENTITLEMENT,
    FulfillmentType.BOOST_ENTITLEMENT,
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _new_reference(now: datetime | None = None) -> str:
    now = now or _utcnow()
    return f"I3-ORD-{now.strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"


def _payload_hash(payload: Any) -> str | None:
    if payload is None:
        return None
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def get_product(sku: str, session=None) -> EconomicsProduct:
    session = session or db.session
    product = session.query(EconomicsProduct).filter_by(sku=sku).first()
    if product is None:
        raise EconomicsError(f"Unknown product: {sku}", code="product_not_found", status=404)
    return product


def get_order_by_reference(reference: str, session=None) -> EconomicsOrder:
    session = session or db.session
    order = session.query(EconomicsOrder).filter_by(reference=reference).first()
    if order is None:
        raise EconomicsError("Order not found", code="order_not_found", status=404)
    return order


def _mark_expired(order: EconomicsOrder) -> None:
    if order.status in OrderStatus.OPEN:
        order.status = OrderStatus.EXPIRED
        order.cancelled_at = _utcnow()


def expire_if_needed(order: EconomicsOrder, *, now: datetime | None = None) -> bool:
    now = now or _utcnow()
    if order.is_expired(now):
        _mark_expired(order)
        db.session.commit()
        return True
    return False


def expire_stale_orders(*, session=None, now: datetime | None = None) -> int:
    session = session or db.session
    now = now or _utcnow()
    open_orders = (
        session.query(EconomicsOrder)
        .filter(EconomicsOrder.status.in_(list(OrderStatus.OPEN)))
        .filter(EconomicsOrder.expires_at.isnot(None))
        .all()
    )
    expired = 0
    for order in open_orders:
        expires = _as_utc(order.expires_at)
        if expires is not None and now >= expires:
            _mark_expired(order)
            expired += 1
    if expired:
        session.commit()
    return expired


def create_order(
    user: Any,
    sku: str,
    *,
    quantity: int = 1,
    idempotency_key: str | None = None,
    customer_note: str | None = None,
    track_id: int | None = None,
    session=None,
    now: datetime | None = None,
) -> EconomicsOrder:
    session = session or db.session
    now = now or _utcnow()

    try:
        quantity = int(quantity)
    except (TypeError, ValueError):
        raise EconomicsError("quantity must be an integer", code="invalid_quantity")
    if quantity < 1 or quantity > MAX_QUANTITY:
        raise EconomicsError(
            f"quantity must be between 1 and {MAX_QUANTITY}",
            code="invalid_quantity",
        )

    if idempotency_key:
        existing = (
            session.query(EconomicsOrder)
            .filter_by(user_id=user.id, idempotency_key=idempotency_key)
            .first()
        )
        if existing is not None:
            return existing

    from .catalog import sync_resource_prices

    sync_resource_prices(session)
    product = get_product(sku, session=session)
    if product.is_coming_soon:
        raise EconomicsError(
            f"{product.name} is not available yet",
            code="product_coming_soon",
            status=409,
        )
    if not product.is_active:
        raise EconomicsError(
            f"{product.name} is not available",
            code="product_inactive",
            status=409,
        )
    if product.fulfillment_type not in IMPLEMENTED_FULFILLMENT_TYPES:
        raise EconomicsError(
            f"{product.name} is not purchasable in V1",
            code="product_not_fulfillable",
            status=409,
        )

    from .field_boost import validate_field_boost_purchase
    from .spotlight import require_spotlight_track

    require_spotlight_track(product, user, track_id, session)
    validate_field_boost_purchase(product, user, session, now=now, quantity=quantity)

    quote = quote_product(product, user=user, quantity=quantity)
    if quote["amount_minor"] <= 0:
        raise EconomicsError(
            "Product has no valid price",
            code="invalid_price",
            status=409,
        )

    order = EconomicsOrder(
        reference=_new_reference(now),
        user_id=user.id,
        product_id=product.id,
        quantity=quantity,
        currency=quote["currency"],
        unit_price_minor=quote["unit_base_price_minor"],
        base_amount_minor=quote["base_amount_minor"],
        amount_minor=quote["amount_minor"],
        pricing_snapshot={**quote, **({"track_id": int(track_id)} if track_id not in (None, "", 0, "0") else {})},
        status=OrderStatus.PENDING_PAYMENT,
        idempotency_key=idempotency_key,
        customer_note=customer_note,
        expires_at=now + timedelta(minutes=ORDER_TTL_MINUTES),
    )
    session.add(order)
    session.commit()
    return order


def attach_payment_link(
    order: EconomicsOrder,
    *,
    checkout_url: str,
    external_id: str | None = None,
    method: str = PaymentMethod.CARD_LINK,
    provider_name: str = "revolut_pro_manual",
    session=None,
) -> PaymentAttempt:
    session = session or db.session
    if order.status not in OrderStatus.OPEN:
        raise EconomicsError(
            f"Order is {order.status} and cannot accept a payment link",
            code="order_not_open",
            status=409,
        )
    if expire_if_needed(order):
        raise EconomicsError("Order has expired", code="order_expired", status=409)

    try:
        provider = get_provider(provider_name)
    except ValueError as exc:
        raise EconomicsError(str(exc), code="unknown_provider", status=400) from exc

    return provider.create_payment_request(
        order,
        checkout_url=checkout_url,
        external_id=external_id,
        method=method,
        session=session,
    )


def _find_attempt(
    order: EconomicsOrder,
    *,
    provider_name: str,
    external_id: str | None,
    session,
) -> PaymentAttempt | None:
    query = session.query(PaymentAttempt).filter_by(
        order_id=order.id, provider=provider_name
    )
    if external_id:
        attempt = query.filter_by(external_id=external_id).first()
        if attempt is not None:
            return attempt
    return query.order_by(PaymentAttempt.id.desc()).first()


def confirm_payment(
    order: EconomicsOrder,
    *,
    provider_name: str = "revolut_pro_manual",
    amount_minor: int,
    currency: str,
    external_id: str | None = None,
    provider_event_id: str | None = None,
    payload: Any = None,
    auto_fulfill: bool = True,
    session=None,
) -> EconomicsOrder:
    session = session or db.session

    # Lock the order row when the database supports it.
    order = (
        session.query(EconomicsOrder)
        .filter_by(id=order.id)
        .with_for_update()
        .first()
    )
    if order is None:
        raise EconomicsError("Order not found", code="order_not_found", status=404)

    if expire_if_needed(order):
        raise EconomicsError("Order has expired", code="order_expired", status=409)

    try:
        amount_minor = int(amount_minor)
    except (TypeError, ValueError):
        raise EconomicsError("amount_minor must be an integer", code="invalid_amount")

    if amount_minor != order.amount_minor:
        raise EconomicsError(
            "Payment amount does not match the locked order amount",
            code="amount_mismatch",
            status=409,
        )
    if str(currency).upper() != order.currency.upper():
        raise EconomicsError(
            "Payment currency does not match the order currency",
            code="currency_mismatch",
            status=409,
        )

    # Duplicate provider event: treat as idempotent success.
    if provider_event_id:
        existing_event = (
            session.query(PaymentEvent)
            .filter_by(provider_event_id=provider_event_id)
            .first()
        )
        if existing_event is not None:
            return order

    if order.status == OrderStatus.FULFILLED:
        return order
    if order.status == OrderStatus.PAID:
        if auto_fulfill:
            return fulfill_order(order, session=session)
        return order
    if order.status in {OrderStatus.EXPIRED, OrderStatus.CANCELLED, OrderStatus.REFUNDED}:
        raise EconomicsError(
            f"Order is {order.status} and cannot be paid",
            code="order_not_payable",
            status=409,
        )
    if order.status not in OrderStatus.OPEN:
        raise EconomicsError(
            f"Order is {order.status} and cannot be paid",
            code="order_not_payable",
            status=409,
        )

    attempt = _find_attempt(
        order,
        provider_name=provider_name,
        external_id=external_id,
        session=session,
    )

    event = PaymentEvent(
        order_id=order.id,
        payment_attempt_id=attempt.id if attempt else None,
        provider=provider_name,
        provider_event_id=provider_event_id,
        event_type="payment_confirmed",
        amount_minor=amount_minor,
        currency=order.currency,
        payload_hash=_payload_hash(payload),
        payload=payload,
        received_at=_utcnow(),
    )
    session.add(event)

    if attempt is not None:
        attempt.status = PaymentAttemptStatus.SUCCEEDED

    order.status = OrderStatus.PAID
    order.paid_at = _utcnow()
    session.commit()

    if auto_fulfill:
        return fulfill_order(order, session=session)
    return order


def fulfill_order(order: EconomicsOrder, *, session=None) -> EconomicsOrder:
    """Apply the product exactly once and mark the order fulfilled."""
    session = session or db.session

    from .fulfillment import apply_fulfillment

    order = (
        session.query(EconomicsOrder)
        .filter_by(id=order.id)
        .with_for_update()
        .first()
    )
    if order is None:
        raise EconomicsError("Order not found", code="order_not_found", status=404)

    existing = (
        session.query(EconomicsFulfillment).filter_by(order_id=order.id).first()
    )
    if existing is not None:
        if order.status != OrderStatus.FULFILLED:
            order.status = OrderStatus.FULFILLED
            order.fulfilled_at = order.fulfilled_at or _utcnow()
            session.commit()
        return order

    if order.status != OrderStatus.PAID:
        raise EconomicsError(
            f"Order must be PAID before fulfillment (is {order.status})",
            code="order_not_paid",
            status=409,
        )

    from .chain_settlement import (
        record_eco_shop_pentablock,
        settle_money_payment_into_musicchain,
    )

    fulfillment = apply_fulfillment(order, session=session)
    product = session.get(EconomicsProduct, order.product_id)
    snapshot = order.pricing_snapshot or {}
    details = dict(fulfillment.details_json or {})
    if not str(snapshot.get("payment_method", "")).startswith("internal_") and product is not None:
        treasury_settlement = settle_money_payment_into_musicchain(session, order=order)
        pentablock = record_eco_shop_pentablock(
            session,
            order=order,
            product=product,
            payment_mode="money",
            treasury_settlement=treasury_settlement,
        )
        details["treasury"] = treasury_settlement
        if pentablock is not None:
            details["pentablock"] = pentablock
        fulfillment.details_json = details
    session.add(fulfillment)
    order.status = OrderStatus.FULFILLED
    order.fulfilled_at = _utcnow()

    try:
        session.commit()
    except Exception:
        session.rollback()
        # A concurrent worker may have fulfilled it first. Re-read and treat
        # the unique constraint on order_id as success.
        existing = (
            session.query(EconomicsFulfillment).filter_by(order_id=order.id).first()
        )
        if existing is not None:
            order = session.query(EconomicsOrder).filter_by(id=order.id).first()
            return order
        raise

    return order


def cancel_order(order: EconomicsOrder, *, session=None, note: str | None = None) -> EconomicsOrder:
    session = session or db.session
    if order.status not in OrderStatus.OPEN:
        raise EconomicsError(
            f"Order is {order.status} and cannot be cancelled",
            code="order_not_cancellable",
            status=409,
        )
    order.status = OrderStatus.CANCELLED
    order.cancelled_at = _utcnow()
    if note:
        order.admin_note = note
    session.commit()
    return order


def pay_order_with_resource(
    user: Any,
    sku: str,
    resource_type: str,
    *,
    quantity: int = 1,
    track_id: int | None = None,
    session=None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Execute instant checkout using internal user resources (McCC / FUEL / GAS).

    Deducts resource from user, credits platform MusicChain treasury,
    creates a fulfilled order, logs an audit entry, and applies fulfillment.
    """
    session = session or db.session
    now = now or _utcnow()
    res_key = str(resource_type or "").strip().lower()

    if res_key not in ("mccc", "fuel", "gas"):
        raise EconomicsError(
            "Payment resource must be mccc, fuel, or gas",
            code="invalid_resource",
            status=400,
        )

    try:
        quantity = int(quantity)
    except (TypeError, ValueError):
        raise EconomicsError("Quantity must be an integer", code="invalid_quantity", status=400)
    if quantity < 1 or quantity > MAX_QUANTITY:
        raise EconomicsError(
            f"Quantity must be between 1 and {MAX_QUANTITY}",
            code="invalid_quantity",
            status=400,
        )

    from .catalog import sync_resource_prices

    sync_resource_prices(session)
    product = get_product(sku, session=session)
    if product.is_coming_soon:
        raise EconomicsError(f"{product.name} is not available yet", code="product_coming_soon", status=409)
    if not product.is_active:
        raise EconomicsError(f"{product.name} is not available", code="product_inactive", status=409)

    metadata = product.metadata_json or {}
    res_prices = metadata.get("resource_prices") or {}
    unit_cost = res_prices.get(res_key)
    if unit_cost is None:
        raise EconomicsError(
            f"{product.name} cannot be purchased with {res_key.upper()}",
            code="resource_payment_not_supported",
            status=400,
        )

    total_cost = round(float(unit_cost) * quantity, 4)

    from blockchain_models import User as _UserModel

    locked_user = (
        session.query(_UserModel)
        .filter(_UserModel.id == int(user.id))
        .with_for_update()
        .first()
    )
    if locked_user is not None:
        user = locked_user

    from .field_boost import validate_field_boost_purchase
    from .spotlight import require_spotlight_track

    require_spotlight_track(product, user, track_id, session)
    validate_field_boost_purchase(product, user, session, now=now, quantity=quantity)

    # Check user balance
    balance_attr = f"{res_key}_balance"
    user_balance = float(getattr(user, balance_attr, 0.0) or 0.0)
    cost_fmt = f"{total_cost:.4f}" if res_key == "mccc" else f"{total_cost:.2f}"
    bal_fmt = f"{user_balance:.4f}" if res_key == "mccc" else f"{user_balance:.2f}"
    if user_balance < total_cost:
        raise EconomicsError(
            f"Insufficient {res_key.upper()} balance. Required: {cost_fmt}, Available: {bal_fmt}",
            code="insufficient_resource_balance",
            status=400,
        )

    from .chain_settlement import (
        record_eco_shop_pentablock,
        settle_resource_payment_into_musicchain,
    )

    # Deduct from user (preserve up to 10 decimal places; avoid 4-decimal balance truncation)
    new_user_balance = round(user_balance - total_cost, 10)
    setattr(user, balance_attr, new_user_balance)

    # Split resource payment (Option A): 33% off-chain burn + I3SubBlock pipeline,
    # 67% directly into MusicChainOnchainTreasury.
    burn_split = settle_resource_payment_into_musicchain(
        session,
        resource_key=res_key,
        total_cost=total_cost,
        sku=product.sku,
        user_id=user.id,
        now=now,
    )

    # Create Order
    order = EconomicsOrder(
        reference=_new_reference(now),
        user_id=user.id,
        product_id=product.id,
        quantity=quantity,
        currency=res_key.upper(),
        unit_price_minor=int(round(float(unit_cost) * 100)),
        base_amount_minor=int(round(total_cost * 100)),
        amount_minor=int(round(total_cost * 100)),
        pricing_snapshot={
            "payment_method": f"internal_{res_key}",
            "unit_cost": unit_cost,
            "total_cost": total_cost,
            "resource": res_key,
            "currency": res_key.upper(),
            "burn_split": burn_split,
            **({"track_id": int(track_id)} if track_id not in (None, "", 0, "0") else {}),
        },
        status=OrderStatus.PAID,
        paid_at=now,
    )
    session.add(order)
    session.flush()

    # Record User Ledger Entry (spend + 33% burn / 67% treasury audit)
    session.add(
        EconomicsLedgerEntry(
            user_id=user.id,
            order_id=order.id,
            resource=res_key,
            delta=-total_cost,
            balance_before=user_balance,
            balance_after=new_user_balance,
            note=(
                f"Purchased {product.name} with {cost_fmt} {res_key.upper()} "
                f"(33% off-chain burn/pipeline: {burn_split['burned_amount']}, "
                f"67% on-chain treasury: {burn_split['onchain_treasury_amount']})"
            ),
        )
    )

    # Apply Fulfillment + record legacy shop pentablock
    fulfillment = apply_fulfillment(order, session=session)
    pentablock = record_eco_shop_pentablock(
        session,
        order=order,
        product=product,
        payment_mode=f"resource_{res_key}",
        burn_split=burn_split,
        now=now,
    )
    details = dict(fulfillment.details_json or {})
    details["burn_split"] = burn_split
    if pentablock is not None:
        details["pentablock"] = pentablock
    fulfillment.details_json = details
    session.add(fulfillment)
    order.status = OrderStatus.FULFILLED
    order.fulfilled_at = now
    session.commit()

    return {
        "success": True,
        "order": order.to_dict(),
        "fulfillment": fulfillment.to_dict(),
        "burn_split": burn_split,
        "pentablock": pentablock,
        "spent": {
            "resource": res_key,
            "amount": total_cost,
            "balance_before": user_balance,
            "balance_after": new_user_balance,
        },
        "message": (
            f"Successfully purchased {product.name} for {cost_fmt} {res_key.upper()} "
            f"(33% burned into MusicChain)!"
        ),
    }
