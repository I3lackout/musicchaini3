"""Centralized cross-platform subscription & entitlement service.

Manages persistent recurring subscription entitlements (starting with
``ithree_tv_plus`` at EUR 3.13 / month) with explicit lifecycle states:
``pending``, ``active``, ``grace``, ``expired``, and ``revoked``.

Design invariants:
- Purchased subscriptions never alter earned Iron-Saphir-Pearl rank,
  XP progression (``xp_bonus_bps = 0``), or previously earned achievements.
- Clean expiration transitions entitlement access to ``expired`` without
  mutating user wallets, ranks, or achievement history.
- Cross-platform recognition: a subscription activated on any supported
  platform (``web``, ``android``, ``ios``, ``tizen_tv``) is recognized on
  all linked surfaces.
- Samsung TV Checkout receipt verification fails closed unless a valid
  server-side secret/verifier confirms the receipt.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import os
from types import MappingProxyType
from typing import Any, Callable

from .models import (
    SubscriptionAuditEvent,
    SubscriptionEntitlement,
    SubscriptionProviderEvent,
    SubscriptionStatus,
)


TV_PLUS_BASE_FEATURES: frozenset[str] = frozenset({
    "tv_plus_ad_free",
    "tv_plus_remote",
    "tv_plus_smartclick",
    "tv_plus_personalized_visuals",
    "tv_plus_cinema_mode",
})

PREMIUM_FEATURES: frozenset[str] = TV_PLUS_BASE_FEATURES | frozenset({
    "premium_profile_badge",
})

UNIVERSE_FEATURES: frozenset[str] = PREMIUM_FEATURES | frozenset({
    "universe_ecosystem_access",
})

SUPPORTED_PLATFORMS: frozenset[str] = frozenset({"web", "android", "ios", "tizen_tv"})
DEFAULT_GRACE_DAYS = 3


@dataclass(frozen=True)
class SubscriptionPlan:
    plan_id: str
    sku: str
    name: str
    price_minor: int
    currency: str
    billing_period_days: int
    xp_bonus_bps: int
    features: frozenset[str]
    platforms: tuple[str, ...]
    commercially_active: bool = False


SUBSCRIPTION_PLANS: MappingProxyType[str, SubscriptionPlan] = MappingProxyType({
    "ithree_tv_plus": SubscriptionPlan(
        plan_id="ithree_tv_plus",
        sku="I3TV_PLUS_MONTHLY",
        name="iThree TV+",
        price_minor=313,
        currency="EUR",
        billing_period_days=30,
        xp_bonus_bps=0,
        features=TV_PLUS_BASE_FEATURES,
        platforms=("web", "android", "ios", "tizen_tv"),
        commercially_active=False,
    ),
    "musicchain_premium": SubscriptionPlan(
        plan_id="musicchain_premium",
        sku="MC_PREMIUM_MONTHLY",
        name="MusicChain Premium",
        price_minor=499,
        currency="EUR",
        billing_period_days=30,
        xp_bonus_bps=0,
        features=PREMIUM_FEATURES,
        platforms=("web", "android", "ios", "tizen_tv"),
        commercially_active=False,
    ),
    "ithree_universe_plus": SubscriptionPlan(
        plan_id="ithree_universe_plus",
        sku="I3_UNIVERSE_PLUS_MONTHLY",
        name="iThree Universe+",
        price_minor=799,
        currency="EUR",
        billing_period_days=30,
        xp_bonus_bps=0,
        features=UNIVERSE_FEATURES,
        platforms=("web", "android", "ios", "tizen_tv"),
        commercially_active=False,
    ),
})


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _record_audit(
    session,
    sub: SubscriptionEntitlement,
    *,
    event_type: str,
    previous_status: str | None,
    new_status: str,
    actor: str = "system",
    note: str | None = None,
    details: dict[str, Any] | None = None,
) -> SubscriptionAuditEvent:
    event = SubscriptionAuditEvent(
        subscription_id=sub.id,
        user_id=sub.user_id,
        event_type=event_type,
        previous_status=previous_status,
        new_status=new_status,
        actor=actor,
        note=note,
        details_json=details,
    )
    session.add(event)
    return event


def get_plan(plan_id: str) -> SubscriptionPlan:
    key = str(plan_id or "").strip().lower()
    if key not in SUBSCRIPTION_PLANS:
        raise ValueError(f"Unknown subscription plan: {plan_id}")
    return SUBSCRIPTION_PLANS[key]


def list_plans() -> list[dict[str, Any]]:
    return [
        {
            "plan_id": p.plan_id,
            "sku": p.sku,
            "name": p.name,
            "price_minor": p.price_minor,
            "currency": p.currency,
            "billing_period_days": p.billing_period_days,
            "xp_bonus_bps": p.xp_bonus_bps,
            "preserves_earned_rank": True,
            "features": sorted(p.features),
            "platforms": list(p.platforms),
            "commercially_active": p.commercially_active,
        }
        for p in SUBSCRIPTION_PLANS.values()
    ]


def reconcile_subscription_state(
    session,
    sub: SubscriptionEntitlement,
    *,
    now: datetime | None = None,
    actor: str = "system",
) -> str:
    """Advance ``active``/``grace`` subscriptions when their period has elapsed.

    Never deletes or modifies earned rank, XP, or achievements.
    """
    current = _as_utc(now) or _utcnow()
    if sub.status in SubscriptionStatus.TERMINAL or sub.status == SubscriptionStatus.PENDING:
        return sub.status

    period_end = _as_utc(sub.current_period_end)
    grace_until = _as_utc(sub.grace_until)

    if sub.status == SubscriptionStatus.ACTIVE and period_end and current >= period_end:
        prev = sub.status
        if grace_until and not sub.cancel_at_period_end and current < grace_until:
            sub.status = SubscriptionStatus.GRACE
            _record_audit(
                session, sub,
                event_type="entered_grace",
                previous_status=prev,
                new_status=SubscriptionStatus.GRACE,
                actor=actor,
                note="Billing period ended; entered grace window.",
            )
        else:
            sub.status = SubscriptionStatus.EXPIRED
            sub.expired_at = current
            _record_audit(
                session, sub,
                event_type="expired",
                previous_status=prev,
                new_status=SubscriptionStatus.EXPIRED,
                actor=actor,
                note="Subscription period ended cleanly; earned rank preserved.",
            )
    elif sub.status == SubscriptionStatus.GRACE:
        deadline = grace_until or period_end
        if deadline and current >= deadline:
            prev = sub.status
            sub.status = SubscriptionStatus.EXPIRED
            sub.expired_at = current
            _record_audit(
                session, sub,
                event_type="expired",
                previous_status=prev,
                new_status=SubscriptionStatus.EXPIRED,
                actor=actor,
                note="Grace period ended cleanly; earned rank preserved.",
            )
    return sub.status


def expire_due_subscriptions(
    session,
    *,
    user_id: int | None = None,
    now: datetime | None = None,
) -> int:
    query = session.query(SubscriptionEntitlement).filter(
        SubscriptionEntitlement.status.in_(tuple(SubscriptionStatus.GRANTING))
    )
    if user_id is not None:
        query = query.filter(SubscriptionEntitlement.user_id == int(user_id))
    updated = 0
    for sub in query.all():
        prev = sub.status
        new_status = reconcile_subscription_state(session, sub, now=now)
        if new_status != prev:
            updated += 1
    if updated:
        session.flush()
    return updated


def activate_subscription(
    session,
    *,
    user_id: int,
    plan_id: str = "ithree_tv_plus",
    platform: str = "web",
    provider: str = "internal",
    external_subscription_id: str | None = None,
    order_id: int | None = None,
    period_days: int | None = None,
    grace_days: int = DEFAULT_GRACE_DAYS,
    starts_at: datetime | None = None,
    auto_renew: bool = True,
    actor: str = "system",
    metadata: dict[str, Any] | None = None,
) -> SubscriptionEntitlement:
    """Create or idempotently return an active subscription entitlement."""
    plan = get_plan(plan_id)
    norm_platform = str(platform or "web").strip().lower()
    if norm_platform not in SUPPORTED_PLATFORMS:
        raise ValueError(f"Unsupported platform: {platform}")
    norm_provider = str(provider or "internal").strip().lower()
    if not norm_provider:
        raise ValueError("provider is required")

    if external_subscription_id:
        existing = (
            session.query(SubscriptionEntitlement)
            .filter(
                SubscriptionEntitlement.provider == norm_provider,
                SubscriptionEntitlement.external_subscription_id == external_subscription_id,
            )
            .first()
        )
        if existing is not None:
            if int(existing.user_id) != int(user_id):
                raise ValueError("external_subscription_id belongs to a different user")
            return existing

    start = _as_utc(starts_at) or _utcnow()
    days = int(period_days if period_days is not None else plan.billing_period_days)
    if days < 1 or days > 3660:
        raise ValueError("period_days must be between 1 and 3660")
    period_end = start + timedelta(days=days)
    grace_end = period_end + timedelta(days=max(0, int(grace_days))) if grace_days > 0 else None

    sub = SubscriptionEntitlement(
        user_id=int(user_id),
        plan_id=plan.plan_id,
        status=SubscriptionStatus.ACTIVE,
        platform=norm_platform,
        provider=norm_provider,
        external_subscription_id=external_subscription_id,
        order_id=order_id,
        price_minor=plan.price_minor,
        currency=plan.currency,
        xp_bonus_bps=0,
        starts_at=start,
        current_period_end=period_end,
        grace_until=grace_end,
        auto_renew=bool(auto_renew),
        metadata_json=metadata,
    )
    session.add(sub)
    session.flush()
    _record_audit(
        session,
        sub,
        event_type="activated",
        previous_status=None,
        new_status=SubscriptionStatus.ACTIVE,
        actor=actor,
        note=f"Activated {plan.plan_id} via {norm_provider} ({norm_platform})",
        details={"price_minor": plan.price_minor, "xp_bonus_bps": 0},
    )
    return sub


def _lock_subscription(session, subscription_id: int) -> SubscriptionEntitlement:
    sub = (
        session.query(SubscriptionEntitlement)
        .filter(SubscriptionEntitlement.id == int(subscription_id))
        .with_for_update()
        .first()
    )
    if sub is None:
        raise ValueError("Subscription not found")
    return sub


def schedule_cancellation(
    session,
    subscription_id: int,
    *,
    reason: str = "user_requested_period_end",
    actor: str = "user",
    now: datetime | None = None,
) -> SubscriptionEntitlement:
    """Schedule cancellation at period end without revoking current paid access."""
    sub = _lock_subscription(session, subscription_id)
    if sub.status in SubscriptionStatus.TERMINAL:
        raise ValueError(f"Cannot schedule cancellation from terminal status {sub.status}")
    current = _as_utc(now) or _utcnow()
    prev = sub.status
    sub.cancel_at_period_end = True
    sub.canceled_at = current
    sub.auto_renew = False
    sub.grace_until = None
    session.flush()
    _record_audit(
        session, sub,
        event_type="cancel_scheduled",
        previous_status=prev,
        new_status=sub.status,
        actor=actor,
        note=str(reason or "user_requested_period_end")[:255],
    )
    return sub


def enter_grace_period(
    session,
    subscription_id: int,
    *,
    grace_days: int = DEFAULT_GRACE_DAYS,
    actor: str = "system",
    note: str = "Renewal payment pending; entered provisional grace period.",
    now: datetime | None = None,
) -> SubscriptionEntitlement:
    sub = _lock_subscription(session, subscription_id)
    if sub.status in SubscriptionStatus.TERMINAL:
        raise ValueError(f"Cannot enter grace from terminal status {sub.status}")
    prev = sub.status
    current = _as_utc(now) or _utcnow()
    sub.status = SubscriptionStatus.GRACE
    sub.grace_until = current + timedelta(days=max(1, int(grace_days)))
    session.flush()
    _record_audit(
        session, sub,
        event_type="entered_grace",
        previous_status=prev,
        new_status=SubscriptionStatus.GRACE,
        actor=actor,
        note=note,
    )
    return sub


def revoke_subscription(
    session,
    subscription_id: int,
    *,
    reason: str = "owner_or_admin_revoked",
    actor: str = "admin",
    now: datetime | None = None,
) -> SubscriptionEntitlement:
    sub = _lock_subscription(session, subscription_id)
    if sub.status == SubscriptionStatus.REVOKED:
        return sub
    prev = sub.status
    current = _as_utc(now) or _utcnow()
    sub.status = SubscriptionStatus.REVOKED
    sub.revoked_at = current
    sub.revocation_reason = str(reason or "revoked")[:160]
    sub.auto_renew = False
    session.flush()
    _record_audit(
        session, sub,
        event_type="revoked",
        previous_status=prev,
        new_status=SubscriptionStatus.REVOKED,
        actor=actor,
        note=sub.revocation_reason,
    )
    return sub


def apply_provider_event(
    session,
    *,
    provider: str,
    provider_event_id: str,
    event_type: str,
    user_id: int,
    plan_id: str = "ithree_tv_plus",
    event_timestamp: datetime,
    external_subscription_id: str | None = None,
    platform: str = "web",
    amount_minor: int | None = None,
    currency: str | None = None,
    signature_verified: bool = False,
    payload: dict[str, Any] | None = None,
    actor: str = "provider_webhook",
) -> dict[str, Any]:
    """Idempotent, fail-closed, out-of-order-safe provider lifecycle handler."""
    if signature_verified is not True:
        raise ValueError("unverified_provider_event")
    plan = get_plan(plan_id)
    if amount_minor is not None and (type(amount_minor) is not int or amount_minor != plan.price_minor):
        raise ValueError("amount_mismatch")
    if currency is not None and str(currency).strip().upper() != plan.currency:
        raise ValueError("currency_mismatch")
    norm_provider = str(provider or "").strip().lower()
    norm_event_id = str(provider_event_id or "").strip()
    norm_type = str(event_type or "").strip().lower()
    if not norm_provider or not norm_event_id or not norm_type:
        raise ValueError("missing_provider_event_identity")
    ts = _as_utc(event_timestamp)
    if ts is None:
        raise ValueError("event_timestamp_must_be_utc")

    canonical_payload = json.dumps(
        {
            "provider": norm_provider,
            "provider_event_id": norm_event_id,
            "event_type": norm_type,
            "user_id": int(user_id),
            "plan_id": plan_id,
            "external_subscription_id": external_subscription_id,
            "event_timestamp": ts.isoformat(),
            "payload": payload or {},
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()

    existing_evt = (
        session.query(SubscriptionProviderEvent)
        .filter(
            SubscriptionProviderEvent.provider == norm_provider,
            SubscriptionProviderEvent.provider_event_id == norm_event_id,
        )
        .first()
    )
    if existing_evt is not None:
        if existing_evt.payload_sha256 != digest:
            raise ValueError("provider_event_conflict")
        return {"applied": existing_evt.applied, "duplicate": True, "subscription_id": existing_evt.subscription_id}

    sub = None
    if external_subscription_id:
        sub = (
            session.query(SubscriptionEntitlement)
            .filter(
                SubscriptionEntitlement.provider == norm_provider,
                SubscriptionEntitlement.external_subscription_id == external_subscription_id,
            )
            .with_for_update()
            .first()
        )
        if sub is not None and int(sub.user_id) != int(user_id):
            raise ValueError("external_subscription_id belongs to a different user")

    if sub is not None:
        latest_applied = (
            session.query(SubscriptionProviderEvent)
            .filter(
                SubscriptionProviderEvent.subscription_id == sub.id,
                SubscriptionProviderEvent.applied.is_(True),
            )
            .order_by(SubscriptionProviderEvent.event_timestamp.desc())
            .first()
        )
        if latest_applied is not None:
            latest_ts = _as_utc(latest_applied.event_timestamp)
            if latest_ts and ts < latest_ts:
                stale_evt = SubscriptionProviderEvent(
                    provider=norm_provider,
                    provider_event_id=norm_event_id,
                    subscription_id=sub.id,
                    user_id=int(user_id),
                    event_type=norm_type,
                    event_timestamp=ts,
                    payload_sha256=digest,
                    applied=False,
                )
                session.add(stale_evt)
                session.flush()
                return {"applied": False, "duplicate": False, "reason": "stale_out_of_order_event", "subscription_id": sub.id}

    if norm_type in {"activated", "renewed"}:
        if sub is None:
            sub = activate_subscription(
                session,
                user_id=int(user_id),
                plan_id=plan_id,
                platform=platform,
                provider=norm_provider,
                external_subscription_id=external_subscription_id,
                starts_at=ts,
                actor=actor,
            )
        else:
            if sub.status == SubscriptionStatus.REVOKED:
                raise ValueError("cannot_renew_revoked_subscription")
            plan = get_plan(plan_id)
            prev = sub.status
            base = max(_as_utc(sub.current_period_end) or ts, ts)
            sub.status = SubscriptionStatus.ACTIVE
            sub.cancel_at_period_end = False
            sub.auto_renew = True
            sub.current_period_end = base + timedelta(days=plan.billing_period_days)
            sub.grace_until = sub.current_period_end + timedelta(days=DEFAULT_GRACE_DAYS)
            session.flush()
            _record_audit(
                session, sub,
                event_type="renewed",
                previous_status=prev,
                new_status=SubscriptionStatus.ACTIVE,
                actor=actor,
                note=f"Renewed via {norm_provider} ({norm_event_id})",
            )
    elif norm_type == "cancel_scheduled":
        if sub is None:
            raise ValueError("Subscription not found")
        schedule_cancellation(session, sub.id, reason=f"provider:{norm_event_id}", actor=actor, now=ts)
    elif norm_type == "payment_failed":
        if sub is None:
            raise ValueError("Subscription not found")
        enter_grace_period(session, sub.id, actor=actor, note=f"payment_failed:{norm_event_id}", now=ts)
    elif norm_type in {"refunded", "chargeback"}:
        if sub is None:
            raise ValueError("Subscription not found")
        revoke_subscription(session, sub.id, reason=f"{norm_type}:{norm_event_id}", actor=actor, now=ts)
    else:
        raise ValueError(f"Unsupported provider event type: {event_type}")

    evt = SubscriptionProviderEvent(
        provider=norm_provider,
        provider_event_id=norm_event_id,
        subscription_id=sub.id,
        user_id=int(user_id),
        event_type=norm_type,
        event_timestamp=ts,
        payload_sha256=digest,
        applied=True,
    )
    session.add(evt)
    session.flush()
    return {"applied": True, "duplicate": False, "subscription_id": sub.id, "status": sub.status}


def active_subscriptions(
    session,
    user_id: int,
    *,
    now: datetime | None = None,
) -> list[SubscriptionEntitlement]:
    """Return currently granting (active or grace) subscriptions for ``user_id``."""
    current = _as_utc(now) or _utcnow()
    rows = (
        session.query(SubscriptionEntitlement)
        .filter(
            SubscriptionEntitlement.user_id == int(user_id),
            SubscriptionEntitlement.status.in_(tuple(SubscriptionStatus.GRANTING)),
        )
        .order_by(SubscriptionEntitlement.current_period_end.desc())
        .all()
    )
    granting: list[SubscriptionEntitlement] = []
    dirty = False
    for sub in rows:
        prev = sub.status
        status = reconcile_subscription_state(session, sub, now=current)
        if status != prev:
            dirty = True
        if status in SubscriptionStatus.GRANTING:
            granting.append(sub)
    if dirty:
        session.flush()
    return granting


def has_entitlement(
    session,
    user_id: int | None,
    feature: str,
    *,
    now: datetime | None = None,
) -> bool:
    """Server-side check: does ``user_id`` currently hold ``feature``?"""
    if not user_id or not feature:
        return False
    for sub in active_subscriptions(session, int(user_id), now=now):
        plan = SUBSCRIPTION_PLANS.get(sub.plan_id)
        if plan and feature in plan.features:
            return True
    return False


def entitlement_snapshot(
    session,
    user_id: int | None,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Cross-platform entitlement summary for web, mobile, and TV clients."""
    if not user_id:
        return {
            "authenticated": False,
            "user_id": None,
            "active_plan": None,
            "status": "none",
            "features": {f: False for f in sorted(UNIVERSE_FEATURES)},
            "cross_platform": True,
            "xp_bonus_bps": 0,
            "preserves_earned_rank": True,
            "current_period_end": None,
            "grace_until": None,
        }

    subs = active_subscriptions(session, int(user_id), now=now)
    granted: set[str] = set()
    primary: SubscriptionEntitlement | None = subs[0] if subs else None
    for sub in subs:
        plan = SUBSCRIPTION_PLANS.get(sub.plan_id)
        if plan:
            granted.update(plan.features)

    return {
        "authenticated": True,
        "user_id": int(user_id),
        "active_plan": primary.plan_id if primary else None,
        "status": primary.status if primary else "none",
        "platform_origin": primary.platform if primary else None,
        "provider": primary.provider if primary else None,
        "features": {f: (f in granted) for f in sorted(UNIVERSE_FEATURES)},
        "cross_platform": True,
        "xp_bonus_bps": 0,
        "preserves_earned_rank": True,
        "current_period_end": primary.current_period_end.isoformat() if primary and primary.current_period_end else None,
        "grace_until": primary.grace_until.isoformat() if primary and primary.grace_until else None,
    }


