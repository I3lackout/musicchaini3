"""Economics / payment domain models.

These models are additive: they do not replace the existing MusicChain
resource balances on ``User`` and they do not create a parallel wallet.
They record the purchase agreement, the payment evidence and the
exactly-once fulfillment of Economics orders.

All monetary amounts are stored as integer minor units (EUR cents).
Never store money as a float here.
"""

from __future__ import annotations

from datetime import datetime, timezone

from extensions import db


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# Order status constants
# ---------------------------------------------------------------------------

class OrderStatus:
    PENDING_PAYMENT = "PENDING_PAYMENT"
    PROCESSING = "PROCESSING"
    PAID = "PAID"
    FULFILLED = "FULFILLED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"
    REFUND_PENDING = "REFUND_PENDING"
    REFUNDED = "REFUNDED"

    OPEN = {PENDING_PAYMENT, PROCESSING}
    PAID_STATES = {PAID, FULFILLED, REFUND_PENDING, REFUNDED}
    TERMINAL = {FULFILLED, EXPIRED, CANCELLED, REFUNDED}


class PaymentAttemptStatus:
    CREATED = "CREATED"
    PENDING = "PENDING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    ABANDONED = "ABANDONED"


class PaymentMethod:
    CARD_LINK = "card_link"
    BANK_TRANSFER = "bank_transfer"
    MCCC = "mccc"
    FUEL = "fuel"
    GAS = "gas"
    INTERNAL_RESOURCE = "internal_resource"


class ProductType:
    RESOURCE_PACK = "resource_pack"
    BUNDLE = "bundle"
    UPLOAD_PASS = "upload_pass"
    PLAYLIST_PASS = "playlist_pass"
    SERVICE = "service"
    MEMBERSHIP = "membership"
    STORAGE = "storage"
    BOOST = "boost"
    ACCOUNT = "account"
    EXCHANGE = "exchange"


class FulfillmentType:
    RESOURCES = "resources"
    UPLOAD_ENTITLEMENT = "upload_entitlement"
    PLAYLIST_ENTITLEMENT = "playlist_entitlement"
    STORAGE_ENTITLEMENT = "storage_entitlement"
    BOOST_ENTITLEMENT = "boost_entitlement"
    MANUAL = "manual"
    NONE = "none"


class EntitlementStatus:
    ACTIVE = "active"
    CONSUMED = "consumed"
    REVOKED = "revoked"


# ---------------------------------------------------------------------------
# Catalog
# ---------------------------------------------------------------------------

class EconomicsProduct(db.Model):
    __tablename__ = "economics_product"
    __table_args__ = {"extend_existing": True}

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    sku = db.Column(db.String(64), unique=True, nullable=False, index=True)
    name = db.Column(db.String(160), nullable=False)
    short_description = db.Column(db.String(255))
    description = db.Column(db.Text)

    product_type = db.Column(db.String(40), nullable=False, default=ProductType.RESOURCE_PACK)
    fulfillment_type = db.Column(db.String(40), nullable=False, default=FulfillmentType.NONE)

    base_price_minor = db.Column(db.Integer, nullable=False, default=0)
    currency = db.Column(db.String(16), nullable=False, default="EUR")

    # e.g. {"resources": {"mccc": 1, "fuel": 3, "gas": 12}}
    # or   {"upload_credits": 1}
    fulfillment_json = db.Column(db.JSON, nullable=True)
    metadata_json = db.Column(db.JSON, nullable=True)

    is_active = db.Column(db.Boolean, nullable=False, default=False, index=True)
    is_coming_soon = db.Column(db.Boolean, nullable=False, default=False, index=True)
    sort_order = db.Column(db.Integer, nullable=False, default=100)

    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    def __repr__(self) -> str:  # pragma: no cover - debug helper
        return f"<EconomicsProduct {self.sku} {self.base_price_minor}{self.currency}>"

    @property
    def is_purchasable(self) -> bool:
        return bool(self.is_active) and not bool(self.is_coming_soon)

    def to_dict(self) -> dict:
        return {
            "sku": self.sku,
            "name": self.name,
            "short_description": self.short_description,
            "description": self.description,
            "product_type": self.product_type,
            "fulfillment_type": self.fulfillment_type,
            "base_price_minor": self.base_price_minor,
            "base_price": f"{self.base_price_minor / 100:.2f}",
            "currency": self.currency,
            "is_active": bool(self.is_active),
            "is_coming_soon": bool(self.is_coming_soon),
            "is_purchasable": self.is_purchasable,
            "sort_order": self.sort_order,
            "metadata": self.metadata_json or {},
        }


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------

