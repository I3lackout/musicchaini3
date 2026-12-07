"""System alerts — eligible claims, new invite signups, ITC main-block mints."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Optional, Set

logger = logging.getLogger(__name__)

NOTIF_CLAIM_ELIGIBLE = "claim_eligible"
NOTIF_NEW_USER = "new_user"
NOTIF_ITC_MAIN_MINT = "itc_main_mint"
NOTIF_TRADE_OFFER = "trade_offer"
NOTIF_MEMBERSHIP_UPGRADE = "membership_upgrade"
NOTIF_EARNINGS_13D = "earnings_13d"

CLAIM_DAILY_DEDUP_SECONDS = 20 * 3600
CLAIM_GEN_DEDUP_SECONDS = 70 * 3600
NEW_USER_DEDUP_SECONDS = 7 * 24 * 3600
MEMBERSHIP_HINT_DEDUP_SECONDS = 3 * 24 * 3600
EARNINGS_13D_WINDOW_SECONDS = 13 * 24 * 3600


def _recent_notification_exists(
    user_id: int,
    *,
    notif_type: str,
    group_key: Optional[str] = None,
    within_seconds: int,
) -> bool:
    from routes.helpers.creator_alerts import _recent_notification_exists as _exists

    return _exists(
        user_id,
        notif_type=notif_type,
        group_key=group_key,
        within_seconds=within_seconds,
    )


def _stage_system_alert(
    session,
    user_id: int,
    notif_type: str,
    message: str,
    message2: Optional[str] = None,
    *,
    group_key: Optional[str] = None,
) -> bool:
    from routes.helpers.notification_delivery import stage_notification

    try:
        row = stage_notification(
            session,
            int(user_id),
            None,
            notif_type,
            message[:255],
            (message2 or "")[:255] or None,
            group_key=group_key,
        )
        return row is not None
    except Exception:
        logger.warning(
            "system alert stage failed type=%s user=%s",
            notif_type,
            user_id,
            exc_info=True,
        )
        return False


def notify_claim_eligible_if_needed(session, user, now=None) -> int:
    """Notify the user when daily and/or 3-day generation claims are ready."""
    from routes.cash.claim_3day_generation import (
        _claim_now,
        check_daily_eligibility,
        check_generation_eligibility,
    )

    uid = int(user.id)
    now = _claim_now(now)
    queued = 0

    daily_ok = check_daily_eligibility(user, now)
    gen_ok = check_generation_eligibility(user, now)

    if daily_ok:
        gk = f"claim_daily_{uid}"
        if not _recent_notification_exists(
            uid,
            notif_type=NOTIF_CLAIM_ELIGIBLE,
            group_key=gk,
            within_seconds=CLAIM_DAILY_DEDUP_SECONDS,
        ):
            if _stage_system_alert(
                session,
                uid,
                NOTIF_CLAIM_ELIGIBLE,
                "💸 Claim ready on MusicChain i3",
                "Get back online and collect your Daily Claim — open Cash.",
                group_key=gk,
            ):
                queued += 1
    else:
        try:
            from blockchain_models import Notification
            session.query(Notification).filter(
                Notification.user_id == uid,
                Notification.notif_type == NOTIF_CLAIM_ELIGIBLE,
                Notification.group_key == f"claim_daily_{uid}",
                Notification.is_read.is_(False),
            ).update({"is_read": True}, synchronize_session=False)
        except Exception:
            pass

    if gen_ok:
        gk = f"claim_gen_{uid}"
        if not _recent_notification_exists(
            uid,
            notif_type=NOTIF_CLAIM_ELIGIBLE,
            group_key=gk,
            within_seconds=CLAIM_GEN_DEDUP_SECONDS,
        ):
            if _stage_system_alert(
                session,
                uid,
                NOTIF_CLAIM_ELIGIBLE,
                "💸 Claim ready on MusicChain i3",
                "Get back online and collect your 3-Day Generation — open Cash.",
                group_key=gk,
            ):
                queued += 1
    else:
        try:
            from blockchain_models import Notification
            session.query(Notification).filter(
                Notification.user_id == uid,
                Notification.notif_type == NOTIF_CLAIM_ELIGIBLE,
                Notification.group_key == f"claim_gen_{uid}",
                Notification.is_read.is_(False),
            ).update({"is_read": True}, synchronize_session=False)
        except Exception:
            pass

    if not daily_ok and not gen_ok:
        try:
            from blockchain_models import Notification
            session.query(Notification).filter(
                Notification.user_id == uid,
                Notification.notif_type == NOTIF_CLAIM_ELIGIBLE,
                Notification.is_read.is_(False),
            ).update({"is_read": True}, synchronize_session=False)
        except Exception:
            pass

    return queued


def sync_claim_eligible_alert_for_user(user) -> int:
    """Create inbox + Expo OS push when claims are ready (any authenticated client poll)."""
    from extensions import db
    from routes.helpers.notification_delivery import (
        PENDING_DISPATCH_KEY,
        dispatch_notification_ids,
    )

    try:
        queued = notify_claim_eligible_if_needed(db.session, user)
        # Take ownership of pending IDs so after_commit does not race/double-send,
        # then push explicitly after a successful commit.
        pending = list(db.session.info.pop(PENDING_DISPATCH_KEY, []) or [])
        pending_ids: list[int] = []
        for item in pending:
            try:
                pending_ids.append(
                    int(item.id) if hasattr(item, "id") and getattr(item, "id", None) else int(item)
                )
            except Exception:
                continue
        db.session.commit()
        try:
            if pending_ids:
                dispatch_notification_ids(pending_ids)
        except Exception:
            logger.debug("claim sync push dispatch skipped", exc_info=True)
        return queued
    except Exception:
        db.session.rollback()
        logger.warning("claim eligible sync failed user=%s", getattr(user, "id", None), exc_info=True)
        return 0


def notify_new_user_invite(
    session,
    inviter_id: int,
    invitee_id: int,
    invitee_username: str,
) -> bool:
    """Tell an inviter that a new user signed up via their invite link."""
    uid = int(inviter_id)
    gk = f"seed_signup_{int(invitee_id)}"
    if _recent_notification_exists(
        uid,
        notif_type=NOTIF_NEW_USER,
        group_key=gk,
        within_seconds=NEW_USER_DEDUP_SECONDS,
    ):
        return False

    name = (invitee_username or "New user").strip()[:64]
    return _stage_system_alert(
        session,
        uid,
        NOTIF_NEW_USER,
        "👤 New User appeared",
        f"{name} joined via your invite — pending Phase 1 validation.",
        group_key=gk,
    )


def _platform_user_ids() -> Set[int]:
    from blockchain_models import User

    return {
        int(uid)
        for (uid,) in User.query.with_entities(User.id).yield_per(500)
        if uid
    }


def notify_itc_main_block_minted(session, main_block, main_index: int) -> int:
    """Broadcast when a new ITC main block is forged (+13 ITC)."""
    from routes.helpers.creator_alerts import queue_notifications

    main_id = int(getattr(main_block, "id", 0) or 0)
    group_key = f"itc_main_{main_id or main_index}"
    message = "🪙 ITC Main Block Minted 13 New ITC-Coins"
    message2 = f"Main block #{int(main_index)} forged · treasury +13 ITC"

    try:
        return queue_notifications(
            _platform_user_ids(),
            notif_type=NOTIF_ITC_MAIN_MINT,
            message=message,
            message2=message2,
            group_key=group_key,
            dedup_seconds=30 * 24 * 3600,
        )
    except Exception:
        logger.warning("ITC main-block system alert failed", exc_info=True)
        return 0


def scan_eligible_claim_alerts(batch_size: int = 500) -> int:
    """Cron: notify users with ready daily / 3-day claims (inbox + Expo OS push)."""
    from flask import current_app

    from blockchain_models import User
    from extensions import db
    from routes.cash.claim_3day_generation import _claim_now
    from routes.helpers.notification_delivery import (
        PENDING_DISPATCH_KEY,
        dispatch_notification_ids,
    )
    from routes.helpers.notification_schema import ensure_notification_columns

    ensure_notification_columns()
    now = _claim_now(None)
    total = 0
    try:
        query = User.query.yield_per(batch_size)
        for user in query:
            total += notify_claim_eligible_if_needed(db.session, user, now)
        if total:
            pending = list(db.session.info.pop(PENDING_DISPATCH_KEY, []) or [])
            pending_ids: list[int] = []
            for item in pending:
                try:
                    pending_ids.append(
                        int(item.id)
                        if hasattr(item, "id") and getattr(item, "id", None)
                        else int(item)
                    )
                except Exception:
                    continue
            db.session.commit()
            try:
                if pending_ids:
                    dispatch_notification_ids(pending_ids)
            except Exception:
                logger.debug("post-scan notification dispatch skipped", exc_info=True)
        return total
    except Exception:
        db.session.rollback()
        current_app.logger.warning("Eligible-claim system alert scan failed", exc_info=True)
        return 0


def _mccc_euro_rate() -> float:
    from routes.constants.constants import ITC_EUR_VALUE, MCCC_PER_ITC

    return float(ITC_EUR_VALUE) / float(MCCC_PER_ITC)


def _format_resource_delta(label: str, value: float) -> str:
    sign = "+" if value >= 0 else ""
    return f"{label} {sign}{value:.4f}".rstrip("0").rstrip(".")


def build_user_13d_earnings_summary(session, user_id: int, *, window_days: int = 13) -> dict | None:
    """Aggregate per-resource net deltas over the rolling window."""
    from datetime import timedelta, timezone

    from sqlalchemy import func

    from musicchain.core.economic_efficiency import _mccc_equiv
    from musicchain.models.economic_layer_store import EconomicLayerEventRow
    from routes.constants.constants import MCCC_PER_ITC

    since = datetime.now(timezone.utc) - timedelta(days=int(window_days))
    row = (
        session.query(
            func.coalesce(func.sum(EconomicLayerEventRow.mccc_delta), 0),
            func.coalesce(func.sum(EconomicLayerEventRow.fuel_delta), 0),
            func.coalesce(func.sum(EconomicLayerEventRow.gas_delta), 0),
            func.coalesce(func.sum(EconomicLayerEventRow.itc_delta), 0),
        )
        .filter(
            EconomicLayerEventRow.user_id == int(user_id),
            EconomicLayerEventRow.committed_at >= since,
        )
        .one()
    )
    mccc = float(row[0] or 0)
    fuel = float(row[1] or 0)
    gas = float(row[2] or 0)
    itc = float(row[3] or 0)
    net_mccc = _mccc_equiv(mccc=mccc, fuel=fuel, gas=gas) + itc * float(MCCC_PER_ITC)
    if abs(mccc) < 1e-12 and abs(fuel) < 1e-12 and abs(gas) < 1e-12 and abs(itc) < 1e-12:
        return None

    euro_rate = _mccc_euro_rate()
    return {
        "window_days": int(window_days),
        "mccc": mccc,
        "fuel": fuel,
        "gas": gas,
        "itc": itc,
        "net_mccc": net_mccc,
        "euro": net_mccc * euro_rate,
        "parts": [
            _format_resource_delta("McCC", mccc),
            _format_resource_delta("FUEL", fuel),
            _format_resource_delta("GAS", gas),
            _format_resource_delta("ITC", itc),
        ],
    }


def notify_13d_earnings_if_needed(session, user, *, window_days: int = 13) -> bool:
    summary = build_user_13d_earnings_summary(session, int(user.id), window_days=window_days)
    if not summary:
        return False

    from routes.track.track_routes import get_13_day_window

    window_start, _ = get_13_day_window()
    gk = f"earnings_13d_{int(user.id)}_{window_start.strftime('%Y%m%d')}"
    if _recent_notification_exists(
        int(user.id),
        notif_type=NOTIF_EARNINGS_13D,
        group_key=gk,
        within_seconds=EARNINGS_13D_WINDOW_SECONDS,
    ):
        return False

    detail = (
        f"{' · '.join(summary['parts'])} · net {summary['net_mccc']:.4f} McCC "
        f"≈ €{summary['euro']:.2f}"
    )[:255]
    return _stage_system_alert(
        session,
        int(user.id),
        NOTIF_EARNINGS_13D,
        f"📊 In the last {window_days} days you earned up to:",
        detail,
        group_key=gk,
    )


def notify_membership_upgrade_hint_if_needed(session, user) -> bool:
    """Alert when playtime is ready but interactions are still missing for the next tier."""
    from blockchain_models import TIER_REQUIREMENTS, evaluate_normal_membership_upgrade

    evaluation = evaluate_normal_membership_upgrade(user)
    if evaluation.get("eligible") or evaluation.get("reason") in ("max_tier", "undefined"):
        return False

    next_tier = evaluation.get("next_tier")
    best = evaluation.get("recommended_path") or evaluation.get("best_path")
    if not next_tier or not best:
        return False

    conditions = {c.get("key"): c for c in best.get("conditions") or []}
    playtime = conditions.get("playtime")
    interactions = conditions.get("interactions")
    if not playtime or not playtime.get("met"):
        return False
    if not interactions or interactions.get("met") or float(interactions.get("required") or 0) <= 0:
        return False

    path_index = int(best.get("index", 1)) - 1
    tier_paths = TIER_REQUIREMENTS.get(next_tier) or []
    if path_index < 0 or path_index >= len(tier_paths):
        return False
    path_def = tier_paths[path_index]

    remaining_ix = int(
        interactions.get("remaining")
        or max(0, float(interactions.get("required", 0)) - float(interactions.get("current", 0)))
    )
    fuel_pkg = int(path_def.get("fuel", 0) or 0)
    gas_pkg = int(path_def.get("gas", 0) or 0)

    gk = f"tier_hint_{int(user.id)}_{next_tier}_{remaining_ix}"
    if _recent_notification_exists(
        int(user.id),
        notif_type=NOTIF_MEMBERSHIP_UPGRADE,
        group_key=gk,
        within_seconds=MEMBERSHIP_HINT_DEDUP_SECONDS,
    ):
        return False

    message2 = (
        f"Playtime ready for {next_tier} — need {remaining_ix} more interactions "
        f"· upgrade delivers {fuel_pkg} FUEL & {gas_pkg} GAS"
    )[:255]
    return _stage_system_alert(
        session,
        int(user.id),
        NOTIF_MEMBERSHIP_UPGRADE,
        "📈 Membership upgrade nearby",
        message2,
        group_key=gk,
    )


def notify_new_trade_offer(session, offer, *, creator_username: str) -> int:
    """Broadcast a new open trade offer to economy-alert subscribers."""
    from routes.helpers.creator_alerts import queue_notifications

    offer_id = int(getattr(offer, "id", 0) or 0)
    creator_id = int(getattr(offer, "user_from_id", 0) or 0)
    resource_from = str(getattr(offer, "resource_from", "") or "").upper()
    resource_to = str(getattr(offer, "resource_to", "") or "").upper()
    amount_from = getattr(offer, "amount_from", 0)
    amount_to = getattr(offer, "amount_to", 0)

    message = "💱 New trading-offer(s)"
    message2 = (
        f"{creator_username} offers {amount_from} {resource_from} "
        f"for {amount_to} {resource_to}"
    )[:255]
    audience = _platform_user_ids() - {creator_id}

    try:
        return queue_notifications(
            audience,
            notif_type=NOTIF_TRADE_OFFER,
            message=message,
            message2=message2,
            group_key=f"trade_offer_{offer_id}",
            exclude_user_id=creator_id,
            dedup_seconds=7 * 24 * 3600,
        )
    except Exception:
        logger.warning("Trade-offer system alert failed", exc_info=True)
        return 0


def scan_membership_upgrade_hints(batch_size: int = 500) -> int:
    from flask import current_app

    from blockchain_models import User
    from extensions import db

    total = 0
    try:
        for user in User.query.filter(User.email_verified.is_(True)).yield_per(batch_size):
            if notify_membership_upgrade_hint_if_needed(db.session, user):
                total += 1
        if total:
            db.session.commit()
        return total
    except Exception:
        db.session.rollback()
        current_app.logger.warning("Membership-upgrade hint scan failed", exc_info=True)
        return 0


def scan_13d_earnings_alerts(batch_size: int = 500) -> int:
    from flask import current_app

    from blockchain_models import User
    from extensions import db

    total = 0
    try:
        for user in User.query.filter(User.email_verified.is_(True)).yield_per(batch_size):
            if notify_13d_earnings_if_needed(db.session, user):
                total += 1
        if total:
            db.session.commit()
        return total
    except Exception:
        db.session.rollback()
        current_app.logger.warning("13-day earnings alert scan failed", exc_info=True)
        return 0