def verify_samsung_checkout_receipt(
    *,
    app_id: str,
    purchase_id: str,
    invoice_id: str,
    product_id: str,
    signature: str,
    shared_secret: str | None = None,
    remote_verifier: Callable[[dict[str, str]], bool] | None = None,
) -> dict[str, Any]:
    """Fail-closed Samsung TV Checkout receipt verification boundary.

    Samsung Checkout requires server-side purchase verification via Samsung's
    DPI (`verifyPurchase` / `getPurchaseList`) or an explicit signed payload
    before granting an entitlement. Without a configured secret or verified
    remote verifier, this function refuses activation.
    """
    fields = {
        "app_id": str(app_id or "").strip(),
        "purchase_id": str(purchase_id or "").strip(),
        "invoice_id": str(invoice_id or "").strip(),
        "product_id": str(product_id or "").strip(),
        "signature": str(signature or "").strip(),
    }
    if any(not v for v in fields.values()):
        return {"verified": False, "reason": "missing_receipt_fields"}

    if remote_verifier is not None:
        ok = bool(remote_verifier(fields))
        return {"verified": ok, "reason": "verified" if ok else "remote_verifier_rejected"}

    secret = shared_secret if shared_secret is not None else os.environ.get("SAMSUNG_CHECKOUT_SECRET", "")
    if not secret:
        return {"verified": False, "reason": "samsung_checkout_not_configured"}

    payload = f"{fields['app_id']}:{fields['purchase_id']}:{fields['invoice_id']}:{fields['product_id']}"
    expected = hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, fields["signature"]):
        return {"verified": False, "reason": "invalid_signature"}
    return {"verified": True, "reason": "verified"}