class EconomicsOrder(db.Model):
    __tablename__ = "economics_order"
    __table_args__ = (
        db.UniqueConstraint("user_id", "idempotency_key", name="uq_economics_order_user_idem"),
        db.Index("ix_economics_order_status", "status"),
        db.Index("ix_economics_order_user", "user_id"),
        {"extend_existing": True},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    reference = db.Column(db.String(40), unique=True, nullable=False, index=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("economics_product.id"), nullable=False)

    quantity = db.Column(db.Integer, nullable=False, default=1)
    currency = db.Column(db.String(16), nullable=False, default="EUR")

    # Locked quote. amount_minor is the final amount the customer must pay.
    unit_price_minor = db.Column(db.Integer, nullable=False, default=0)
    base_amount_minor = db.Column(db.Integer, nullable=False, default=0)
    amount_minor = db.Column(db.Integer, nullable=False, default=0)
    pricing_snapshot = db.Column(db.JSON, nullable=True)

    status = db.Column(db.String(24), nullable=False, default=OrderStatus.PENDING_PAYMENT)
    idempotency_key = db.Column(db.String(64), nullable=True)
    customer_note = db.Column(db.Text)
    admin_note = db.Column(db.Text)

    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)
    expires_at = db.Column(db.DateTime, nullable=True)
    paid_at = db.Column(db.DateTime, nullable=True)
    fulfilled_at = db.Column(db.DateTime, nullable=True)
    cancelled_at = db.Column(db.DateTime, nullable=True)

    product = db.relationship("EconomicsProduct", lazy="joined")

    def __repr__(self) -> str:  # pragma: no cover - debug helper
        return f"<EconomicsOrder {self.reference} {self.status} {self.amount_minor}{self.currency}>"

    @property
    def amount(self) -> str:
        return f"{self.amount_minor / 100:.2f}"

    def is_expired(self, now: datetime | None = None) -> bool:
        if not self.expires_at or self.status not in OrderStatus.OPEN:
            return False
        now = now or utcnow()
        expires = self.expires_at
        # SQLite returns naive datetimes; normalise for comparison.
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        return now >= expires

    def to_dict(self, include_product: bool = True) -> dict:
        data = {
            "reference": self.reference,
            "status": self.status,
            "quantity": self.quantity,
            "currency": self.currency,
            "unit_price_minor": self.unit_price_minor,
            "base_amount_minor": self.base_amount_minor,
            "amount_minor": self.amount_minor,
            "amount": self.amount,
            "pricing_snapshot": self.pricing_snapshot or {},
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "paid_at": self.paid_at.isoformat() if self.paid_at else None,
            "fulfilled_at": self.fulfilled_at.isoformat() if self.fulfilled_at else None,
        }
        if include_product and self.product is not None:
            data["product"] = self.product.to_dict()
        return data


# ---------------------------------------------------------------------------
# Payment attempts / events
# ---------------------------------------------------------------------------

