"""Newsletter broadcasts from newsletter@musicchaini3.com."""

from __future__ import annotations

import logging
import re
import time
from datetime import datetime
from threading import Thread
from typing import Any, Iterable

from flask import current_app
from flask_mail import Message

from musicchain.mail.mailboxes import configured_mailboxes
from routes.helpers.mail_delivery import deliver_message, formatted_mail_sender

logger = logging.getLogger(__name__)

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_UNSUB_URL = "https://musicchaini3.com/api/newsletter/unsubscribe"


def _normalize_email(raw: str) -> str | None:
    email = (raw or "").strip().lower()
    if not email or not _EMAIL_RE.match(email):
        return None
    if email.startswith("deleted_"):
        return None
    return email


def newsletter_address() -> str:
    boxes = configured_mailboxes()
    return (boxes.get("newsletter") or {}).get("address") or "newsletter@musicchaini3.com"


def newsletter_sender() -> str:
    return formatted_mail_sender(newsletter_address())


def _ensure_subscriber_table() -> None:
    try:
        from extensions import db
        from musicchain.models.newsletter_subscriber import NewsletterSubscriber

        NewsletterSubscriber.__table__.create(db.engine, checkfirst=True)
    except Exception as exc:
        logger.debug("newsletter_subscriber table ensure: %s", exc)


def _user_newsletter_emails() -> set[str]:
    from blockchain_models import User, UserNotificationPreference

    emails: set[str] = set()
    try:
        rows = (
            UserNotificationPreference.query.filter_by(email_newsletter=True)
            .with_entities(UserNotificationPreference.user_id)
            .all()
        )
        user_ids = [int(r[0]) for r in rows if r and r[0]]
        if not user_ids:
            return emails
        for user in User.query.filter(User.id.in_(user_ids)).all():
            email = _normalize_email(getattr(user, "email", "") or "")
            if email:
                emails.add(email)
    except Exception as exc:
        logger.warning("newsletter user query failed: %s", exc)
    return emails


def _external_newsletter_emails() -> set[str]:
    from musicchain.models.newsletter_subscriber import NewsletterSubscriber

    emails: set[str] = set()
    try:
        _ensure_subscriber_table()
        rows = NewsletterSubscriber.query.filter(
            NewsletterSubscriber.unsubscribed_at.is_(None)
        ).all()
        for row in rows:
            email = _normalize_email(row.email)
            if email:
                emails.add(email)
    except Exception as exc:
        logger.warning("newsletter external query failed: %s", exc)
    return emails


def newsletter_recipient_emails() -> list[str]:
    combined = _user_newsletter_emails() | _external_newsletter_emails()
    return sorted(combined)


def newsletter_stats() -> dict[str, Any]:
    user_emails = _user_newsletter_emails()
    external_emails = _external_newsletter_emails()
    combined = user_emails | external_emails
    overlap = len(user_emails & external_emails)
    return {
        "total_recipients": len(combined),
        "user_opt_in": len(user_emails),
        "external_subscribers": len(external_emails),
        "overlap": overlap,
        "from_address": newsletter_address(),
    }


def _append_unsubscribe_footer(body: str) -> str:
    footer = (
        "\n\n—\n"
        "MusicChain newsletter · newsletter@musicchaini3.com\n"
        f"Unsubscribe: {_UNSUB_URL}?email={{email}}\n"
    )
    if "unsubscribe" in (body or "").lower():
        return body
    return (body or "").rstrip() + footer


def subscribe_email(email: str, *, source: str = "api", link_user: bool = True) -> dict[str, Any]:
    from extensions import db
    from blockchain_models import User
    from musicchain.models.newsletter_subscriber import NewsletterSubscriber
    from routes.helpers.notification_preferences import get_or_create_prefs

    normalized = _normalize_email(email)
    if not normalized:
        return {"success": False, "error": "Invalid email address"}

    _ensure_subscriber_table()
    row = NewsletterSubscriber.query.filter_by(email=normalized).first()
    user = User.query.filter(db.func.lower(User.email) == normalized).first()

    if row is None:
        row = NewsletterSubscriber(
            email=normalized,
            user_id=int(user.id) if user else None,
            source=(source or "api")[:32],
            unsubscribed_at=None,
        )
        db.session.add(row)
    else:
        row.unsubscribed_at = None
        row.source = (source or row.source or "api")[:32]
        if user and not row.user_id:
            row.user_id = int(user.id)

    if link_user and user:
        prefs = get_or_create_prefs(int(user.id))
        if hasattr(prefs, "_sa_instance_state"):
            prefs.email_newsletter = True
            db.session.add(prefs)

    try:
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.warning("newsletter subscribe failed: %s", exc)
        return {"success": False, "error": "Could not save subscription"}

    return {"success": True, "email": normalized, "linked_user_id": row.user_id}


