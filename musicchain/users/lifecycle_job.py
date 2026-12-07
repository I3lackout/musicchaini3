"""Scheduled user lifecycle — ghost flagging, activation warnings, soft disable."""

from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta

from musicchain.users.economic_node import (
    GHOST,
    SOFT_DISABLED,
    has_economic_participation,
    mark_ghost_node,
    soft_disable_node,
)

logger = logging.getLogger(__name__)

SOFT_FLAG_DAYS = int(os.getenv("USER_LIFECYCLE_GHOST_DAYS", "3"))
WARNING_DAYS = int(os.getenv("USER_LIFECYCLE_WARNING_DAYS", "13"))
DISABLE_HOURS_AFTER_WARNING = int(os.getenv("USER_LIFECYCLE_DISABLE_HOURS", "13"))


def _account_age(user) -> timedelta | None:
    signed = getattr(user, "signed_up_at", None) or getattr(user, "created_at", None)
    if not signed:
        return None
    return datetime.utcnow() - signed


def _send_activation_warning_email(app, user) -> bool:
    try:
        from extensions import mail
        from flask_mail import Message
        from routes.helpers.mail_delivery import dispatch_email, formatted_mail_sender

        base_url = (app.config.get("PUBLIC_BASE_URL") or os.getenv("PUBLIC_BASE_URL") or "").rstrip("/")
        claim_url = f"{base_url}/cash_claim" if base_url else "/cash_claim"
        listen_url = f"{base_url}/feed" if base_url else "/feed"

        body = (
            f"Hi {user.username},\n\n"
            "We noticed your MusicChain account hasn't been activated yet.\n\n"
            "You haven't yet:\n"
            "• claimed your free starter credits\n"
            "• interacted with any tracks\n\n"
            f"Your account will be temporarily disabled in {DISABLE_HOURS_AFTER_WARNING} hours "
            "unless you activate it.\n\n"
            "Activate now:\n"
            f"Claim free credits: {claim_url}\n"
            f"Start listening: {listen_url}\n\n"
            "This is not a deletion notice — your account data stays preserved and you can "
            "reactivate at any time.\n\n"
            "— MusicChain\n"
        )
        msg = Message(
            subject="Your MusicChain account is inactive — activate your economic node",
            recipients=[user.email],
            sender=formatted_mail_sender(app.config.get("MAIL_DEFAULT_SENDER")),
            body=body,
        )
        dispatch_email(app, mail, msg, recipient=user.email, kind="lifecycle_warning", sync=True)
        return True
    except Exception as exc:
        logger.exception("Lifecycle warning email failed for user %s: %s", getattr(user, "id", "?"), exc)
        return False


def run_user_lifecycle_job(session, app=None) -> dict[str, int]:
    """
    Staged lifecycle for never-activated accounts:
      T+3d  → ghost flag
      T+13d → activation warning email
      T+13d+13h → soft disable (login frozen, data preserved)
    """
    from blockchain_models import User

    stats = {
        "scanned": 0,
        "ghost_flagged": 0,
        "warnings_sent": 0,
        "soft_disabled": 0,
    }

    rows = (
        session.query(User)
        .filter(User.is_deleted == False)
        .filter(User.is_admin == False)
        .all()
    )

    for user in rows:
        stats["scanned"] += 1
        if has_economic_participation(user):
            continue

        state = (getattr(user, "economic_node_state", None) or "").strip().lower()
        if state in (SOFT_DISABLED, "banned"):
            continue

        age = _account_age(user)
        if age is None:
            continue

        if age >= timedelta(days=SOFT_FLAG_DAYS) and state not in (GHOST, SOFT_DISABLED):
            mark_ghost_node(user)
            stats["ghost_flagged"] += 1

        if age < timedelta(days=WARNING_DAYS):
            continue

        warning_sent = getattr(user, "inactivity_warning_sent_at", None)
        if not warning_sent:
            if app is not None:
                if _send_activation_warning_email(app, user):
                    user.inactivity_warning_sent_at = datetime.utcnow()
                    stats["warnings_sent"] += 1
            else:
                user.inactivity_warning_sent_at = datetime.utcnow()
                stats["warnings_sent"] += 1
            continue

        disable_at = warning_sent + timedelta(hours=DISABLE_HOURS_AFTER_WARNING)
        if datetime.utcnow() >= disable_at:
            soft_disable_node(user)
            stats["soft_disabled"] += 1

    session.flush()
    return stats


def user_lifecycle_job():
    """APScheduler entrypoint."""
    from flask import current_app

    from extensions import db

    with current_app.app_context():
        stats = run_user_lifecycle_job(db.session, app=current_app)
        db.session.commit()
        if any(stats.get(k, 0) for k in ("ghost_flagged", "warnings_sent", "soft_disabled")):
            current_app.logger.info("User lifecycle job: %s", stats)