class PaymentAttempt(db.Model):
    __tablename__ = "economics_payment_attempt"
    __table_args__ = (
        db.UniqueConstraint("provider", "external_id", name="uq_economics_payment_provider_external"),
        db.Index("ix_economics_payment_attempt_order", "order_id"),
        {"extend_existing": True},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    order_id = db.Column(db.Integer, db.ForeignKey("economics_order.id"), nullable=False)
    provider = db.Column(db.String(40), nullable=False, default="revolut_pro_manual")
    method = db.Column(db.String(32), nullable=False, default=PaymentMethod.CARD_LINK)
    external_id = db.Column(db.String(128), nullable=True)
    checkout_url = db.Column(db.Text, nullable=True)
    amount_minor = db.Column(db.Integer, nullable=False, default=0)
    currency = db.Column(db.String(3), nullable=False, default="EUR")
    status = db.Column(db.String(24), nullable=False, default=PaymentAttemptStatus.CREATED)

    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    order = db.relationship("EconomicsOrder", lazy="joined")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "order_reference": self.order.reference if self.order else None,
            "provider": self.provider,
            "method": self.method,
            "external_id": self.external_id,
            "checkout_url": self.checkout_url,
            "amount_minor": self.amount_minor,
            "currency": self.currency,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class PaymentEvent(db.Model):
    __tablename__ = "economics_payment_event"
    __table_args__ = (
        db.Index("ix_economics_payment_event_order", "order_id"),
        {"extend_existing": True},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    order_id = db.Column(db.Integer, db.ForeignKey("economics_order.id"), nullable=False)
    payment_attempt_id = db.Column(
        db.Integer, db.ForeignKey("economics_payment_attempt.id"), nullable=True
    )
    provider = db.Column(db.String(40), nullable=False, default="revolut_pro_manual")
    provider_event_id = db.Column(db.String(128), unique=True, nullable=True)
    event_type = db.Column(db.String(40), nullable=False, default="payment_confirmed")
    amount_minor = db.Column(db.Integer, nullable=True)
    currency = db.Column(db.String(3), nullable=True)
    payload_hash = db.Column(db.String(64), nullable=True)
    payload = db.Column(db.JSON, nullable=True)
    received_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "order_id": self.order_id,
            "provider": self.provider,
            "provider_event_id": self.provider_event_id,
            "event_type": self.event_type,
            "amount_minor": self.amount_minor,
            "currency": self.currency,
            "received_at": self.received_at.isoformat() if self.received_at else None,
        }


# ---------------------------------------------------------------------------
# SEPA reconciliation
# ---------------------------------------------------------------------------

class BankTransferMatch(db.Model):
    __tablename__ = "economics_bank_transfer_match"
    __table_args__ = (
        db.Index("ix_economics_bank_match_status", "status"),
        {"extend_existing": True},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    order_id = db.Column(db.Integer, db.ForeignKey("economics_order.id"), nullable=True)
    statement_reference = db.Column(db.String(128), nullable=True)
    row_hash = db.Column(db.String(64), unique=True, nullable=False)
    amount_minor = db.Column(db.Integer, nullable=False, default=0)
    currency = db.Column(db.String(3), nullable=False, default="EUR")
    status = db.Column(db.String(24), nullable=False, default="manual_review")
    raw_row = db.Column(db.JSON, nullable=True)
    note = db.Column(db.Text)
    matched_at = db.Column(db.DateTime, nullable=True)
    reviewed_by = db.Column(db.BigInteger, nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    order = db.relationship("EconomicsOrder", lazy="joined")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "order_reference": self.order.reference if self.order else None,
            "statement_reference": self.statement_reference,
            "amount_minor": self.amount_minor,
            "amount": f"{self.amount_minor / 100:.2f}",
            "currency": self.currency,
            "status": self.status,
            "note": self.note,
            "matched_at": self.matched_at.isoformat() if self.matched_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# ---------------------------------------------------------------------------
# Fulfillment + entitlements + audit ledger
# ---------------------------------------------------------------------------

class EconomicsFulfillment(db.Model):
    __tablename__ = "economics_fulfillment"
    __table_args__ = (
        db.UniqueConstraint("order_id", name="uq_economics_fulfillment_order"),
        {"extend_existing": True},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    order_id = db.Column(db.Integer, db.ForeignKey("economics_order.id"), nullable=False)
    user_id = db.Column(db.BigInteger, nullable=False)
    fulfillment_type = db.Column(db.String(40), nullable=False)
    details_json = db.Column(db.JSON, nullable=True)
    status = db.Column(db.String(24), nullable=False, default="APPLIED")
    fulfilled_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "order_id": self.order_id,
            "user_id": self.user_id,
            "fulfillment_type": self.fulfillment_type,
            "details": self.details_json or {},
            "status": self.status,
            "fulfilled_at": self.fulfilled_at.isoformat() if self.fulfilled_at else None,
        }


class UploadEntitlement(db.Model):
    __tablename__ = "economics_upload_entitlement"
    __table_args__ = (
        db.Index("ix_economics_upload_entitlement_user_status", "user_id", "status"),
        {"extend_existing": True},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, nullable=False)
    order_id = db.Column(db.Integer, db.ForeignKey("economics_order.id"), nullable=True)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    status = db.Column(db.String(16), nullable=False, default=EntitlementStatus.ACTIVE)
    source = db.Column(db.String(32), nullable=False, default="purchase")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    consumed_at = db.Column(db.DateTime, nullable=True)
    consumed_track_id = db.Column(db.BigInteger, nullable=True)
    revoked_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "order_id": self.order_id,
            "quantity": self.quantity,
            "status": self.status,
            "source": self.source,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "consumed_at": self.consumed_at.isoformat() if self.consumed_at else None,
        }


class PlaylistEntitlement(db.Model):
    __tablename__ = "economics_playlist_entitlement"
    __table_args__ = (
        db.UniqueConstraint("user_id", "consumed_playlist_id", name="uq_playlist_consumed_once"),
        db.Index("ix_economics_playlist_entitlement_user_status", "user_id", "status"),
        {"extend_existing": True},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, nullable=False)
    order_id = db.Column(db.Integer, db.ForeignKey("economics_order.id"), nullable=True)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    status = db.Column(db.String(16), nullable=False, default=EntitlementStatus.ACTIVE)
    source = db.Column(db.String(32), nullable=False, default="purchase")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    consumed_at = db.Column(db.DateTime, nullable=True)
    consumed_playlist_id = db.Column(db.BigInteger, nullable=True)
    revoked_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "order_id": self.order_id,
            "quantity": self.quantity,
            "status": self.status,
            "source": self.source,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "consumed_at": self.consumed_at.isoformat() if self.consumed_at else None,
        }


class EconomicsLedgerEntry(db.Model):
    __tablename__ = "economics_ledger_entry"
    __table_args__ = (
        db.Index("ix_economics_ledger_user", "user_id"),
        db.Index("ix_economics_ledger_order", "order_id"),
        {"extend_existing": True},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, nullable=False)
    order_id = db.Column(db.Integer, db.ForeignKey("economics_order.id"), nullable=True)
    resource = db.Column(db.String(32), nullable=False)
    delta = db.Column(db.Float, nullable=False, default=0.0)
    balance_before = db.Column(db.Float, nullable=True)
    balance_after = db.Column(db.Float, nullable=True)
    note = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "order_id": self.order_id,
            "resource": self.resource,
            "delta": self.delta,
            "balance_before": self.balance_before,
            "balance_after": self.balance_after,
            "note": self.note,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# Tables that belong to this module, in dependency-safe order.
class TrackSpotlight(db.Model):
    """A track currently shown in Spotlight.

    ``auto`` rows are chosen from BPM, energy, and mood.
    ``paid`` rows are the Track Spotlight purchase.
    """

    __tablename__ = "economics_track_spotlight"
    __table_args__ = (
        db.Index("ix_economics_spotlight_active", "ends_at", "source"),
        db.Index("ix_economics_spotlight_track", "track_id"),
        {"extend_existing": True},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    track_id = db.Column(db.BigInteger, nullable=False)
    user_id = db.Column(db.BigInteger, nullable=False)
    source = db.Column(db.String(16), nullable=False, default="auto")
    score = db.Column(db.Float, nullable=False, default=0)
    reason = db.Column(db.String(255), nullable=True)
    order_id = db.Column(db.Integer, db.ForeignKey("economics_order.id"), nullable=True)
    starts_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    ends_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "track_id": self.track_id,
            "user_id": self.user_id,
            "source": self.source,
            "score": self.score,
            "reason": self.reason,
            "order_id": self.order_id,
            "starts_at": self.starts_at.isoformat() if self.starts_at else None,
            "ends_at": self.ends_at.isoformat() if self.ends_at else None,
        }


class EconomicsFieldBoost(db.Model):
    """Sequential Thermodynamic Field Boost entitlement (Levels I -> II -> III)."""

    __tablename__ = "economics_field_boost"
    __table_args__ = (
        db.Index("ix_economics_field_boost_user_ends", "user_id", "ends_at"),
        {"extend_existing": True},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, nullable=False)
    order_id = db.Column(db.Integer, db.ForeignKey("economics_order.id"), nullable=True)
    sku = db.Column(db.String(64), nullable=False)
    level = db.Column(db.Integer, nullable=False)
    boost_pct = db.Column(db.Integer, nullable=False)
    effective_burn_rate = db.Column(db.Float, nullable=False)
    added_days = db.Column(db.Integer, nullable=False)
    starts_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    ends_at = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(16), nullable=False, default=EntitlementStatus.ACTIVE)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "order_id": self.order_id,
            "sku": self.sku,
            "level": self.level,
            "boost_pct": self.boost_pct,
            "effective_burn_rate": self.effective_burn_rate,
            "added_days": self.added_days,
            "starts_at": self.starts_at.isoformat() if self.starts_at else None,
            "ends_at": self.ends_at.isoformat() if self.ends_at else None,
            "status": self.status,
        }