def unsubscribe_email(email: str) -> dict[str, Any]:
    from extensions import db
    from blockchain_models import User
    from musicchain.models.newsletter_subscriber import NewsletterSubscriber
    from routes.helpers.notification_preferences import get_or_create_prefs

    normalized = _normalize_email(email)
    if not normalized:
        return {"success": False, "error": "Invalid email address"}

    _ensure_subscriber_table()
    row = NewsletterSubscriber.query.filter_by(email=normalized).first()
    if row:
        row.unsubscribed_at = datetime.utcnow()
        db.session.add(row)

    user = User.query.filter(db.func.lower(User.email) == normalized).first()
    if user:
        prefs = get_or_create_prefs(int(user.id))
        if hasattr(prefs, "_sa_instance_state"):
            prefs.email_newsletter = False
            db.session.add(prefs)

    try:
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.warning("newsletter unsubscribe failed: %s", exc)
        return {"success": False, "error": "Could not save unsubscribe"}

    return {"success": True, "email": normalized}


def _send_one(
    app,
    mail_ext,
    *,
    recipient: str,
    subject: str,
    body: str,
    html: str | None,
    sent_by_user_id: int | None,
) -> bool:
    personalized_body = body.replace("{email}", recipient)
    personalized_html = html.replace("{email}", recipient) if html else None
    footer_body = _append_unsubscribe_footer(personalized_body).replace("{email}", recipient)

    msg = Message(
        subject=subject[:180],
        sender=newsletter_sender(),
        recipients=[recipient],
        body=footer_body,
        reply_to=newsletter_address(),
    )
    if personalized_html:
        msg.html = personalized_html

    try:
        with app.app_context():
            deliver_message(
                mail_ext,
                msg,
                kind="newsletter-broadcast",
                sent_by_user_id=sent_by_user_id,
            )
        return True
    except Exception:
        logger.exception("newsletter send failed -> %s", recipient)
        return False


def _run_broadcast(
    app,
    mail_ext,
    *,
    recipients: Iterable[str],
    subject: str,
    body: str,
    html: str | None,
    sent_by_user_id: int | None,
    throttle_ms: int,
) -> dict[str, Any]:
    sent = 0
    failed = 0
    for recipient in recipients:
        if _send_one(
            app,
            mail_ext,
            recipient=recipient,
            subject=subject,
            body=body,
            html=html,
            sent_by_user_id=sent_by_user_id,
        ):
            sent += 1
        else:
            failed += 1
        if throttle_ms > 0:
            time.sleep(throttle_ms / 1000.0)
    logger.info(
        "newsletter broadcast done sent=%s failed=%s subject=%r",
        sent,
        failed,
        subject[:80],
    )
    return {"sent": sent, "failed": failed}


def send_newsletter_campaign(
    *,
    subject: str,
    body: str,
    html: str | None = None,
    sent_by_user_id: int | None = None,
    test_to: str | None = None,
    async_send: bool = True,
) -> dict[str, Any]:
    subject = (subject or "").strip()
    body = (body or "").strip()
    if not subject or not body:
        return {"success": False, "error": "subject and body are required"}

    mail_ext = getattr(current_app, "extensions", {}).get("mail") or getattr(
        current_app, "mail", None
    )
    if mail_ext is None:
        return {"success": False, "error": "Mail extension not configured"}

    if test_to:
        test_email = _normalize_email(test_to)
        if not test_email:
            return {"success": False, "error": "Invalid test_to email"}
        ok = _send_one(
            current_app._get_current_object(),
            mail_ext,
            recipient=test_email,
            subject=f"[TEST] {subject}",
            body=body,
            html=html,
            sent_by_user_id=sent_by_user_id,
        )
        return {
            "success": ok,
            "test": True,
            "sent_to": test_email,
            "error": None if ok else "Test send failed",
        }

    recipients = newsletter_recipient_emails()
    if not recipients:
        return {"success": False, "error": "No newsletter subscribers"}

    app = current_app._get_current_object()
    throttle_ms = max(0, int(current_app.config.get("NEWSLETTER_THROTTLE_MS", 120)))

    if async_send:
        Thread(
            target=_run_broadcast,
            args=(app, mail_ext),
            kwargs={
                "recipients": list(recipients),
                "subject": subject,
                "body": body,
                "html": html,
                "sent_by_user_id": sent_by_user_id,
                "throttle_ms": throttle_ms,
            },
            daemon=True,
            name="newsletter-broadcast",
        ).start()
        return {
            "success": True,
            "queued": True,
            "recipient_count": len(recipients),
            "from_address": newsletter_address(),
        }

    result = _run_broadcast(
        app,
        mail_ext,
        recipients=recipients,
        subject=subject,
        body=body,
        html=html,
        sent_by_user_id=sent_by_user_id,
        throttle_ms=throttle_ms,
    )
    return {
        "success": result["failed"] == 0,
        "queued": False,
        "recipient_count": len(recipients),
        "from_address": newsletter_address(),
        **result,
    }