def _dev_allowed_user_ids() -> frozenset[int]:
    raw = os.environ.get("I3TV_DEV_USER_IDS", "")
    ids: set[int] = set()
    for part in raw.split(","):
        token = part.strip()
        if token.isdigit():
            ids.add(int(token))
    return frozenset(ids)


def dev_entitlements_enabled() -> bool:
    """Disabled-by-default guard for isolated synthetic TV development entitlements.

    Requires explicit opt-in, a server-only instance secret (>=16 chars),
    non-production environment flags, and an isolated SQLite DB URI unless
    ``I3TV_DEV_ALLOW_LOCAL_SYNTHETIC=1`` is explicitly set.
    """
    if os.environ.get("I3TV_DEV_ENTITLEMENTS_ENABLED") != "1":
        return False
    secret = os.environ.get("I3TV_DEV_INSTANCE_SECRET", "")
    if len(secret) < 16:
        return False
    for env_key in ("FLASK_ENV", "MUSICCHAIN_ENV", "APP_ENV"):
        if os.environ.get(env_key, "").strip().lower() == "production":
            return False
    if os.environ.get("I3TV_DEV_ALLOW_LOCAL_SYNTHETIC") != "1":
        for db_key in ("DATABASE_URL", "SQLALCHEMY_DATABASE_URI"):
            uri = os.environ.get(db_key, "").strip().lower()
            if uri and not uri.startswith(("sqlite:", "sqlite3:")):
                return False
    return True