class SubscriptionStatus:
    PENDING = "pending"
    ACTIVE = "active"
    GRACE = "grace"
    EXPIRED = "expired"
    REVOKED = "revoked"

    GRANTING = {ACTIVE, GRACE}
    TERMINAL = {EXPIRED, REVOKED}


class SubscriptionEntitlement(db.Model):
    """Cross-platform recurring subscription entitlement (e.g. iThree TV+).

    Strictly separate from earned Iron-Saphir-Pearl economic rank, XP, and
    achievements. Expiring or revoking a subscription never alters earned
    progression or unlocks.
    """

    __tablename__ = "economics_subscription_entitlement"
    __table_args__ = (
        db.Index("ix_econ_sub_user_plan_status", "user_id", "plan_id", "status"),
        db.Index("ix_econ_sub_provider_ref", "provider", "external_subscription_id"),
        {"extend_existing": True},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.BigInteger, nullable=False, index=True)
    plan_id = db.Column(db.String(48), nullable=False, index=True)
    status = db.Column(db.String(16), nullable=False, default=SubscriptionStatus.PENDING, index=True)

    # Cross-platform origin & provider identity (web, android, ios, tizen_tv)
    platform = db.Column(db.String(32), nullable=False, default="web")
    provider = db.Column(db.String(32), nullable=False, default="internal")
    external_subscription_id = db.Column(db.String(160), nullable=True)
    order_id = db.Column(db.Integer, db.ForeignKey("economics_order.id"), nullable=True)

    price_minor = db.Column(db.Integer, nullable=False, default=313)
    currency = db.Column(db.String(16), nullable=False, default="EUR")
    xp_bonus_bps = db.Column(db.Integer, nullable=False, default=0)

    starts_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    current_period_end = db.Column(db.DateTime, nullable=False)
    grace_until = db.Column(db.DateTime, nullable=True)
    expired_at = db.Column(db.DateTime, nullable=True)
    revoked_at = db.Column(db.DateTime, nullable=True)
    revocation_reason = db.Column(db.String(160), nullable=True)

    cancel_at_period_end = db.Column(db.Boolean, nullable=False, default=False)
    canceled_at = db.Column(db.DateTime, nullable=True)
    auto_renew = db.Column(db.Boolean, nullable=False, default=True)
    metadata_json = db.Column(db.JSON, nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "plan_id": self.plan_id,
            "status": self.status,
            "platform": self.platform,
            "provider": self.provider,
            "external_subscription_id": self.external_subscription_id,
            "order_id": self.order_id,
            "price_minor": self.price_minor,
            "currency": self.currency,
            "xp_bonus_bps": self.xp_bonus_bps,
            "starts_at": self.starts_at.isoformat() if self.starts_at else None,
            "current_period_end": self.current_period_end.isoformat() if self.current_period_end else None,
            "grace_until": self.grace_until.isoformat() if self.grace_until else None,
            "expired_at": self.expired_at.isoformat() if self.expired_at else None,
            "revoked_at": self.revoked_at.isoformat() if self.revoked_at else None,
            "cancel_at_period_end": self.cancel_at_period_end,
            "canceled_at": self.canceled_at.isoformat() if self.canceled_at else None,
            "auto_renew": self.auto_renew,
        }


