"""Optional email delivery for I³ Radio inbox events."""

from __future__ import annotations

import logging
import os
from typing import Optional

from flask_mail import Message

logger = logging.getLogger(__name__)


def _user_email(user_id: int) -> Optional[str]:
    from blockchain_models import User

    user = User.query.get(int(user_id))
    if not user:
        return None
    email = (getattr(user, "email", None) or "").strip()
    if not email or email.startswith("deleted_"):
        return None
    return email


def user_wants_notification_email(user_id: int, notif_type: Optional[str] = None) -> bool:
    try:
        from routes.helpers.notification_preferences import (
            get_or_create_prefs,
            notif_type_pref_key,
            merged_category_prefs,
            CURATED_DEFAULTS,
        )

        row = get_or_create_prefs(int(user_id))
        if bool(getattr(row, "email_newsletter", False)):
            return True
        pref_key = notif_type_pref_key(notif_type)
        if pref_key == "system_alerts":
            cats = merged_category_prefs(getattr(row, "category_prefs", None) or {})
            return bool(cats.get("system_alerts", CURATED_DEFAULTS.get("system_alerts", True)))
        return False
    except Exception as exc:
        logger.debug("user_wants_notification_email fallback: %s", exc)
        return False


def dispatch_notification_email(notification) -> bool:
    if notification is None:
        return False
    user_id = getattr(notification, "user_id", None)
    if not user_id:
        return False

    notif_type = getattr(notification, "notif_type", None)
    if not user_wants_notification_email(int(user_id), notif_type):
        return False

    recipient = _user_email(int(user_id))
    if not recipient:
        return False

    try:
        from flask import current_app
        from routes.helpers.mail_delivery import dispatch_email, formatted_mail_sender
        from routes.helpers.notification_channels import (
            NOTIF_TYPE_TITLES,
            notification_channel,
        )
        from routes.helpers.push_notifications import _notification_title
    except Exception:
        return False

    mail = getattr(current_app, "extensions", {}).get("mail")
    if mail is None:
        mail = getattr(current_app, "mail", None)
    if mail is None:
        return False

    title = _notification_title(notif_type)
    channel = notification_channel(notif_type)
    subject = f"MusicChain · {title}"
    if channel == "system":
        subject = f"MusicChain system alert · {title}"

    body_lines = [
        title,
        "",
        getattr(notification, "message", None) or "",
    ]
    message2 = getattr(notification, "message2", None)
    if message2:
        body_lines.extend(["", str(message2)])
    body_lines.extend(
        [
            "",
            "Open your inbox: https://musicchaini3.com/notifications/",
            "",
            "Manage notification settings: https://musicchaini3.com/settings/notifications/",
        ]
    )
    body = "\n".join(line for line in body_lines if line is not None)

    msg = Message(
        subject=subject[:180],
        recipients=[recipient],
        body=body,
        sender=formatted_mail_sender(
            os.getenv("MAIL_DEFAULT_SENDER", "noreply@musicchaini3.com")
        ),
    )
    return dispatch_email(
        current_app._get_current_object(),
        mail,
        msg,
        recipient=recipient,
        kind=f"notif-{notif_type or 'inbox'}",
        sync=False,
    )