def grant_dev_test_entitlement(
    session,
    *,
    user_id: int,
    authorized_secret: str | None = None,
    plan_id: str = "ithree_tv_plus",
    ttl_minutes: int = 60,
    now: datetime | None = None,
) -> SubscriptionEntitlement:
    """Issue a time-limited, revocable synthetic entitlement for local dev only."""
    if not dev_entitlements_enabled():
        raise PermissionError("dev_entitlements_disabled")
    expected_secret = os.environ.get("I3TV_DEV_INSTANCE_SECRET", "")
    if not authorized_secret or not hmac.compare_digest(str(authorized_secret), expected_secret):
        raise PermissionError("dev_entitlements_secret_invalid")
    allowed_users = _dev_allowed_user_ids()
    if int(user_id) not in allowed_users:
        raise PermissionError("dev_user_not_allowlisted")
    if type(ttl_minutes) is not int or ttl_minutes < 1 or ttl_minutes > 1440:
        raise ValueError("ttl_minutes must be an integer between 1 and 1440")
    start = _as_utc(now) or _utcnow()
    sub = activate_subscription(
        session,
        user_id=int(user_id),
        plan_id=plan_id,
        platform="tizen_tv",
        provider="dev_synthetic",
        period_days=1,
        grace_days=0,
        starts_at=start,
        auto_renew=False,
        actor="dev_test_entitlement",
        metadata={"synthetic_dev": True, "ttl_minutes": ttl_minutes},
    )
    sub.current_period_end = start + timedelta(minutes=ttl_minutes)
    sub.grace_until = None
    session.flush()
    return sub