class SubscriptionAuditEvent(db.Model):
    """Append-only lifecycle audit trail for subscription state changes."""

    __tablename__ = "economics_subscription_audit"
    __table_args__ = (
        db.Index("ix_econ_sub_audit_sub_created", "subscription_id", "created_at"),
        {"extend_existing": True},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    subscription_id = db.Column(
        db.Integer, db.ForeignKey("economics_subscription_entitlement.id"), nullable=False
    )
    user_id = db.Column(db.BigInteger, nullable=False, index=True)
    event_type = db.Column(db.String(40), nullable=False)
    previous_status = db.Column(db.String(16), nullable=True)
    new_status = db.Column(db.String(16), nullable=False)
    actor = db.Column(db.String(64), nullable=False, default="system")
    note = db.Column(db.String(255), nullable=True)
    details_json = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class SubscriptionProviderEvent(db.Model):
    """Idempotent provider webhook / receipt event log for duplicate & out-of-order protection."""

    __tablename__ = "economics_subscription_provider_event"
    __table_args__ = (
        db.UniqueConstraint("provider", "provider_event_id", name="uq_econ_sub_provider_event"),
        db.Index("ix_econ_sub_pevent_sub_ts", "subscription_id", "event_timestamp"),
        {"extend_existing": True},
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    provider = db.Column(db.String(32), nullable=False)
    provider_event_id = db.Column(db.String(160), nullable=False)
    subscription_id = db.Column(
        db.Integer, db.ForeignKey("economics_subscription_entitlement.id"), nullable=True
    )
    user_id = db.Column(db.BigInteger, nullable=True, index=True)
    event_type = db.Column(db.String(40), nullable=False)
    event_timestamp = db.Column(db.DateTime, nullable=False)
    payload_sha256 = db.Column(db.String(64), nullable=False)
    applied = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


ECONOMICS_TABLES = [
    EconomicsProduct.__table__,
    EconomicsOrder.__table__,
    PaymentAttempt.__table__,
    PaymentEvent.__table__,
    BankTransferMatch.__table__,
    EconomicsFulfillment.__table__,
    UploadEntitlement.__table__,
    PlaylistEntitlement.__table__,
    EconomicsLedgerEntry.__table__,
    TrackSpotlight.__table__,
    EconomicsFieldBoost.__table__,
    SubscriptionEntitlement.__table__,
    SubscriptionAuditEvent.__table__,
    SubscriptionProviderEvent.__table__,
]