def revoke_dev_test_entitlement(
    session,
    *,
    user_id: int,
    subscription_id: int | None = None,
    now: datetime | None = None,
) -> int:
    if not dev_entitlements_enabled():
        raise PermissionError("dev_entitlements_disabled")
    query = session.query(SubscriptionEntitlement).filter(
        SubscriptionEntitlement.user_id == int(user_id),
        SubscriptionEntitlement.provider == "dev_synthetic",
        SubscriptionEntitlement.status.in_(tuple(SubscriptionStatus.GRANTING)),
    )
    if subscription_id is not None:
        query = query.filter(SubscriptionEntitlement.id == int(subscription_id))
    count = 0
    for sub in query.all():
        revoke_subscription(session, sub.id, reason="dev_test_revoked", actor="dev_test_entitlement", now=now)
        count += 1
    return count


def build_subscription_preview_context(session, user=None) -> dict[str, Any]:
    """Read-only context for /shop, /membership, and /economics/subscriptions/preview."""
    from .tv_plus_lab import DEFERRED_ECONOMIC_POLICIES

    plans = list_plans()
    uid = int(user.id) if user is not None and getattr(user, "is_authenticated", False) else None
    earned_rank = getattr(user, "membership_tier", None) if uid else None
    status = "none"
    if uid is not None:
        try:
            snap = entitlement_snapshot(session, uid)
            status = snap.get("status", "none")
        except Exception:
            status = "none"
    return {
        "commercial_activation": False,
        "plans": plans,
        "inactive_economic_policies": list(DEFERRED_ECONOMIC_POLICIES),
        "earned_rank": earned_rank,
        "subscription_status": status,
        "badge_contract": {
            "badge_id": "ithree_tv_plus_member",
            "awarded": False,
            "requires_active_subscription": True,
            "commercially_active": False,
        },
        "premium_policy": get_i3tv_premium_policy_snapshot(user=user, db_session=session),
    }


I3TV_PREMIUM_POLICY_VERSION = "i3tv-premium-policy-v1"
I3TV_PLUS_MONTHLY_EUR_MINOR = 313
PROPOSED_FEE_REDUCTION_BPS = 300        # -3.00% global fee reduction
PROPOSED_THERMOBOOST_BPS = 300          # +3.00% interaction ThermoBoost
PROPOSED_LISTENING_BOOST_BPS = 223      # +2.23% proposed listening/creator playtime boost
VALID_LISTENING_BOOST_RECIPIENTS = frozenset({"undecided", "listener", "creator", "split"})


@dataclass(frozen=True)
class I3TVPremiumFeatureFlags:
    """Independent governance gates for I3TV+ Premium — ALL disabled by default."""

    commercial_activation: bool = False
    fee_reduction_enabled: bool = False
    thermoboost_enabled: bool = False
    listening_boost_enabled: bool = False
    shop_discounts_enabled: bool = False
    ad_free_tv_enabled: bool = False
    listening_boost_recipient: str = "undecided"

    def __post_init__(self) -> None:
        if self.listening_boost_recipient not in VALID_LISTENING_BOOST_RECIPIENTS:
            raise ValueError(f"Invalid listening_boost_recipient: {self.listening_boost_recipient}")


DEFAULT_I3TV_PREMIUM_FLAGS = I3TVPremiumFeatureFlags()


def resolve_i3tv_premium_flags(overrides: dict[str, Any] | None = None) -> I3TVPremiumFeatureFlags:
    """Resolve feature gates fail-closed (default OFF; ignores implicit env unless passed or app-configured)."""
    if not overrides:
        return DEFAULT_I3TV_PREMIUM_FLAGS
    return I3TVPremiumFeatureFlags(
        commercial_activation=bool(overrides.get("commercial_activation", False)),
        fee_reduction_enabled=bool(overrides.get("fee_reduction_enabled", False)),
        thermoboost_enabled=bool(overrides.get("thermoboost_enabled", False)),
        listening_boost_enabled=bool(overrides.get("listening_boost_enabled", False)),
        shop_discounts_enabled=bool(overrides.get("shop_discounts_enabled", False)),
        ad_free_tv_enabled=bool(overrides.get("ad_free_tv_enabled", False)),
        listening_boost_recipient=str(overrides.get("listening_boost_recipient", "undecided")).strip().lower(),
    )


def apply_i3tv_fee_reduction_bps(
    base_fee_bps: int,
    *,
    flags: I3TVPremiumFeatureFlags | None = None,
    has_premium: bool = False,
) -> int:
    """Apply proposed -3.00% (-300 bps) global fee reduction ONLY when commercial + feature gates are active."""
    gate = flags or DEFAULT_I3TV_PREMIUM_FLAGS
    base = max(0, int(base_fee_bps))
    if not (gate.commercial_activation and gate.fee_reduction_enabled and has_premium):
        return base
    return max(0, base - PROPOSED_FEE_REDUCTION_BPS)


def apply_i3tv_thermoboost_bps(
    base_thermo_bps: int,
    *,
    flags: I3TVPremiumFeatureFlags | None = None,
    has_premium: bool = False,
) -> int:
    """Apply proposed +3.00% (+300 bps) Interaction ThermoBoost ONLY when gated active."""
    gate = flags or DEFAULT_I3TV_PREMIUM_FLAGS
    base = max(0, int(base_thermo_bps))
    if not (gate.commercial_activation and gate.thermoboost_enabled and has_premium):
        return base
    return base + PROPOSED_THERMOBOOST_BPS


def resolve_i3tv_listening_boost(
    base_reward: float,
    *,
    flags: I3TVPremiumFeatureFlags | None = None,
    has_premium: bool = False,
) -> dict[str, Any]:
    """Compute +2.23% (+223 bps) listening boost with explicit listener vs creator routing."""
    gate = flags or DEFAULT_I3TV_PREMIUM_FLAGS
    base_val = max(0.0, float(base_reward))
    if not (gate.commercial_activation and gate.listening_boost_enabled and has_premium):
        return {
            "active": False,
            "boost_bps": 0,
            "recipient": gate.listening_boost_recipient,
            "listener_bonus": 0.0,
            "creator_bonus": 0.0,
        }
    if gate.listening_boost_recipient == "undecided":
        raise ValueError("listening_boost_recipient_undecided")
    bonus = round(base_val * (PROPOSED_LISTENING_BOOST_BPS / 10_000.0), 10)
    if gate.listening_boost_recipient == "listener":
        return {"active": True, "boost_bps": PROPOSED_LISTENING_BOOST_BPS, "recipient": "listener", "listener_bonus": bonus, "creator_bonus": 0.0}
    if gate.listening_boost_recipient == "creator":
        return {"active": True, "boost_bps": PROPOSED_LISTENING_BOOST_BPS, "recipient": "creator", "listener_bonus": 0.0, "creator_bonus": bonus}
    half = round(bonus / 2.0, 10)
    return {"active": True, "boost_bps": PROPOSED_LISTENING_BOOST_BPS, "recipient": "split", "listener_bonus": half, "creator_bonus": round(bonus - half, 10)}


def get_i3tv_premium_policy_snapshot(
    *,
    user=None,
    db_session=None,
    flags: I3TVPremiumFeatureFlags | None = None,
) -> dict[str, Any]:
    """Return versioned, transparent I3TV+ Premium policy status & independent feature gates."""
    gate = flags or DEFAULT_I3TV_PREMIUM_FLAGS
    uid = int(user.id) if user is not None and getattr(user, "id", None) is not None else None
    has_active_entitlement = False
    if uid is not None and db_session is not None:
        try:
            has_active_entitlement = has_entitlement(db_session, uid, "tv_plus_remote")
        except Exception:
            has_active_entitlement = False
    any_economic_active = gate.commercial_activation and (
        gate.fee_reduction_enabled
        or gate.thermoboost_enabled
        or gate.listening_boost_enabled
        or gate.shop_discounts_enabled
    )
    return {
        "policy_version": I3TV_PREMIUM_POLICY_VERSION,
        "plan_id": "ithree_tv_plus",
        "price_minor": I3TV_PLUS_MONTHLY_EUR_MINOR,
        "currency": "EUR",
        "commercial_activation": bool(gate.commercial_activation),
        "proposed_benefits_inactive": not any_economic_active,
        "has_active_entitlement": bool(has_active_entitlement),
        "preserves_earned_rank": True,
        "xp_bonus_bps": 0,
        "gates": {
            "commercial_activation": bool(gate.commercial_activation),
            "global_fee_reduction": {
                "enabled": bool(gate.commercial_activation and gate.fee_reduction_enabled),
                "proposed_bps": -PROPOSED_FEE_REDUCTION_BPS,
            },
            "interaction_thermoboost": {
                "enabled": bool(gate.commercial_activation and gate.thermoboost_enabled),
                "proposed_bps": PROPOSED_THERMOBOOST_BPS,
            },
            "listening_boost": {
                "enabled": bool(gate.commercial_activation and gate.listening_boost_enabled),
                "proposed_bps": PROPOSED_LISTENING_BOOST_BPS,
                "recipient_mode": gate.listening_boost_recipient,
                "decision_pending": gate.listening_boost_recipient == "undecided",
            },
            "eur_shop_discounts": {
                "enabled": bool(gate.commercial_activation and gate.shop_discounts_enabled),
            },
            "ad_free_tv": {
                "enabled": bool(gate.commercial_activation and gate.ad_free_tv_enabled),
            },
            "native_phone_remote": {
                "included_with_entitlement": True,
                "entitled": bool(has_active_entitlement),
            },
            "enhanced_presentation_smartclick": {
                "included_with_entitlement": True,
                "entitled": bool(has_active_entitlement),
            },
        },
    }
